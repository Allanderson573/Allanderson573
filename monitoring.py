"""Verificações de integridade e disponibilidade do banco local."""
import aiosqlite
from database import DB, ledger_integrity

async def database_health():
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("PRAGMA quick_check")
        quick=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM accounts")
        accounts=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM transactions")
        transactions=(await cur.fetchone())[0]
        cur=await db.execute("SELECT MAX(created_at) FROM transactions")
        last=(await cur.fetchone())[0]
    issues=await ledger_integrity()
    healthy=quick=="ok" and not issues
    return {"healthy":healthy,"sqlite_check":quick,"accounts":accounts,"transactions":transactions,"last_transaction":last,"ledger_issues":len(issues)}
