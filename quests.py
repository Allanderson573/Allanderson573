"""Missões diárias mágicas validadas pelo histórico real de operações."""
from datetime import datetime, timezone
import aiosqlite
from database import DB, assert_operation_allowed

QUESTS={
 "dailyreward":{"title":"Presente dos Duendes","description":"Reivindique sua recompensa diária.","transaction":"daily_reward","xp":25},
 "workshift":{"title":"Dever Cumprido","description":"Conclua um expediente em sua profissão.","transaction":"job_salary","xp":40},
 "shoppurchase":{"title":"Cliente do Beco","description":"Adquira um artigo na loja de Gringotes.","transaction":"compra_loja","xp":30},
 "transfer":{"title":"Correspondência Financeira","description":"Envie uma transferência bancária.","transaction":"transferencia_enviada","xp":20},
}

async def init_quests():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS quest_claims(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            quest_code TEXT NOT NULL,
            period TEXT NOT NULL,
            xp INTEGER NOT NULL CHECK(xp>0),
            claimed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id,quest_code,period)
        );
        CREATE INDEX IF NOT EXISTS idx_quest_user_period ON quest_claims(user_id,period);
        """)
        await db.commit()

async def daily_quests(uid):
    await init_quests()
    period=datetime.now(timezone.utc).date().isoformat()
    async with aiosqlite.connect(DB) as db:
        rows=[]
        for code,quest in QUESTS.items():
            cur=await db.execute(
                "SELECT 1 FROM transactions WHERE user_id=? AND kind=? AND date(created_at)=date('now') LIMIT 1",
                (uid,quest["transaction"])
            )
            completed=bool(await cur.fetchone())
            cur=await db.execute("SELECT 1 FROM quest_claims WHERE user_id=? AND quest_code=? AND period=?",(uid,code,period))
            claimed=bool(await cur.fetchone())
            rows.append({"code":code,"title":quest["title"],"description":quest["description"],"xp":quest["xp"],"completed":completed,"claimed":claimed})
        return rows

async def claim_quest(uid,code):
    if code not in QUESTS:raise ValueError("Missão desconhecida.")
    await init_quests()
    period=datetime.now(timezone.utc).date().isoformat()
    quest=QUESTS[code]
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"rewards")
        cur=await db.execute(
            "SELECT 1 FROM transactions WHERE user_id=? AND kind=? AND date(created_at)=date('now') LIMIT 1",
            (uid,quest["transaction"])
        )
        if not await cur.fetchone():
            await db.rollback();raise ValueError("Missão ainda não concluída. Realize a atividade indicada e tente novamente.")
        try:
            await db.execute("INSERT INTO quest_claims(user_id,quest_code,period,xp) VALUES(?,?,?,?)",(uid,code,period,quest["xp"]))
        except aiosqlite.IntegrityError:
            await db.rollback();raise ValueError("Você já recebeu a experiência desta missão hoje.")
        await db.commit()
    return quest["xp"]
