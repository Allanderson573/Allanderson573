"""Indicadores operacionais privados para a Diretoria-Geral."""
import aiosqlite
from database import DB, get_bank_controls, ledger_integrity
from credit import treasury_balance
from monitoring import database_health

async def admin_overview():
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT COUNT(*) FROM accounts")
        customers=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM transactions WHERE created_at >= datetime('now','-1 day')")
        daily_transactions=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(DISTINCT user_id) FROM transactions WHERE created_at >= datetime('now','-1 day')")
        active_customers=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM support_tickets WHERE status IN ('open','answered')") if await _table_exists(db,"support_tickets") else None
        open_tickets=(await cur.fetchone())[0] if cur else 0
        cur=await db.execute("SELECT COUNT(*) FROM loans WHERE status='active'")
        legacy_loans=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM audit")
        balance_adjustments=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM control_audit")
        control_changes=(await cur.fetchone())[0]
    health=await database_health()
    emergency,modules=await get_bank_controls()
    issues=await ledger_integrity()
    return {
        "customers":customers,"daily_transactions":daily_transactions,"active_customers":active_customers,
        "open_tickets":open_tickets,"legacy_loans":legacy_loans,
        "balance_adjustments":balance_adjustments,"control_changes":control_changes,
        "treasury":await treasury_balance(),"ledger_issues":len(issues),
        "emergency":bool(emergency and emergency[0]),"database_health":health,
        "modules":modules,
    }

async def _table_exists(db,name):
    cur=await db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,))
    return bool(await cur.fetchone())
