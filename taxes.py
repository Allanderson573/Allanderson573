"""Configuração de impostos mágicos; taxa inicial zero até decisão da Diretoria."""
import aiosqlite
from database import DB, assert_operation_allowed, require_director

OPERATIONS={"market":"venda no Mercado Bruxo","auction":"venda em leilão"}

async def init_taxes():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS magical_tax_rules(
            operation TEXT PRIMARY KEY,
            rate_bps INTEGER NOT NULL DEFAULT 0 CHECK(rate_bps BETWEEN 0 AND 10000),
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS magical_tax_audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER NOT NULL,
            operation TEXT NOT NULL,
            old_rate_bps INTEGER NOT NULL,
            new_rate_bps INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        for operation in OPERATIONS:
            await db.execute("INSERT OR IGNORE INTO magical_tax_rules(operation,rate_bps) VALUES(?,0)",(operation,))
        await db.commit()

async def get_tax_rate(db,operation):
    if operation not in OPERATIONS: raise ValueError("Tipo de operação tributária inválido.")
    cur=await db.execute("SELECT rate_bps FROM magical_tax_rules WHERE operation=?",(operation,))
    row=await cur.fetchone()
    return row[0] if row else 0

async def configure_tax(admin_id,operation,rate_bps):
    require_director(admin_id)
    if operation not in OPERATIONS or not isinstance(rate_bps,int) or not 0<=rate_bps<=10000:
        raise ValueError("Informe uma operação válida e uma taxa entre 0 e 10.000 pontos-base.")
    await init_taxes()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"taxes")
        old=await get_tax_rate(db,operation)
        await db.execute("UPDATE magical_tax_rules SET rate_bps=?,updated_by=?,updated_at=CURRENT_TIMESTAMP WHERE operation=?",(rate_bps,admin_id,operation))
        await db.execute("INSERT INTO magical_tax_audit(admin_id,operation,old_rate_bps,new_rate_bps) VALUES(?,?,?,?)",(admin_id,operation,old,rate_bps))
        await db.commit()
    return old,rate_bps

async def tax_status():
    await init_taxes()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT operation,rate_bps,updated_by,updated_at FROM magical_tax_rules ORDER BY operation")
        return await cur.fetchall()
