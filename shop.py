"""Loja oficial de Gringotes: catálogo fixo, estoque e inventário transacional."""
import uuid
import aiosqlite

from database import DB, GALEAO, ensure, assert_operation_allowed, idempotency_lookup, idempotency_store

CATALOG = {
    "ink": {"name": "Tinteiro de Tinta Permanente", "description": "Tinta que não desbota em pergaminhos.", "price": GALEAO // 2},
    "quill": {"name": "Pena de Águia", "description": "Uma pena elegante para correspondências.", "price": GALEAO},
    "potionkit": {"name": "Estojo de Poções", "description": "Estojo básico para guardar pequenos frascos.", "price": 2 * GALEAO},
    "safeguard": {"name": "Amuleto de Proteção", "description": "Amuleto decorativo registrado no inventário.", "price": 3 * GALEAO},
    "owlpost": {"name": "Pacote de Selos de Coruja", "description": "Selos oficiais para correspondência bruxa.", "price": GALEAO // 4},
}

async def init_shop():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS shop_items(
            code TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
            price INTEGER NOT NULL CHECK(price>0), stock INTEGER CHECK(stock IS NULL OR stock>=0),
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
        );
        CREATE TABLE IF NOT EXISTS inventory(
            user_id INTEGER NOT NULL, item_code TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity>0),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(user_id,item_code),
            FOREIGN KEY(item_code) REFERENCES shop_items(code)
        );
        CREATE INDEX IF NOT EXISTS idx_inventory_user ON inventory(user_id);
        """)
        for code, item in CATALOG.items():
            await db.execute(
                """INSERT OR IGNORE INTO shop_items(code,name,description,price,stock,active)
                   VALUES(?,?,?,?,NULL,1)""",
                (code, item["name"], item["description"], item["price"]),
            )
        await db.commit()

async def list_shop():
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT code,name,description,price,stock FROM shop_items WHERE active=1 ORDER BY price,code"
        )
        return await cur.fetchall()

async def buy_item(uid, code, quantity=1, guild_id=None, idempotency_key=None):
    if code not in CATALOG or not isinstance(quantity, int) or not 1 <= quantity <= 10:
        raise ValueError("Artigo ou quantidade inválida. Escolha de 1 a 10 unidades.")
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay = await idempotency_lookup(db,idempotency_key,"shop_purchase",{"user_id":uid,"item_code":code,"quantity":quantity})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db, "shop")
        await ensure(db, uid)
        cur = await db.execute(
            "SELECT name,price,stock FROM shop_items WHERE code=? AND active=1", (code,)
        )
        item = await cur.fetchone()
        if not item:
            await db.rollback()
            raise ValueError("Este artigo não está disponível no balcão.")
        name, price, stock = item
        total = price * quantity
        if stock is not None and stock < quantity:
            await db.rollback()
            raise ValueError("O estoque atual não comporta essa quantidade.")
        cur = await db.execute("SELECT wallet FROM accounts WHERE user_id=?", (uid,))
        if (await cur.fetchone())[0] < total:
            await db.rollback()
            raise ValueError("Saldo insuficiente na carteira. Faça um saque antes da compra.")
        await db.execute("UPDATE accounts SET wallet=wallet-? WHERE user_id=?", (total, uid))
        if stock is not None:
            await db.execute("UPDATE shop_items SET stock=stock-? WHERE code=?", (quantity, code))
        await db.execute(
            """INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?)
               ON CONFLICT(user_id,item_code) DO UPDATE SET
               quantity=inventory.quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP""",
            (uid, code, quantity),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (uid, "compra_loja", total, f"{quantity}x {name}"),
        )
        event = f"shop:{uuid.uuid4().hex}"
        await db.executemany(
            """INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id)
               VALUES(?,?,?,?,?,?)""",
            [
                (event, f"customer.wallet.{uid}", total, "debit", f"Compra: {quantity}x {name}", guild_id),
                (event, "shop.revenue", total, "credit", f"Venda: {quantity}x {name}", guild_id),
            ],
        )
        result = {"name": name, "quantity": quantity, "total": total}
        await idempotency_store(db,idempotency_key,"shop_purchase",{"user_id":uid,"item_code":code,"quantity":quantity},result)
        await db.commit()
    return result

async def get_inventory(uid):
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            """SELECT i.item_code,s.name,i.quantity
               FROM inventory i JOIN shop_items s ON s.code=i.item_code
               WHERE i.user_id=? ORDER BY s.name""",
            (uid,),
        )
        return await cur.fetchall()
