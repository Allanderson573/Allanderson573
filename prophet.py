"""Profeta Diário: boletim público baseado apenas em estatísticas agregadas."""
import aiosqlite
from database import DB

async def _has_table(db,name):
    cur=await db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,))
    return bool(await cur.fetchone())

async def daily_bulletin():
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT COUNT(*) FROM transactions WHERE created_at >= datetime('now','-1 day')")
        transactions=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(DISTINCT user_id) FROM transactions WHERE created_at >= datetime('now','-1 day')")
        active_customers=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM transactions WHERE kind='transferencia_enviada' AND created_at >= datetime('now','-1 day')")
        transfers=(await cur.fetchone())[0]
        market_sales=0
        if await _has_table(db,"market_listings"):
            cur=await db.execute("SELECT COUNT(*) FROM market_listings WHERE status='sold' AND closed_at >= datetime('now','-1 day')")
            market_sales=(await cur.fetchone())[0]
        auction_sales=0
        if await _has_table(db,"auctions"):
            cur=await db.execute("SELECT COUNT(*) FROM auctions WHERE status='sold' AND closed_at >= datetime('now','-1 day')")
            auction_sales=(await cur.fetchone())[0]
    return {"transactions":transactions,"active_customers":active_customers,"transfers":transfers,"market_sales":market_sales,"auction_sales":auction_sales}
