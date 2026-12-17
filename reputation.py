"""Reputação baseada exclusivamente em negócios concluídos no mercado."""
import aiosqlite
from database import DB, assert_operation_allowed
from market import init_market

async def init_reputation():
    await init_market()
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS trade_reviews(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL,
            reviewer_id INTEGER NOT NULL,
            reviewed_user_id INTEGER NOT NULL,
            score INTEGER NOT NULL CHECK(score BETWEEN 1 AND 5),
            comment TEXT NOT NULL CHECK(length(comment) BETWEEN 10 AND 300),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(listing_id,reviewer_id),
            FOREIGN KEY(listing_id) REFERENCES market_listings(id)
        );
        CREATE INDEX IF NOT EXISTS idx_trade_reviews_target ON trade_reviews(reviewed_user_id,created_at);
        """)
        await db.commit()

async def review_trade(reviewer_id,listing_id,score,comment):
    if not isinstance(score,int) or not 1<=score<=5: raise ValueError("A avaliação deve ser de 1 a 5 estrelas.")
    comment=comment.strip()
    if not 10<=len(comment)<=300: raise ValueError("O comentário deve ter entre 10 e 300 caracteres.")
    await init_reputation()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"reputation")
        cur=await db.execute("SELECT seller_id,buyer_id,status FROM market_listings WHERE id=?",(listing_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Negócio não encontrado.")
        seller,buyer,status=row
        if status!="sold" or buyer is None: await db.rollback(); raise ValueError("Só é possível avaliar negócios concluídos.")
        if reviewer_id==seller: target=buyer
        elif reviewer_id==buyer: target=seller
        else: await db.rollback(); raise ValueError("Apenas comprador e vendedor podem avaliar este negócio.")
        try:
            await db.execute("INSERT INTO trade_reviews(listing_id,reviewer_id,reviewed_user_id,score,comment) VALUES(?,?,?,?,?)",(listing_id,reviewer_id,target,score,comment))
        except aiosqlite.IntegrityError:
            await db.rollback(); raise ValueError("Você já avaliou este negócio.")
        await db.commit()
    return target

async def get_reputation(user_id):
    await init_reputation()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT COUNT(*),COALESCE(AVG(score),0) FROM trade_reviews WHERE reviewed_user_id=?",(user_id,))
        count,average=await cur.fetchone()
        cur=await db.execute("SELECT score,comment,created_at FROM trade_reviews WHERE reviewed_user_id=? ORDER BY id DESC LIMIT 5",(user_id,))
        reviews=await cur.fetchall()
    return {"count":count,"average":round(average,2),"reviews":reviews}
