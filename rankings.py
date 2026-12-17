"""Classificação patrimonial: agrega saldos bancários, carteira, poupança e cofres."""
import aiosqlite
from database import DB
from vaults import init_vaults
from properties import init_properties

async def get_net_worth(uid):
    await init_vaults()
    await init_properties()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT COALESCE(a.bank,0)+COALESCE(a.wallet,0)
                 +COALESCE((SELECT balance FROM savings_accounts WHERE user_id=?),0)
                 +COALESCE((SELECT SUM(balance) FROM personal_vaults WHERE user_id=?),0)
                 +COALESCE((SELECT SUM(purchase_price) FROM owned_properties WHERE user_id=?),0)
               FROM accounts a WHERE a.user_id=?""",(uid,uid,uid,uid)
        )
        row=await cur.fetchone()
        return row[0] if row else 0

async def get_richest(limit=10):
    await init_vaults()
    await init_properties()
    limit=max(1,min(int(limit),25))
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT a.user_id,a.bank+a.wallet
                 +COALESCE(s.balance,0)
                 +COALESCE(v.total,0)
                 +COALESCE(p.total,0) AS net_worth
               FROM accounts a
               LEFT JOIN savings_accounts s ON s.user_id=a.user_id
               LEFT JOIN (SELECT user_id,SUM(balance) total FROM personal_vaults GROUP BY user_id) v ON v.user_id=a.user_id
               LEFT JOIN (SELECT user_id,SUM(purchase_price) total FROM owned_properties GROUP BY user_id) p ON p.user_id=a.user_id
               ORDER BY net_worth DESC,a.user_id ASC LIMIT ?""",(limit,)
        )
        return await cur.fetchall()
