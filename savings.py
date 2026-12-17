"""Poupança de Gringotes: operações atômicas e rendimento mensal financiado.

A taxa padrão é 1% ao mês (100 pontos-base). O rendimento só é creditado
quando a Tesouraria possui fundos suficientes para pagar todos os clientes
e o ciclo mensal ainda não foi processado.
"""
from datetime import datetime, timezone
import os
import uuid
import aiosqlite

from database import DB, ensure, fmt, assert_operation_allowed, idempotency_lookup, idempotency_store

DEFAULT_RATE_BPS = int(os.getenv('SAVINGS_RATE_BPS', '100'))  # 1,00% ao mês por padrão


async def savings_balance(user_id: int) -> int:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure(db, user_id)
        await db.execute(
            "INSERT OR IGNORE INTO savings_accounts(user_id,balance) VALUES(?,0)",
            (user_id,)
        )
        await db.commit()
        cur = await db.execute(
            "SELECT balance FROM savings_accounts WHERE user_id=?",
            (user_id,)
        )
        return (await cur.fetchone())[0]


async def deposit_savings(user_id: int, amount: int, guild_id: int | None = None, idempotency_key: str | None = None) -> int:
    if amount <= 0:
        raise ValueError("Informe um valor positivo.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db, idempotency_key, "savings_deposit", {"user_id": user_id, "amount": amount})
        if replay is not None:
            await db.rollback()
            return int(replay["balance"])
        await assert_operation_allowed(db, "savings")
        await ensure(db, user_id)
        await db.execute(
            "INSERT OR IGNORE INTO savings_accounts(user_id,balance) VALUES(?,0)",
            (user_id,)
        )
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (user_id,))
        if (await cur.fetchone())[0] < amount:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para este depósito.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (amount, user_id))
        await db.execute(
            "UPDATE savings_accounts SET balance=balance+? WHERE user_id=?",
            (amount, user_id)
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (user_id, "deposito_poupanca", amount, "Transferência da conta bancária para a poupança")
        )
        event_id = f"savings-deposit:{uuid.uuid4().hex}"
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",
            [
                (event_id, f"customer.bank.{user_id}", amount, "debit", "Depósito na poupança", guild_id),
                (event_id, f"savings:{user_id}", amount, "credit", "Depósito na poupança", guild_id),
            ]
        )
        cur = await db.execute("SELECT balance FROM savings_accounts WHERE user_id=?", (user_id,))
        resulting_balance = (await cur.fetchone())[0]
        await idempotency_store(db, idempotency_key, "savings_deposit", {"user_id": user_id, "amount": amount}, {"balance": resulting_balance})
        await db.commit()
    return resulting_balance


async def withdraw_savings(user_id: int, amount: int, guild_id: int | None = None, idempotency_key: str | None = None) -> int:
    if amount <= 0:
        raise ValueError("Informe um valor positivo.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db, idempotency_key, "savings_withdraw", {"user_id": user_id, "amount": amount})
        if replay is not None:
            await db.rollback()
            return int(replay["balance"])
        await assert_operation_allowed(db, "savings")
        await ensure(db, user_id)
        await db.execute(
            "INSERT OR IGNORE INTO savings_accounts(user_id,balance) VALUES(?,0)",
            (user_id,)
        )
        cur = await db.execute(
            "SELECT balance FROM savings_accounts WHERE user_id=?",
            (user_id,)
        )
        if (await cur.fetchone())[0] < amount:
            await db.rollback()
            raise ValueError("Saldo insuficiente na poupança.")
        await db.execute(
            "UPDATE savings_accounts SET balance=balance-? WHERE user_id=?",
            (amount, user_id)
        )
        await db.execute("UPDATE accounts SET bank=bank+? WHERE user_id=?", (amount, user_id))
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (user_id, "resgate_poupanca", amount, "Transferência da poupança para a conta bancária")
        )
        event_id = f"savings-withdraw:{uuid.uuid4().hex}"
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",
            [
                (event_id, f"savings:{user_id}", amount, "debit", "Resgate da poupança", guild_id),
                (event_id, f"customer.bank.{user_id}", amount, "credit", "Resgate da poupança", guild_id),
            ]
        )
        cur = await db.execute("SELECT balance FROM savings_accounts WHERE user_id=?", (user_id,))
        resulting_balance = (await cur.fetchone())[0]
        await idempotency_store(db, idempotency_key, "savings_withdraw", {"user_id": user_id, "amount": amount}, {"balance": resulting_balance})
        await db.commit()
    return resulting_balance


async def accrue_monthly_interest(rate_bps: int = DEFAULT_RATE_BPS) -> dict:
    """Processa uma única vez o mês UTC corrente; não cria moeda nova."""
    if not 0 <= rate_bps <= 10000:
        raise ValueError("Taxa de poupança fora do intervalo permitido.")
    now = datetime.now(timezone.utc)
    period = now.strftime("%Y-%m")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db, "savings")
        cur = await db.execute(
            "SELECT 1 FROM savings_interest_runs WHERE period=?",
            (period,)
        )
        if await cur.fetchone():
            await db.commit()
            return {"status": "already_processed", "period": period, "paid": 0}

        cur = await db.execute(
            "SELECT user_id,balance FROM savings_accounts WHERE balance>0 ORDER BY user_id"
        )
        balances = await cur.fetchall()
        payments = [
            (user_id, balance * rate_bps // 10000)
            for user_id, balance in balances
        ]
        payments = [(uid, value) for uid, value in payments if value > 0]
        total = sum(value for _, value in payments)

        cur = await db.execute("SELECT balance FROM treasury WHERE id=1")
        treasury = (await cur.fetchone())[0]
        if total > treasury:
            await db.rollback()
            return {
                "status": "insufficient_treasury",
                "period": period,
                "required": total,
                "available": treasury,
            }

        event_id = f"savings-interest:{period}"
        for user_id, value in payments:
            await db.execute(
                "UPDATE savings_accounts SET balance=balance+? WHERE user_id=?",
                (value, user_id)
            )
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                (user_id, "rendimento_poupanca", value, f"Rendimento mensal de {rate_bps / 100:.2f}% — {period}")
            )
            await db.execute(
                "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
                (event_id, f"savings:{user_id}", value, "credit", "Rendimento mensal da poupança")
            )

        if total:
            await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1", (total,))
            await db.execute(
                "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
                (event_id, "treasury.savings_interest", total, "debit", "Pagamento coletivo de rendimentos da poupança")
            )
        await db.execute(
            "INSERT INTO savings_interest_runs(period,rate_basis_points,total_paid) VALUES(?,?,?)",
            (period, rate_bps, total)
        )
        await db.commit()
        return {"status": "paid", "period": period, "paid": total, "customers": len(payments)}


async def treasury_balance() -> int:
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT balance FROM treasury WHERE id=1")
        row = await cur.fetchone()
        return row[0] if row else 0
