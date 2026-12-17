import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, shop, auctions, taxes

class AuctionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"auction.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(shop,"DB",self.path),patch.object(auctions,"DB",self.path),patch.object(taxes,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch=patch.dict("os.environ",{"DIRECTOR_USER_ID":"900"})
        self.env_patch.start()
        await database.init_db();await shop.init_shop();await auctions.init_auctions()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def seed(self):
        await database.balances(1001)
        await database.move(1001,3*database.GALEAO,"bank","wallet","withdraw")
        await shop.buy_item(1001,"quill",1)
        await database.balances(1002)
        await database.move(1002,3*database.GALEAO,"bank","wallet","withdraw")
    async def test_auction_bid_escrow_and_settlement(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        await auctions.place_bid(1002,auction["id"],2*database.GALEAO)
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("UPDATE auctions SET ends_at='2000-01-01T00:00:00+00:00' WHERE id=?",(auction["id"],));await db.commit()
        result=await auctions.settle_auction(auction["id"])
        self.assertEqual(result["status"],"sold")
        self.assertEqual((await shop.get_inventory(1002))[0][2],1)
        self.assertEqual(await database.ledger_integrity(),[])
    async def test_outbid_refunds_previous_bidder(self):
        await self.seed()
        await database.balances(1003)
        await database.move(1003,3*database.GALEAO,"bank","wallet","withdraw")
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        await auctions.place_bid(1002,auction["id"],database.GALEAO)
        before=(await database.balances(1002))[1]
        await auctions.place_bid(1003,auction["id"],2*database.GALEAO)
        self.assertEqual((await database.balances(1002))[1],before+database.GALEAO)
        self.assertEqual(await database.ledger_integrity(),[])
    async def test_no_bid_auction_returns_reserved_item(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("UPDATE auctions SET ends_at='2000-01-01T00:00:00+00:00' WHERE id=?",(auction["id"],))
            await db.commit()
        result=await auctions.settle_auction(auction["id"])
        self.assertEqual(result["status"],"no_bids")
        self.assertEqual((await shop.get_inventory(1001))[0][2],1)

    async def test_auction_tax_is_deducted_from_seller_and_credited_to_treasury(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        await auctions.place_bid(1002,auction["id"],2*database.GALEAO)
        await taxes.configure_tax(900,"auction",1000)
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("UPDATE auctions SET ends_at='2000-01-01T00:00:00+00:00' WHERE id=?",(auction["id"],));await db.commit()
        result=await auctions.settle_auction(auction["id"])
        self.assertEqual(result["gross_amount"],2*database.GALEAO)
        self.assertEqual(result["tax"],(2*database.GALEAO)//10)
        self.assertEqual(result["amount"],result["gross_amount"]-result["tax"])
        self.assertEqual(await database.ledger_integrity(),[])
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
            self.assertEqual((await cur.fetchone())[0],result["tax"])

    async def test_seller_cannot_bid_and_bids_must_increase(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        with self.assertRaises(ValueError):await auctions.place_bid(1001,auction["id"],database.GALEAO)
        await auctions.place_bid(1002,auction["id"],database.GALEAO)
        with self.assertRaises(ValueError):await auctions.place_bid(1003,auction["id"],database.GALEAO)
    async def test_bid_and_settlement_ledger_record_originating_guild(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1)
        await auctions.place_bid(1002,auction["id"],2*database.GALEAO,guild_id=779)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT COUNT(*) FROM ledger_entries WHERE guild_id=779 AND description LIKE '%leilão%'")
            self.assertEqual((await cur.fetchone())[0],2)
            await db.execute("UPDATE auctions SET ends_at='2000-01-01T00:00:00+00:00' WHERE id=?",(auction["id"],))
            await db.commit()
        await auctions.settle_auction(auction["id"],guild_id=779)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT COUNT(*) FROM ledger_entries WHERE guild_id=779 AND description LIKE 'Liquidação%'")
            self.assertEqual((await cur.fetchone())[0],1)
        self.assertEqual(await database.ledger_integrity(),[])


    async def test_replayed_auction_creation_and_bid_are_idempotent(self):
        await self.seed()
        auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1,idempotency_key="auction:create:1")
        replay_auction=await auctions.create_auction(1001,"quill",1,database.GALEAO,1,idempotency_key="auction:create:1")
        self.assertEqual(auction,replay_auction)
        first=await auctions.place_bid(1002,auction["id"],2*database.GALEAO,idempotency_key="auction:bid:1")
        replay=await auctions.place_bid(1002,auction["id"],2*database.GALEAO,idempotency_key="auction:bid:1")
        self.assertEqual(first,replay)
        self.assertEqual(await database.ledger_integrity(),[])


if __name__=="__main__":unittest.main()
