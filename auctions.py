"""Leilões com reserva de Galeões em custódia e liquidação atômica."""
import uuid
from datetime import datetime, timedelta, timezone
import aiosqlite
from database import DB, ensure, assert_operation_allowed, idempotency_lookup, idempotency_store
from shop import init_shop
from taxes import init_taxes, get_tax_rate

async def init_auctions():
    await init_shop()
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS auctions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER NOT NULL,
            item_code TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity>0),
            starting_bid INTEGER NOT NULL CHECK(starting_bid>0),
            high_bid INTEGER NOT NULL DEFAULT 0 CHECK(high_bid>=0),
            high_bidder INTEGER,
            ends_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','sold','no_bids','cancelled')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            closed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_auctions_active ON auctions(status,ends_at);
        """)
        await db.commit()

async def create_auction(seller_id,item_code,quantity,starting_bid,duration_hours=24,idempotency_key=None):
    if not isinstance(quantity,int) or not 1<=quantity<=10 or not isinstance(starting_bid,int) or starting_bid<=0:
        raise ValueError("Quantidade ou lance inicial inválido.")
    if not isinstance(duration_hours,int) or not 1<=duration_hours<=168:
        raise ValueError("A duração deve ser de 1 a 168 horas.")
    await init_auctions()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"auction_create",{"seller_id":seller_id,"item_code":item_code,"quantity":quantity,"starting_bid":starting_bid,"duration_hours":duration_hours})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db,"auctions")
        cur=await db.execute("SELECT name FROM shop_items WHERE code=? AND active=1",(item_code,))
        item=await cur.fetchone()
        if not item:
            await db.rollback();raise ValueError("Artigo indisponível para leilão.")
        cur=await db.execute("SELECT quantity FROM inventory WHERE user_id=? AND item_code=?",(seller_id,item_code))
        row=await cur.fetchone()
        if not row or row[0]<quantity:
            await db.rollback();raise ValueError("Você não possui essa quantidade para leiloar.")
        if row[0] == quantity:
            await db.execute("DELETE FROM inventory WHERE user_id=? AND item_code=?",(seller_id,item_code))
        else:
            await db.execute("UPDATE inventory SET quantity=quantity-?,updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND item_code=?",(quantity,seller_id,item_code))
        ends=(datetime.now(timezone.utc)+timedelta(hours=duration_hours)).isoformat()
        cur=await db.execute(
            "INSERT INTO auctions(seller_id,item_code,quantity,starting_bid,ends_at) VALUES(?,?,?,?,?)",
            (seller_id,item_code,quantity,starting_bid,ends)
        )
        auction_id=cur.lastrowid
        result={"id":auction_id,"name":item[0],"quantity":quantity,"ends_at":ends}
        await idempotency_store(db,idempotency_key,"auction_create",{"seller_id":seller_id,"item_code":item_code,"quantity":quantity,"starting_bid":starting_bid,"duration_hours":duration_hours},result)
        await db.commit()
    return result

async def list_auctions(limit=15):
    await init_auctions()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT a.id,a.seller_id,s.name,a.quantity,a.high_bid,a.high_bidder,a.starting_bid,a.ends_at
               FROM auctions a JOIN shop_items s ON s.code=a.item_code
               WHERE a.status='active' ORDER BY a.ends_at LIMIT ?""",(max(1,min(int(limit),25)),)
        )
        return await cur.fetchall()

async def place_bid(bidder_id,auction_id,amount,guild_id=None,idempotency_key=None):
    if not isinstance(amount,int) or amount<=0:raise ValueError("O lance deve ser um valor positivo.")
    await init_auctions()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"auction_bid",{"bidder_id":bidder_id,"auction_id":auction_id,"amount":amount})
        if replay is not None:
            await db.rollback()
            return replay
        await assert_operation_allowed(db,"auctions")
        cur=await db.execute(
            "SELECT seller_id,high_bid,high_bidder,starting_bid,ends_at,status FROM auctions WHERE id=?",
            (auction_id,)
        )
        row=await cur.fetchone()
        if not row:
            await db.rollback();raise ValueError("Leilão não encontrado.")
        seller,old_bid,old_bidder,starting,ends,status=row
        if status!="active" or datetime.now(timezone.utc)>=datetime.fromisoformat(ends):
            await db.rollback();raise ValueError("Este leilão já foi encerrado ou seu prazo terminou.")
        if bidder_id==seller:
            await db.rollback();raise ValueError("O anunciante não pode dar lances no próprio leilão.")
        minimum=max(starting,old_bid+1)
        if amount<minimum:
            await db.rollback();raise ValueError(f"O próximo lance deve ser de pelo menos {minimum} nuques.")
        await ensure(db,bidder_id)
        if old_bidder is not None:await ensure(db,old_bidder)
        cur=await db.execute("SELECT wallet FROM accounts WHERE user_id=?",(bidder_id,))
        if (await cur.fetchone())[0]+(old_bid if old_bidder==bidder_id else 0)<amount:
            await db.rollback();raise ValueError("Saldo insuficiente na carteira para cobrir o lance.")
        if old_bidder is not None:
            await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(old_bid,old_bidder))
        await db.execute("UPDATE accounts SET wallet=wallet-? WHERE user_id=?",(amount,bidder_id))
        await db.execute("UPDATE auctions SET high_bid=?,high_bidder=? WHERE id=?",(amount,bidder_id,auction_id))
        event=f"auctionbid:{uuid.uuid4().hex}"
        entries=[]
        if old_bidder is not None:
            entries.extend([
                (event,f"auction.escrow.{auction_id}",old_bid,"debit",f"Devolução do lance anterior no leilão #{auction_id}"),
                (event,f"customer.wallet.{old_bidder}",old_bid,"credit",f"Lance superado no leilão #{auction_id}"),
            ])
        entries.extend([
            (event,f"customer.wallet.{bidder_id}",amount,"debit",f"Lance no leilão #{auction_id}"),
            (event,f"auction.escrow.{auction_id}",amount,"credit",f"Valor em custódia no leilão #{auction_id}"),
        ])
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[(event,code,amount,direction,description,guild_id) for event,code,amount,direction,description in entries])
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(bidder_id,"auction_bid",amount,f"Leilão #{auction_id}"))
        if old_bidder is not None:
            await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(old_bidder,"auction_refund",old_bid,f"Lance superado no leilão #{auction_id}"))
        result={"amount":amount,"previous_bidder":old_bidder}
        await idempotency_store(db,idempotency_key,"auction_bid",{"bidder_id":bidder_id,"auction_id":auction_id,"amount":amount},result)
        await db.commit()
    return result

async def settle_auction(auction_id,guild_id=None):
    await init_auctions()
    await init_taxes()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"auctions")
        cur=await db.execute(
            "SELECT seller_id,item_code,quantity,high_bid,high_bidder,ends_at,status FROM auctions WHERE id=?",
            (auction_id,)
        )
        row=await cur.fetchone()
        if not row:
            await db.rollback();raise ValueError("Leilão não encontrado.")
        seller,code,quantity,bid,bidder,ends,status=row
        if status!="active":
            await db.rollback();raise ValueError("Este leilão já foi liquidado.")
        if datetime.now(timezone.utc)<datetime.fromisoformat(ends):
            await db.rollback();raise ValueError("O prazo do leilão ainda não terminou.")
        if bidder is None:
            await db.execute("INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?) ON CONFLICT(user_id,item_code) DO UPDATE SET quantity=quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP",(seller,code,quantity))
            await db.execute("UPDATE auctions SET status='no_bids',closed_at=CURRENT_TIMESTAMP WHERE id=?",(auction_id,))
            await db.commit()
            return {"status":"no_bids","seller_id":seller,"quantity":quantity}
        await ensure(db,seller)
        tax_bps=await get_tax_rate(db,"auction")
        tax=(bid*tax_bps)//10000
        seller_net=bid-tax
        await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(seller_net,seller))
        if tax:
            await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(tax,))
        await db.execute("INSERT INTO inventory(user_id,item_code,quantity) VALUES(?,?,?) ON CONFLICT(user_id,item_code) DO UPDATE SET quantity=quantity+excluded.quantity,updated_at=CURRENT_TIMESTAMP",(bidder,code,quantity))
        await db.execute("UPDATE auctions SET status='sold',closed_at=CURRENT_TIMESTAMP WHERE id=?",(auction_id,))
        event=f"auctionsettle:{uuid.uuid4().hex}"
        entries=[
            (event,f"auction.escrow.{auction_id}",bid,"debit",f"Liquidação do leilão #{auction_id}"),
            (event,f"customer.wallet.{seller}",seller_net,"credit",f"Pagamento recebido no leilão #{auction_id}"),
        ]
        if tax:
            entries.append((event,"treasury.reserve",tax,"credit",f"Imposto mágico do leilão #{auction_id}"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[(event,code,amount,direction,description,guild_id) for event,code,amount,direction,description in entries])
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(seller,"auction_sale",seller_net,f"Leilão #{auction_id}"))
        if tax:
            await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(seller,"imposto_magico",tax,f"Tributo do leilão #{auction_id}"))
        await db.commit()
    return {"status":"sold","seller_id":seller,"buyer_id":bidder,"amount":seller_net,"gross_amount":bid,"tax":tax,"quantity":quantity}

async def settle_expired_auctions():
    await init_auctions()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id FROM auctions WHERE status='active' AND ends_at<=?",(datetime.now(timezone.utc).isoformat(),))
        ids=[row[0] for row in await cur.fetchall()]
    results=[]
    for auction_id in ids:
        try:results.append(await settle_auction(auction_id))
        except ValueError:continue
    return results
