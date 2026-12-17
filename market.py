"""Mercado entre clientes: anúncios reservam itens e compras são atômicas."""
import uuid
import aiosqlite

from database import DB, ensure, assert_operation_allowed, idempotency_lookup, idempotency_store
from shop import init_shop
from taxes import init_taxes, get_tax_rate

async def init_market():
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS market_listings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER NOT NULL,
            item_code TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            unit_price INTEGER NOT NULL CHECK(unit_price > 0),
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','sold','cancelled')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            buyer_id INTEGER,
            closed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_market_active ON market_listings(status,id);
        CREATE INDEX IF NOT EXISTS idx_market_seller ON market_listings(seller_id,status);
        """)
        await db.commit()

async def create_listing(seller_id, item_code, quantity, unit_price, idempotency_key=None):
    if not isinstance(quantity,int) or not 1 <= quantity <= 20 or not isinstance(unit_price,int) or unit_price <= 0:
        raise ValueError("Quantidade ou preço inválido.")
    await init_market()
    await init_taxes()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"market_listing_create",{"seller_id":seller_id,"item_code":item_code,"quantity":quantity,"unit_price":unit_price})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db,"market")
        cur=await db.execute("SELECT name FROM shop_items WHERE code=? AND active=1",(item_code,))
        item=await cur.fetchone()
        if not item:
            await db.rollback()
            raise ValueError("Artigo não encontrado ou indisponível.")
        cur=await db.execute("SELECT quantity FROM inventory WHERE user_id=? AND item_code=?",(seller_id,item_code))
        row=await cur.fetchone()
        if not row or row[0] < quantity:
            await db.rollback()
            raise ValueError("Você não possui essa quantidade disponível.")
        if row[0] == quantity:
            await db.execute("DELETE FROM inventory WHERE user_id=? AND item_code=?",(seller_id,item_code))
        else:
            await db.execute("UPDATE inventory SET quantity=quantity-?,updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND item_code=?",(quantity,seller_id,item_code))
        cur=await db.execute(
            "INSERT INTO market_listings(seller_id,item_code,quantity,unit_price) VALUES(?,?,?,?)",
            (seller_id,item_code,quantity,unit_price)
        )
        listing_id=cur.lastrowid
        result={"id":listing_id,"name":item[0],"quantity":quantity,"unit_price":unit_price}
        await idempotency_store(db,idempotency_key,"market_listing_create",{"seller_id":seller_id,"item_code":item_code,"quantity":quantity,"unit_price":unit_price},result)
        await db.commit()
    return result

async def list_listings(limit=15):
    await init_market()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT l.id,l.seller_id,s.name,l.quantity,l.unit_price
               FROM market_listings l JOIN shop_items s ON s.code=l.item_code
               WHERE l.status='active' ORDER BY l.id DESC LIMIT ?""",(max(1,min(int(limit),25)),)
        )
        return await cur.fetchall()

async def buy_listing(buyer_id, listing_id, guild_id=None, idempotency_key=None):
    await init_market()
    await init_taxes()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"market_purchase",{"buyer_id":buyer_id,"listing_id":listing_id})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db,"market")
        cur=await db.execute(
            "SELECT seller_id,item_code,quantity,unit_price FROM market_listings WHERE id=? AND status='active'",
            (listing_id,)
        )
        row=await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("Este anúncio não está mais disponível.")
        seller_id,item_code,quantity,unit_price=row
        if seller_id == buyer_id:
            await db.rollback()
            raise ValueError("Não é possível comprar seu próprio anúncio.")
        await ensure(db,buyer_id)
        await ensure(db,seller_id)
        total=quantity*unit_price
        tax_bps=await get_tax_rate(db,"market")
        tax=(total*tax_bps)//10000
        seller_net=total-tax
        cur=await db.execute("SELECT wallet FROM accounts WHERE user_id=?",(buyer_id,))
        if (await cur.fetchone())[0] < total:
            await db.rollback()
            raise ValueError("Saldo insuficiente na carteira.")
        await db.execute("UPDATE accounts SET wallet=wallet-? WHERE user_id=?",(total,buyer_id))
        await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(seller_net,seller_id))
        if tax:
            await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(tax,))
        await db.execute(
            "INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?) ON CONFLICT(user_id,item_code) DO UPDATE SET quantity=quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP",
            (buyer_id,item_code,quantity)
        )
        await db.execute(
            "UPDATE market_listings SET status='sold',buyer_id=?,closed_at=CURRENT_TIMESTAMP WHERE id=? AND status='active'",
            (buyer_id,listing_id)
        )
        event=f"market:{uuid.uuid4().hex}"
        entries=[
            (event,f"customer.wallet.{buyer_id}",total,"debit",f"Compra de anúncio #{listing_id}"),
            (event,f"customer.wallet.{seller_id}",seller_net,"credit",f"Venda de anúncio #{listing_id}"),
        ]
        if tax:
            entries.append((event,"treasury.reserve",tax,"credit",f"Imposto mágico da venda #{listing_id}"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[(event,code,amount,direction,description,guild_id) for event,code,amount,direction,description in entries])
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(buyer_id,"compra_mercado",total,f"Anúncio #{listing_id}"))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(seller_id,"venda_mercado",seller_net,f"Anúncio #{listing_id}"))
        if tax:
            await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(seller_id,"imposto_magico",tax,f"Tributo da venda #{listing_id}"))
        result={"seller_id":seller_id,"total":total,"seller_net":seller_net,"tax":tax,"quantity":quantity}
        await idempotency_store(db,idempotency_key,"market_purchase",{"buyer_id":buyer_id,"listing_id":listing_id},result)
        await db.commit()
    return result

async def cancel_listing(seller_id, listing_id):
    await init_market()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"market")
        cur=await db.execute(
            "SELECT item_code,quantity FROM market_listings WHERE id=? AND seller_id=? AND status='active'",
            (listing_id,seller_id)
        )
        row=await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("Anúncio inexistente, encerrado ou pertencente a outro cliente.")
        code,quantity=row
        await db.execute(
            "INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?) ON CONFLICT(user_id,item_code) DO UPDATE SET quantity=quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP",
            (seller_id,code,quantity)
        )
        await db.execute("UPDATE market_listings SET status='cancelled',closed_at=CURRENT_TIMESTAMP WHERE id=?",(listing_id,))
        await db.commit()
    return quantity
