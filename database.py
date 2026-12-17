import aiosqlite
import os
from pathlib import Path
import uuid
import hashlib
import json

DB = Path(os.getenv("DATABASE_PATH", str(Path(__file__).with_name("gringotes.db"))))
GALEAO, SICLE = 493, 29


async def init_db():
    async with aiosqlite.connect(DB) as db:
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
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS loans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            principal INTEGER NOT NULL,
            due INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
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
        CREATE TABLE IF NOT EXISTS treasury(
            id INTEGER PRIMARY KEY CHECK(id=1),
            balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0)
        );
        INSERT OR IGNORE INTO treasury(id, balance) VALUES(1, 0);
        CREATE TABLE IF NOT EXISTS savings_accounts(
            user_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS savings_interest_runs(
            period TEXT PRIMARY KEY,
            rate_basis_points INTEGER NOT NULL,
            total_paid INTEGER NOT NULL,
            processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS ledger_entries(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL,
            account_code TEXT NOT NULL,
            amount INTEGER NOT NULL,
            direction TEXT NOT NULL CHECK(direction IN ('credit','debit')),
            description TEXT NOT NULL,
            guild_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS bank_control_state(
            id INTEGER PRIMARY KEY CHECK(id=1),
            emergency_stop INTEGER NOT NULL DEFAULT 0 CHECK(emergency_stop IN (0,1)),
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT OR IGNORE INTO bank_control_state(id,emergency_stop) VALUES(1,0);
        CREATE TABLE IF NOT EXISTS module_controls(
            module TEXT PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
            reason TEXT NOT NULL DEFAULT '',
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS control_audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            scope TEXT NOT NULL,
            target TEXT NOT NULL,
            old_value TEXT NOT NULL,
            new_value TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS command_audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            guild_id INTEGER,
            command_name TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK(outcome IN ('success','error')),
            error_type TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS idempotency_keys(
            idempotency_key TEXT PRIMARY KEY,
            operation TEXT NOT NULL,
            request_hash TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_command_audit_created ON command_audit(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_command_audit_guild ON command_audit(guild_id, created_at DESC);
        CREATE TABLE IF NOT EXISTS credit_contracts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL, user_id INTEGER NOT NULL,
          principal INTEGER NOT NULL, total_due INTEGER NOT NULL, remaining INTEGER NOT NULL,
          installment_count INTEGER NOT NULL, status TEXT NOT NULL, requested_at TEXT NOT NULL,
          approved_by INTEGER, approved_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS credit_installments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER NOT NULL, installment_no INTEGER NOT NULL,
          amount INTEGER NOT NULL, paid INTEGER NOT NULL DEFAULT 0, due_at TEXT NOT NULL,
          late_fee INTEGER NOT NULL DEFAULT 0, penalty_applied INTEGER NOT NULL DEFAULT 0,
          status TEXT NOT NULL DEFAULT 'open', UNIQUE(contract_id,installment_no)
        );
        CREATE INDEX IF NOT EXISTS idx_credit_user ON credit_contracts(user_id,status);
        CREATE INDEX IF NOT EXISTS idx_credit_due ON credit_installments(status,due_at);
        CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id, id DESC);
        CREATE INDEX IF NOT EXISTS idx_ledger_event ON ledger_entries(event_id);
        CREATE TRIGGER IF NOT EXISTS ledger_entries_validate_insert
        BEFORE INSERT ON ledger_entries
        WHEN NEW.amount <= 0 OR trim(NEW.event_id) = '' OR trim(NEW.account_code) = ''
        BEGIN
            SELECT RAISE(ABORT, 'Lançamento contábil inválido.');
        END;
        CREATE TRIGGER IF NOT EXISTS ledger_entries_immutable_update
        BEFORE UPDATE ON ledger_entries
        BEGIN
            SELECT RAISE(ABORT, 'O livro-razão é imutável; registre um lançamento de ajuste.');
        END;
        CREATE TRIGGER IF NOT EXISTS ledger_entries_immutable_delete
        BEFORE DELETE ON ledger_entries
        BEGIN
            SELECT RAISE(ABORT, 'O livro-razão é imutável; registre um lançamento de estorno.');
        END;
        """)
        columns = {row[1] for row in await (await db.execute("PRAGMA table_info(ledger_entries)")).fetchall()}
        if "guild_id" not in columns:
            await db.execute("ALTER TABLE ledger_entries ADD COLUMN guild_id INTEGER")
        await db.commit()


MODULES = {"banking", "transfers", "savings", "credit", "rewards", "jobs", "vaults", "treasury", "administration", "shop", "market", "properties", "auctions", "support", "events", "reputation", "taxes", "cards", "insurance"}


async def assert_operation_allowed(db, module):
    if module not in MODULES:
        raise ValueError("Módulo bancário desconhecido.")
    cur = await db.execute("SELECT emergency_stop FROM bank_control_state WHERE id=1")
    row = await cur.fetchone()
    if row and row[0]:
        raise ValueError("Gringotes está em pausa de emergência. Nenhuma nova operação financeira pode ser realizada.")
    cur = await db.execute("SELECT enabled,reason FROM module_controls WHERE module=?", (module,))
    row = await cur.fetchone()
    if row and not row[0]:
        detail = f" Motivo: {row[1]}" if row[1] else ""
        raise ValueError(f"O departamento {module} está temporariamente em manutenção.{detail}")


def require_director(user_id):
    """Valida a autoridade global também na camada de domínio, não só no Discord."""
    configured = os.getenv("DIRECTOR_USER_ID", "").strip()
    if not configured.isdigit() or int(configured) <= 0:
        raise ValueError("Diretor-Geral não configurado. Operação administrativa bloqueada.")
    if user_id != int(configured):
        raise ValueError("Operação exclusiva do Diretor-Geral de Gringotes.")


async def set_module_enabled(admin_id, module, enabled, reason):
    require_director(admin_id);
    if module not in MODULES or not reason or not reason.strip():
        raise ValueError("Departamento ou justificativa inválida.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT enabled FROM module_controls WHERE module=?", (module,))
        row = await cur.fetchone()
        old = bool(row[0]) if row else True
        new = bool(enabled)
        await db.execute(
            "INSERT INTO module_controls(module,enabled,reason,updated_by,updated_at) VALUES(?,?,?,?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(module) DO UPDATE SET enabled=excluded.enabled,reason=excluded.reason,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP",
            (module, int(new), reason.strip(), admin_id),
        )
        await db.execute(
            "INSERT INTO control_audit(admin_id,scope,target,old_value,new_value,reason) VALUES(?,?,?,?,?,?)",
            (admin_id, "module", module, str(old), str(new), reason.strip()),
        )
        await db.commit()
    return old, new


async def set_emergency_stop(admin_id, enabled, reason):
    require_director(admin_id)
    if not reason or not reason.strip():
        raise ValueError("Informe o motivo da alteração.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT emergency_stop FROM bank_control_state WHERE id=1")
        old = bool((await cur.fetchone())[0])
        new = bool(enabled)
        await db.execute(
            "UPDATE bank_control_state SET emergency_stop=?,updated_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=1",
            (int(new), admin_id),
        )
        await db.execute(
            "INSERT INTO control_audit(admin_id,scope,target,old_value,new_value,reason) VALUES(?,?,?,?,?,?)",
            (admin_id, "global", "emergency_stop", str(old), str(new), reason.strip()),
        )
        await db.commit()
    return old, new


async def get_bank_controls():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("SELECT emergency_stop,updated_by,updated_at FROM bank_control_state WHERE id=1")
        emergency = await cur.fetchone()
        cur = await db.execute("SELECT module,enabled,reason,updated_by,updated_at FROM module_controls")
        configured = {row[0]: row[1:] for row in await cur.fetchall()}
        modules = [
            (module, *configured.get(module, (1, "", None, "Padrão")))
            for module in sorted(MODULES)
        ]
    return emergency, modules


async def ensure(db, uid):
    # INSERT OR IGNORE torna a abertura segura mesmo quando dois comandos chegam juntos.
    cur = await db.execute(
        "INSERT OR IGNORE INTO accounts(user_id,bank) VALUES(?,?)",
        (uid, 100*GALEAO),
    )
    if cur.rowcount == 1:
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (uid, "bonus_inicial", 100*GALEAO, "Abertura: 100 Galeões")
        )
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
            [
                (f"initial:{uid}", f"customer.bank.{uid}", 100*GALEAO, "credit", "Saldo inicial de 100 Galeões"),
                (f"initial:{uid}", "monetary_issuance", 100*GALEAO, "debit", "Emissão inicial autorizada"),
            ]
        )


async def balances(uid):
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure(db, uid)
        await db.commit()
        cur = await db.execute("SELECT bank,wallet FROM accounts WHERE user_id=?", (uid,))
        return await cur.fetchone()


async def move(uid, amount, source, dest, kind, idempotency_key=None, guild_id=None):
    if amount <= 0 or source not in ("bank", "wallet") or dest not in ("bank", "wallet"):
        raise ValueError("Valor ou conta inválida.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db,idempotency_key,"account_move",{"user_id":uid,"amount":amount,"source":source,"destination":dest,"kind":kind})
        if replay is not None:
            await db.rollback()
            return None
        await assert_operation_allowed(db, "banking")
        await ensure(db, uid)
        cur = await db.execute(f"SELECT {source} FROM accounts WHERE user_id=?", (uid,))
        if (await cur.fetchone())[0] < amount:
            await db.rollback()
            raise ValueError("Saldo insuficiente.")
        await db.execute(f"UPDATE accounts SET {source}={source}-? WHERE user_id=?", (amount, uid))
        await db.execute(f"UPDATE accounts SET {dest}={dest}+? WHERE user_id=?", (amount, uid))
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount) VALUES(?,?,?)",
            (uid, kind, amount)
        )
        event_id = f"move:{uuid.uuid4().hex}"
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",
            [
                (event_id, f"customer.{source}.{uid}", amount, "debit", f"Movimentação: {kind}", guild_id),
                (event_id, f"customer.{dest}.{uid}", amount, "credit", f"Movimentação: {kind}", guild_id),
            ]
        )
        await idempotency_store(db,idempotency_key,"account_move",{"user_id":uid,"amount":amount,"source":source,"destination":dest,"kind":kind},{"ok":True})
        await db.commit()


async def transfer(sender, recipient, amount, fee_pct, idempotency_key=None, guild_id=None):
    if sender == recipient or amount <= 0:
        raise ValueError("Destinatário ou valor inválido.")
    if not isinstance(fee_pct, int) or not 0 <= fee_pct <= 100:
        raise ValueError("A tarifa deve estar entre 0% e 100%.")
    if idempotency_key is not None and (
        not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 128
    ):
        raise ValueError("Identificador da operação inválido.")
    fee = (amount * fee_pct + 99) // 100
    request_hash = hashlib.sha256(
        f"transfer|{sender}|{recipient}|{amount}|{fee_pct}".encode("utf-8")
    ).hexdigest()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        if idempotency_key is not None:
            cur = await db.execute(
                "SELECT operation,request_hash,result_json FROM idempotency_keys WHERE idempotency_key=?",
                (idempotency_key,),
            )
            previous = await cur.fetchone()
            if previous:
                await db.rollback()
                if previous[0] != "transfer" or previous[1] != request_hash:
                    raise ValueError("Este identificador já foi utilizado em outra operação.")
                return int(json.loads(previous[2])["fee"])
        await assert_operation_allowed(db, "transfers")
        await ensure(db, sender)
        await ensure(db, recipient)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (sender,))
        if (await cur.fetchone())[0] < amount + fee:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para valor e taxa.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (amount + fee, sender))
        await db.execute("UPDATE accounts SET bank=bank+? WHERE user_id=?", (amount, recipient))
        await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1", (fee,))
        event_id = f"transfer:{sender}:{recipient}:{uuid.uuid4().hex}"
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,fee,note) VALUES(?,?,?,?,?)",
            (sender, "transferencia_enviada", amount, fee, f"Para {recipient}")
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (recipient, "transferencia_recebida", amount, f"De {sender}")
        )
        entries = [
            (event_id, f"customer.bank.{sender}", amount + fee, "debit", "Transferência enviada", guild_id),
            (event_id, f"customer.bank.{recipient}", amount, "credit", "Transferência recebida", guild_id),
        ]
        if fee:
            entries.append((event_id, "treasury.transfer_fees", fee, "credit", "Tarifa de transferência", guild_id))
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",
            entries,
        )
        if idempotency_key is not None:
            await db.execute(
                "INSERT INTO idempotency_keys(idempotency_key,operation,request_hash,result_json) VALUES(?,?,?,?)",
                (idempotency_key, "transfer", request_hash, json.dumps({"fee": fee})),
            )
        await db.commit()
    return fee

async def loan(uid, amount, interest):
    """Bloqueia o fluxo legado, que não possui contrato, reserva nem parcelas seguras.

    Novas solicitações devem usar credit.request_credit pelo comando /loan.
    """
    raise ValueError(
        "O empréstimo legado foi desativado por segurança. "
        "Use /loan para solicitar um contrato pelo Departamento de Crédito."
    )


async def pay_loan(uid, amount):
    """Bloqueia pagamentos do modelo antigo sem contrato e conciliação de parcelas."""
    raise ValueError(
        "O pagamento legado foi desativado por segurança. "
        "Use /payloan para pagar seu contrato registrado."
    )

async def ledger_integrity():
    """Retorna eventos contábeis cujos débitos e créditos não fecham."""
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            """SELECT event_id,
                      COALESCE(SUM(CASE WHEN direction='debit' THEN amount ELSE 0 END),0) AS debits,
                      COALESCE(SUM(CASE WHEN direction='credit' THEN amount ELSE 0 END),0) AS credits
               FROM ledger_entries
               GROUP BY event_id
               HAVING debits != credits
               ORDER BY event_id
               LIMIT 100"""
        )
        return await cur.fetchall()


async def history(uid):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT kind,amount,fee,note,created_at FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (uid,)
        )
        return await cur.fetchall()


async def adjust(admin, target, account, delta, reason):
    if account not in ("bank", "wallet") or delta == 0 or not reason.strip():
        raise ValueError("Dados do ajuste inválidos.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db, "administration")
        require_director(admin)
        await ensure(db, target)
        cur = await db.execute(f"SELECT {account} FROM accounts WHERE user_id=?", (target,))
        if (await cur.fetchone())[0] + delta < 0:
            await db.rollback()
            raise ValueError("O saldo não pode ficar negativo.")
        await db.execute(f"UPDATE accounts SET {account}={account}+? WHERE user_id=?", (delta, target))
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (admin, target, account, delta, reason)
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (target, "ajuste_administrativo", delta, reason)
        )
        event_id = f"admin-adjust:{uuid.uuid4().hex}"
        entries = (
            [
                (event_id, "admin_adjustments", delta, "debit", f"Ajuste autorizado: {reason}"),
                (event_id, f"customer.{account}.{target}", delta, "credit", reason),
            ] if delta > 0 else [
                (event_id, f"customer.{account}.{target}", -delta, "debit", reason),
                (event_id, "admin_adjustments", -delta, "credit", f"Recolhimento autorizado: {reason}"),
            ]
        )
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
            entries
        )
        await db.commit()


def parse_amount(raw):
    total = 0
    for part in raw.lower().split():
        unit, number = part[-1], part[:-1]
        if not number.isdigit():
            raise ValueError("Use formato como 2g 3s 4n.")
        if unit == "g":
            total += int(number) * GALEAO
        elif unit == "s":
            total += int(number) * SICLE
        elif unit == "n":
            total += int(number)
        else:
            raise ValueError("Use g, s ou n.")
    if total <= 0:
        raise ValueError("Informe um valor positivo.")
    return total


def fmt(value):
    g, rem = divmod(value, GALEAO)
    s, n = divmod(rem, SICLE)
    out = []
    if g:
        out.append(f"{g} Galeões")
    if s:
        out.append(f"{s} Sicles")
    if n or not out:
        out.append(f"{n} Nuques")
    return ", ".join(out)


async def idempotency_lookup(db, key, operation, payload):
    """Return a prior result for an identical request, or reject key reuse."""
    if key is None:
        return None
    if not isinstance(key, str) or not key.strip() or len(key) > 128:
        raise ValueError("Identificador da operação inválido.")
    request_hash = hashlib.sha256(
        json.dumps([operation, payload], sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    cur = await db.execute(
        "SELECT operation,request_hash,result_json FROM idempotency_keys WHERE idempotency_key=?",
        (key,),
    )
    previous = await cur.fetchone()
    if previous is None:
        return None
    if previous[0] != operation or previous[1] != request_hash:
        raise ValueError("Este identificador já foi utilizado em outra operação.")
    return json.loads(previous[2])


async def idempotency_store(db, key, operation, payload, result):
    """Persist an idempotency result inside the caller's active transaction."""
    if key is None:
        return
    request_hash = hashlib.sha256(
        json.dumps([operation, payload], sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    await db.execute(
        "INSERT INTO idempotency_keys(idempotency_key,operation,request_hash,result_json) VALUES(?,?,?,?)",
        (key, operation, request_hash, json.dumps(result, sort_keys=True)),
    )


async def record_command_audit(user_id, guild_id, command_name, outcome, error_type=None):
    """Registra metadados mínimos de execução sem armazenar argumentos ou dados financeiros."""
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("Identidade inválida para auditoria.")
    if not isinstance(command_name, str) or not command_name.strip():
        raise ValueError("Nome de comando inválido para auditoria.")
    if outcome not in ("success", "error"):
        raise ValueError("Resultado de comando inválido.")
    safe_error = None
    if outcome == "error" and error_type:
        safe_error = str(error_type)[:120]
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO command_audit(user_id,guild_id,command_name,outcome,error_type) VALUES(?,?,?,?,?)",
            (user_id, guild_id, command_name.strip()[:100], outcome, safe_error),
        )
        await db.commit()
