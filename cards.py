"""Cartão virtual interno de Gringotes; não é um cartão de pagamento real."""
import hashlib
import uuid
import aiosqlite
from database import DB, ensure, assert_operation_allowed, idempotency_lookup, idempotency_store
from shop import init_shop

DEFAULT_DAILY_LIMIT=10*493
MAX_DAILY_LIMIT=100*493

async def init_cards():
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS virtual_cards(
            user_id INTEGER PRIMARY KEY,
            token_hash TEXT NOT NULL UNIQUE,
            last4 TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','locked')),
            daily_limit INTEGER NOT NULL DEFAULT 4930 CHECK(daily_limit BETWEEN 0 AND 49300),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS card_spends(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL CHECK(amount>0),
            item_code TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_card_spends_daily ON card_spends(user_id,created_at);
        """)
        await db.commit()

async def issue_card(user_id):
    await init_cards()
    token=uuid.uuid4().hex+uuid.uuid4().hex
    token_hash=hashlib.sha256(token.encode()).hexdigest()
    last4=token[-4:].upper()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"card_purchase",{"user_id":user_id,"item_code":item_code,"quantity":quantity})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db,"cards")
        await ensure(db,user_id)
        cur=await db.execute("SELECT last4,status,daily_limit FROM virtual_cards WHERE user_id=?",(user_id,))
        row=await cur.fetchone()
        if row:
            await db.rollback(); raise ValueError("Você já possui um cartão virtual. Consulte /mycard.")
        await db.execute("INSERT INTO virtual_cards(user_id,token_hash,last4) VALUES(?,?,?)",(user_id,token_hash,last4))
        await db.commit()
    return {"last4":last4,"daily_limit":DEFAULT_DAILY_LIMIT}

async def card_details(user_id):
    await init_cards()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT last4,status,daily_limit,created_at FROM virtual_cards WHERE user_id=?",(user_id,))
        row=await cur.fetchone()
        if not row:return None
        last4,status,limit,created=row
        cur=await db.execute("SELECT COALESCE(SUM(amount),0) FROM card_spends WHERE user_id=? AND date(created_at)=date('now')",(user_id,))
        spent=(await cur.fetchone())[0]
    return {"last4":last4,"status":status,"daily_limit":limit,"spent_today":spent,"available_today":max(0,limit-spent),"created_at":created}

async def set_card_locked(user_id,locked):
    await init_cards()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"cards")
        cur=await db.execute("SELECT status FROM virtual_cards WHERE user_id=?",(user_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Você ainda não possui cartão virtual.")
        status="locked" if locked else "active"
        await db.execute("UPDATE virtual_cards SET status=?,updated_at=CURRENT_TIMESTAMP WHERE user_id=?",(status,user_id))
        await db.commit()
    return status

async def set_card_limit(user_id,amount):
    if not isinstance(amount,int) or not 0<=amount<=MAX_DAILY_LIMIT:
        raise ValueError("O limite diário deve ficar entre 0 e 100 Galeões.")
    await init_cards()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"cards")
        cur=await db.execute("SELECT 1 FROM virtual_cards WHERE user_id=?",(user_id,))
        if not await cur.fetchone(): await db.rollback(); raise ValueError("Você ainda não possui cartão virtual.")
        await db.execute("UPDATE virtual_cards SET daily_limit=?,updated_at=CURRENT_TIMESTAMP WHERE user_id=?",(amount,user_id))
        await db.commit()
    return amount

async def pay_with_card(user_id,item_code,quantity=1,guild_id=None,idempotency_key=None):
    if not isinstance(quantity,int) or not 1<=quantity<=10: raise ValueError("A quantidade deve ficar entre 1 e 10 unidades.")
    await init_cards()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"cards")
        await assert_operation_allowed(db,"shop")
        cur=await db.execute("SELECT status,daily_limit FROM virtual_cards WHERE user_id=?",(user_id,))
        card=await cur.fetchone()
        if not card: await db.rollback(); raise ValueError("Você ainda não possui cartão virtual.")
        status,daily_limit=card
        if status!="active": await db.rollback(); raise ValueError("Seu cartão está bloqueado. Desbloqueie-o antes de comprar.")
        cur=await db.execute("SELECT name,price,stock FROM shop_items WHERE code=? AND active=1",(item_code,))
        item=await cur.fetchone()
        if not item: await db.rollback(); raise ValueError("Artigo indisponível no balcão.")
        name,price,stock=item; total=price*quantity
        if stock is not None and stock<quantity: await db.rollback(); raise ValueError("Estoque insuficiente.")
        cur=await db.execute("SELECT COALESCE(SUM(amount),0) FROM card_spends WHERE user_id=? AND date(created_at)=date('now')",(user_id,))
        spent=(await cur.fetchone())[0]
        if spent+total>daily_limit: await db.rollback(); raise ValueError("O limite diário do cartão seria ultrapassado.")
        await ensure(db,user_id)
        cur=await db.execute("SELECT bank FROM accounts WHERE user_id=?",(user_id,))
        if (await cur.fetchone())[0]<total: await db.rollback(); raise ValueError("Saldo bancário insuficiente para esta compra.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?",(total,user_id))
        if stock is not None: await db.execute("UPDATE shop_items SET stock=stock-? WHERE code=?",(quantity,item_code))
        await db.execute("INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?) ON CONFLICT(user_id,item_code) DO UPDATE SET quantity=quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP",(user_id,item_code,quantity))
        await db.execute("INSERT INTO card_spends(user_id,amount,item_code) VALUES(?,?,?)",(user_id,total,item_code))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(user_id,"compra_cartao",total,f"{quantity}x {name}"))
        event=f"cardpurchase:{uuid.uuid4().hex}"
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
            (event,f"customer.bank.{user_id}",total,"debit",f"Compra com cartão virtual: {quantity}x {name}",guild_id),
            (event,"shop.revenue",total,"credit",f"Venda por cartão virtual: {quantity}x {name}",guild_id),
        ])
        result={"name":name,"quantity":quantity,"total":total}
        await idempotency_store(db,idempotency_key,"card_purchase",{"user_id":user_id,"item_code":item_code,"quantity":quantity},result)
        await db.commit()
    return result
