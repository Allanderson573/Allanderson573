"""Cofres pessoais de Gringotes. Saldos ficam separados da conta bancária."""
import uuid
import aiosqlite
from database import DB, ensure, GALEAO, fmt, assert_operation_allowed, idempotency_lookup, idempotency_store

VAULT_TYPES={
 "standard":{"title":"Cofre Padrão","security":"Fechadura encantada"},
 "reinforced":{"title":"Cofre Reforçado","security":"Tranca dupla e selo de proteção"},
 "enchanted":{"title":"Cofre Encantado","security":"Proteção mágica avançada"},
}
MAX_VAULTS=3

async def init_vaults():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS personal_vaults(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          name TEXT NOT NULL, vault_type TEXT NOT NULL, balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0),
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(user_id,name)
        );
        CREATE INDEX IF NOT EXISTS idx_vault_owner ON personal_vaults(user_id,id);
        """)
        await db.commit()

async def open_vault(uid,name,vault_type):
    await init_vaults()
    name=" ".join(name.strip().split())
    if not name or len(name)>32: raise ValueError("O nome do cofre deve ter entre 1 e 32 caracteres.")
    if vault_type not in VAULT_TYPES: raise ValueError("Tipo de cofre inválido.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db,idempotency_key,"vault_deposit",{"user_id":uid,"vault_id":vault_id,"amount":amount})
        if replay is not None:
            await db.rollback()
            return int(replay["amount"])
        await assert_operation_allowed(db,"vaults"); await ensure(db,uid)
        cur=await db.execute("SELECT COUNT(*) FROM personal_vaults WHERE user_id=?",(uid,))
        if (await cur.fetchone())[0]>=MAX_VAULTS:
            await db.rollback(); raise ValueError("Cada cliente pode manter até três cofres.")
        try:
            cur=await db.execute("INSERT INTO personal_vaults(user_id,name,vault_type) VALUES(?,?,?)",(uid,name,vault_type))
        except aiosqlite.IntegrityError:
            await db.rollback(); raise ValueError("Você já possui um cofre com esse nome.")
        await db.commit()
    return cur.lastrowid,VAULT_TYPES[vault_type]

async def list_vaults(uid):
    await init_vaults()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,name,vault_type,balance,created_at FROM personal_vaults WHERE user_id=? ORDER BY id",(uid,))
        return await cur.fetchall()

async def move_to_vault(uid,vault_id,amount,guild_id=None,idempotency_key=None):
    if amount<=0: raise ValueError("Informe um valor positivo.")
    await init_vaults()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db,idempotency_key,"vault_deposit",{"user_id":uid,"vault_id":vault_id,"amount":amount})
        if replay is not None:
            await db.rollback()
            return int(replay["amount"])
        await assert_operation_allowed(db,"vaults"); await ensure(db,uid)
        cur=await db.execute("SELECT bank FROM accounts WHERE user_id=?",(uid,))
        if (await cur.fetchone())[0]<amount:
            await db.rollback(); raise ValueError("Saldo bancário insuficiente.")
        cur=await db.execute("SELECT id FROM personal_vaults WHERE id=? AND user_id=?",(vault_id,uid))
        if not await cur.fetchone():
            await db.rollback(); raise ValueError("Cofre não encontrado ou não pertence a você.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?",(amount,uid))
        await db.execute("UPDATE personal_vaults SET balance=balance+? WHERE id=?",(amount,vault_id))
        event=uuid.uuid4().hex
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,"vault_deposit",amount,f"Depósito no cofre #{vault_id}"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[(f"vault:{event}",f"customer.bank.{uid}",amount,"debit",f"Depósito no cofre #{vault_id}",guild_id),(f"vault:{event}",f"customer.vault.{vault_id}",amount,"credit",f"Depósito no cofre #{vault_id}",guild_id)])
        await idempotency_store(db,idempotency_key,"vault_deposit",{"user_id":uid,"vault_id":vault_id,"amount":amount},{"amount":amount})
        await db.commit()
    return amount


async def withdraw_from_vault(uid,vault_id,amount,guild_id=None,idempotency_key=None):
    if amount<=0: raise ValueError("Informe um valor positivo.")
    await init_vaults()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db,idempotency_key,"vault_withdraw",{"user_id":uid,"vault_id":vault_id,"amount":amount})
        if replay is not None:
            await db.rollback()
            return int(replay["amount"])
        await assert_operation_allowed(db,"vaults"); await ensure(db,uid)
        cur=await db.execute("SELECT balance FROM personal_vaults WHERE id=? AND user_id=?",(vault_id,uid))
        row=await cur.fetchone()
        if not row:
            await db.rollback(); raise ValueError("Cofre não encontrado ou não pertence a você.")
        if row[0]<amount:
            await db.rollback(); raise ValueError("O cofre não possui saldo suficiente.")
        await db.execute("UPDATE personal_vaults SET balance=balance-? WHERE id=?",(amount,vault_id))
        await db.execute("UPDATE accounts SET bank=bank+? WHERE user_id=?",(amount,uid))
        event=uuid.uuid4().hex
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,"vault_withdraw",amount,f"Resgate do cofre #{vault_id}"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[(f"vault:{event}",f"customer.vault.{vault_id}",amount,"debit",f"Resgate do cofre #{vault_id}",guild_id),(f"vault:{event}",f"customer.bank.{uid}",amount,"credit",f"Resgate do cofre #{vault_id}",guild_id)])
        await idempotency_store(db,idempotency_key,"vault_withdraw",{"user_id":uid,"vault_id":vault_id,"amount":amount},{"amount":amount})
        await db.commit()
    return amount
