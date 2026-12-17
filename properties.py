"""Imóveis bruxos de Gringotes: aquisição única por cliente e ledger balanceado."""
import uuid
import aiosqlite
from database import DB, GALEAO, ensure, assert_operation_allowed

CATALOG = {
    "cottage": {"name":"Casa de Campo", "description":"Uma morada simples nos arredores do mundo bruxo.", "price":25*GALEAO},
    "townhouse": {"name":"Residência Bruxa", "description":"Uma residência confortável para uma família de bruxos.", "price":60*GALEAO},
    "manor": {"name":"Solar Encantado", "description":"Uma propriedade ampla, com jardins e aposentos espaçosos.", "price":95*GALEAO},
}

async def init_properties():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS owned_properties(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            property_code TEXT NOT NULL,
            purchase_price INTEGER NOT NULL CHECK(purchase_price>0),
            purchased_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id,property_code)
        );
        CREATE INDEX IF NOT EXISTS idx_properties_owner ON owned_properties(user_id);
        """)
        await db.commit()

async def list_properties():
    return [(code,item["name"],item["description"],item["price"]) for code,item in CATALOG.items()]

async def buy_property(uid, code):
    if code not in CATALOG:
        raise ValueError("Propriedade desconhecida.")
    await init_properties()
    item=CATALOG[code]
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"properties")
        await ensure(db,uid)
        cur=await db.execute("SELECT 1 FROM owned_properties WHERE user_id=? AND property_code=?",(uid,code))
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Você já possui esta propriedade.")
        cur=await db.execute("SELECT bank FROM accounts WHERE user_id=?",(uid,))
        if (await cur.fetchone())[0] < item["price"]:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para adquirir esta propriedade.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?",(item["price"],uid))
        await db.execute("INSERT INTO owned_properties(user_id,property_code,purchase_price) VALUES(?,?,?)",(uid,code,item["price"]))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,"compra_propriedade",item["price"],item["name"]))
        event=f"property:{uuid.uuid4().hex}"
        await db.executemany(
            "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
            [
                (event,f"customer.bank.{uid}",item["price"],"debit",f"Aquisição: {item['name']}"),
                (event,"properties.asset",item["price"],"credit",f"Ativo imobiliário: {item['name']}"),
            ]
        )
        await db.commit()
    return {"name":item["name"],"price":item["price"]}

async def my_properties(uid):
    await init_properties()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            "SELECT property_code,purchase_price,purchased_at FROM owned_properties WHERE user_id=? ORDER BY purchased_at",
            (uid,)
        )
        rows=await cur.fetchall()
    return [(code,CATALOG[code]["name"],price,date) for code,price,date in rows if code in CATALOG]
