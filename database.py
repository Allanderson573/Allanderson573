from __future__ import annotations

import os
import re
from pathlib import Path

import aiosqlite

_db_path = Path(os.getenv("DATABASE_PATH", str(Path(__file__).with_name("gringotes.db")))).expanduser()
DB = _db_path if _db_path.is_absolute() else Path(__file__).resolve().parent / _db_path
GALEAO, SICLE = 493, 29
MAX_MONEY = 9_000_000_000_000_000
AMOUNT_TOKEN = re.compile(r"^(0|[1-9][0-9]*)([gsn])$", re.IGNORECASE)


async def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB) as db:
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA busy_timeout=5000")
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts(
            user_id INTEGER PRIMARY KEY,
            bank INTEGER NOT NULL DEFAULT 0 CHECK(bank>=0),
            wallet INTEGER NOT NULL DEFAULT 0 CHECK(wallet>=0)
        );
        CREATE TABLE IF NOT EXISTS transactions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            amount INTEGER NOT NULL,
            fee INTEGER NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            operation_key TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS loans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            principal INTEGER NOT NULL CHECK(principal>0),
            due INTEGER NOT NULL CHECK(due>=0),
            status TEXT NOT NULL DEFAULT 'active',
            requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            target_id INTEGER NOT NULL,
            account TEXT NOT NULL,
            delta INTEGER NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id,id DESC);
        CREATE INDEX IF NOT EXISTS idx_loans_user_status ON loans(user_id,status);
        """)
        # Safe additive migrations for databases created by earlier versions.
        transaction_columns = {row[1] for row in await (await db.execute("PRAGMA table_info(transactions)")).fetchall()}
        if "operation_key" not in transaction_columns:
            await db.execute("ALTER TABLE transactions ADD COLUMN operation_key TEXT")
        await db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_operation_key "
            "ON transactions(operation_key) WHERE operation_key IS NOT NULL"
        )
        columns = {row[1] for row in await (await db.execute("PRAGMA table_info(loans)")).fetchall()}
        if "approved_by" not in columns:
            await db.execute("ALTER TABLE loans ADD COLUMN approved_by INTEGER")
        if "due_at" not in columns:
            await db.execute("ALTER TABLE loans ADD COLUMN due_at TEXT")
        if "requested_at" not in columns:
            await db.execute("ALTER TABLE loans ADD COLUMN requested_at TEXT")
            await db.execute("UPDATE loans SET requested_at=CURRENT_TIMESTAMP WHERE requested_at IS NULL")
        await db.commit()
    if os.name == "posix":
        os.chmod(DB, 0o600)


async def ensure(db, uid):
    cur = await db.execute("SELECT 1 FROM accounts WHERE user_id=?", (uid,))
    if not await cur.fetchone():
        await db.execute("INSERT INTO accounts(user_id,bank) VALUES(?,?)", (uid, 100 * GALEAO))
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (uid, "bonus_inicial", 100 * GALEAO, "Abertura: 100 Galeões"),
        )


async def credit_account(db, uid: int, account: str, amount: int) -> None:
    """Credit an account without allowing balances to exceed the global money cap."""
    if account not in ("bank", "wallet"):
        raise ValueError("Conta de destino inválida.")
    _validate_amount(amount)
    cur = await db.execute(f"SELECT {account} FROM accounts WHERE user_id=?", (uid,))
    row = await cur.fetchone()
    if row is None:
        raise ValueError("Conta não encontrada.")
    if row[0] + amount > MAX_MONEY:
        raise ValueError("O crédito excederia o limite máximo permitido para esta conta.")
    await db.execute(f"UPDATE accounts SET {account}={account}+? WHERE user_id=?", (amount, uid))


async def balances(uid):
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure(db, uid)
        cur = await db.execute("SELECT bank,wallet FROM accounts WHERE user_id=?", (uid,))
        row = await cur.fetchone()
        await db.commit()
        return row


async def move(uid, amount, source, dest, kind, operation_key=None):
    _validate_amount(amount)
    if source not in ("bank", "wallet") or dest not in ("bank", "wallet") or source == dest:
        raise ValueError("Conta de origem ou destino inválida.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if operation_key and await _operation_exists(db, operation_key):
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, uid)
        cur = await db.execute(f"SELECT {source} FROM accounts WHERE user_id=?", (uid,))
        if (await cur.fetchone())[0] < amount:
            await db.rollback()
            raise ValueError("Saldo insuficiente.")
        await db.execute(f"UPDATE accounts SET {source}={source}-? WHERE user_id=?", (amount, uid))
        await credit_account(db, uid, dest, amount)
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (uid, kind, amount, f"{source} -> {dest}", operation_key),
        )
        await db.commit()


async def transfer(sender, recipient, amount, fee_pct, operation_key=None):
    _validate_amount(amount)
    if type(recipient) is not int or recipient <= 0 or sender == recipient:
        raise ValueError("Destinatário inválido.")
    if type(fee_pct) is not int or not 0 <= fee_pct <= 100:
        raise ValueError("A taxa de transferência está configurada incorretamente.")
    fee = (amount * fee_pct + 99) // 100
    if amount + fee > MAX_MONEY:
        raise ValueError("O valor excede o limite permitido.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if operation_key and await _operation_exists(db, operation_key):
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, sender)
        await ensure(db, recipient)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (sender,))
        if (await cur.fetchone())[0] < amount + fee:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para o valor e a taxa.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (amount + fee, sender))
        await credit_account(db, recipient, "bank", amount)
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,fee,note,operation_key) VALUES(?,?,?,?,?,?)",
            (sender, "transferencia_enviada", amount, fee, f"Para {recipient}", operation_key),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (recipient, "transferencia_recebida", amount, f"De {sender}"),
        )
        await db.commit()
    return fee


async def loan(uid, amount, interest, auto_limit, operation_key=None):
    """Create an automatically approved loan or a pending high-value request."""
    _validate_amount(amount)
    if type(interest) is not int or not 0 <= interest <= 100:
        raise ValueError("A taxa de juros está configurada incorretamente.")
    _validate_amount(auto_limit)
    due = amount + (amount * interest + 99) // 100
    if due > MAX_MONEY:
        raise ValueError("O valor total excede o limite permitido.")
    status = "active" if amount <= auto_limit else "pending"
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if operation_key and await _operation_exists(db, operation_key):
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, uid)
        cur = await db.execute(
            "SELECT 1 FROM loans WHERE user_id=? AND status IN ('active','pending')",
            (uid,),
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Você já possui um empréstimo ativo ou aguardando aprovação.")
        cur = await db.execute(
            "INSERT INTO loans(user_id,principal,due,status) VALUES(?,?,?,?)",
            (uid, amount, due, status),
        )
        loan_id = cur.lastrowid
        if status == "active":
            await credit_account(db, uid, "wallet", amount)
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
                (uid, "emprestimo", amount, f"Empréstimo #{loan_id}; total devido: {due} Nuques", operation_key),
            )
        else:
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
                (uid, "emprestimo_solicitado", 0, f"Solicitação #{loan_id}; aguardando aprovação", operation_key),
            )
        await db.commit()
    return {"id": loan_id, "status": status, "principal": amount, "due": due}


async def loan_status(uid):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,principal,due,status,requested_at FROM loans "
            "WHERE user_id=? AND status IN ('active','pending') ORDER BY id LIMIT 1",
            (uid,),
        )
        return await cur.fetchone()


async def pending_loans():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,user_id,principal,due,requested_at FROM loans WHERE status='pending' ORDER BY id"
        )
        return await cur.fetchall()


async def decide_loan(actor_id, loan_id, approve):
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT user_id,principal,due,status FROM loans WHERE id=?", (loan_id,)
        )
        row = await cur.fetchone()
        if not row or row[3] != "pending":
            await db.rollback()
            raise ValueError("Solicitação inexistente ou já analisada.")
        uid, principal, due, _ = row
        if approve:
            cur = await db.execute(
                "SELECT 1 FROM loans WHERE user_id=? AND status='active'", (uid,)
            )
            if await cur.fetchone():
                await db.rollback()
                raise ValueError("O solicitante já possui empréstimo ativo.")
            await ensure(db, uid)
            await credit_account(db, uid, "wallet", principal)
            await db.execute(
                "UPDATE loans SET status='active',approved_by=? WHERE id=?", (actor_id, loan_id)
            )
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                (uid, "emprestimo_aprovado", principal, f"Solicitação #{loan_id}; total devido: {due} Nuques"),
            )
        else:
            await db.execute("UPDATE loans SET status='rejected',approved_by=? WHERE id=?", (actor_id, loan_id))
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                (uid, "emprestimo_recusado", 0, f"Solicitação #{loan_id} recusada"),
            )
        await db.commit()
    return uid, principal, due


async def pay_loan(uid, amount, operation_key=None):
    _validate_amount(amount)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if operation_key and await _operation_exists(db, operation_key):
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, uid)
        cur = await db.execute(
            "SELECT id,due FROM loans WHERE user_id=? AND status='active' ORDER BY id LIMIT 1",
            (uid,),
        )
        row = await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("Você não tem empréstimo ativo.")
        loan_id, due = row
        cur = await db.execute("SELECT wallet FROM accounts WHERE user_id=?", (uid,))
        if (await cur.fetchone())[0] < amount or amount > due:
            await db.rollback()
            raise ValueError("Carteira insuficiente ou pagamento maior que a dívida.")
        remaining = due - amount
        await db.execute("UPDATE accounts SET wallet=wallet-? WHERE user_id=?", (amount, uid))
        await db.execute(
            "UPDATE loans SET due=?,status=? WHERE id=?",
            (remaining, "paid" if remaining == 0 else "active", loan_id),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (uid, "pagamento_emprestimo", amount, f"Empréstimo #{loan_id}; restante: {remaining} Nuques", operation_key),
        )
        await db.commit()
    return remaining


async def history(uid):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT kind,amount,fee,note,created_at FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (uid,),
        )
        return await cur.fetchall()


async def adjust(admin, target, account, delta, reason, operation_key=None):
    if account not in ("bank", "wallet") or type(delta) is not int or delta == 0:
        raise ValueError("Dados do ajuste inválidos.")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 300:
        raise ValueError("Informe um motivo com até 300 caracteres.")
    if abs(delta) > MAX_MONEY:
        raise ValueError("O ajuste excede o limite permitido.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if operation_key and await _operation_exists(db, operation_key):
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, target)
        cur = await db.execute(f"SELECT {account} FROM accounts WHERE user_id=?", (target,))
        if (await cur.fetchone())[0] + delta < 0:
            await db.rollback()
            raise ValueError("O saldo não pode ficar negativo.")
        if delta > 0:
            await credit_account(db, target, account, delta)
        else:
            await db.execute(f"UPDATE accounts SET {account}={account}+? WHERE user_id=?", (delta, target))
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (admin, target, account, delta, reason.strip()),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (target, "ajuste_administrativo", delta, reason.strip(), operation_key),
        )
        await db.commit()


async def audit_history(limit=20):
    safe_limit = max(1, min(int(limit), 50))
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT admin_id,target_id,account,delta,reason,created_at "
            "FROM audit ORDER BY id DESC LIMIT ?",
            (safe_limit,),
        )
        return await cur.fetchall()


async def economy_report():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT COUNT(*),COALESCE(SUM(bank),0),COALESCE(SUM(wallet),0) FROM accounts"
        )
        accounts, bank_total, wallet_total = await cur.fetchone()
        cur = await db.execute(
            "SELECT COUNT(*),COALESCE(SUM(due),0) FROM loans WHERE status='active'"
        )
        active_loans, outstanding = await cur.fetchone()
        cur = await db.execute(
            "SELECT COALESCE(SUM(fee),0) FROM transactions WHERE kind='transferencia_enviada'"
        )
        fees = (await cur.fetchone())[0]
        return {
            "accounts": accounts,
            "bank_total": bank_total,
            "wallet_total": wallet_total,
            "money_supply": bank_total + wallet_total,
            "active_loans": active_loans,
            "outstanding_debt": outstanding,
            "transfer_fees": fees,
        }

async def _operation_exists(db, operation_key):
    cur = await db.execute("SELECT 1 FROM transactions WHERE operation_key=? LIMIT 1", (operation_key,))
    return await cur.fetchone() is not None


def _validate_amount(amount):
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0 or amount > MAX_MONEY:
        raise ValueError("Informe um valor positivo dentro do limite permitido.")


def parse_amount(raw):
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Use o formato 2g 3s 4n.")
    parts = raw.lower().split()
    seen = set()
    total = 0
    for part in parts:
        match = AMOUNT_TOKEN.fullmatch(part)
        if not match:
            raise ValueError("Formato inválido. Use, por exemplo: 2g 3s 4n.")
        number, unit = match.groups()
        if unit in seen:
            raise ValueError("Informe cada moeda apenas uma vez.")
        seen.add(unit)
        multiplier = {"g": GALEAO, "s": SICLE, "n": 1}[unit]
        total += int(number) * multiplier
        if total > MAX_MONEY:
            raise ValueError("O valor excede o limite permitido.")
    _validate_amount(total)
    return total


def fmt(value):
    sign = "-" if value < 0 else ""
    value = abs(value)
    g, rem = divmod(value, GALEAO)
    s, n = divmod(rem, SICLE)
    out = []
    if g:
        out.append(f"{g} Galeões")
    if s:
        out.append(f"{s} Sicles")
    if n or not out:
        out.append(f"{n} Nuques")
    return sign + ", ".join(out)
