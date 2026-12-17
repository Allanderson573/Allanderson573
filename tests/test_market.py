import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database, shop, market, taxes

class MarketTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"market.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(shop,"DB",self.path),patch.object(market,"DB",self.path),patch.object(taxes,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch=patch.dict("os.environ",{"DIRECTOR_USER_ID":"900"})
        self.env_patch.start()
        await database.init_db()
        await shop.init_shop()
        await market.init_market()

    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()

    async def seed(self):
        await database.balances(601)
        await database.move(601,3*database.GALEAO,"bank","wallet","withdraw")
        await shop.buy_item(601,"quill",2)
        await database.balances(602)
        await database.move(602,2*database.GALEAO,"bank","wallet","withdraw")

    async def test_listing_purchase_transfers_item_and_funds(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO)
        bought=await market.buy_listing(602,listing["id"])
        self.assertEqual(bought["total"],database.GALEAO)
        self.assertEqual((await shop.get_inventory(601))[0][2],1)
        self.assertEqual((await shop.get_inventory(602))[0][2],1)
        self.assertEqual(await database.ledger_integrity(),[])

    async def test_cancel_returns_reserved_item_only_to_owner(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO)
        with self.assertRaises(ValueError):
            await market.cancel_listing(602,listing["id"])
        self.assertEqual(await market.cancel_listing(601,listing["id"]),1)
        self.assertEqual((await shop.get_inventory(601))[0][2],2)

    async def test_listing_all_inventory_and_cancel_restores_it(self):
        await self.seed()
        rows=await shop.get_inventory(601)
        quantity=rows[0][2]
        listing=await market.create_listing(601,"quill",quantity,database.GALEAO)
        self.assertEqual(await shop.get_inventory(601),[])
        await market.cancel_listing(601,listing["id"])
        self.assertEqual((await shop.get_inventory(601))[0][2],quantity)

    async def test_market_tax_is_deducted_from_seller_and_credited_to_treasury(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO)
        await taxes.configure_tax(900,"market",1000)
        before=(await database.balances(601))[1]
        result=await market.buy_listing(602,listing["id"])
        after=(await database.balances(601))[1]
        self.assertEqual(result["total"],database.GALEAO)
        self.assertEqual(result["tax"],database.GALEAO//10)
        self.assertEqual(result["seller_net"],database.GALEAO-result["tax"])
        self.assertEqual(after-before,result["seller_net"])
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
            self.assertEqual((await cur.fetchone())[0],result["tax"])
        self.assertEqual(await database.ledger_integrity(),[])

    async def test_simultaneous_buyers_only_one_can_purchase_listing(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO)
        results=await asyncio.gather(market.buy_listing(602,listing["id"]),market.buy_listing(603,listing["id"]),return_exceptions=True)
        self.assertEqual(sum(isinstance(x,ValueError) for x in results),1)
        self.assertEqual(await database.ledger_integrity(),[])

    async def test_market_purchase_ledger_records_originating_guild(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO)
        await market.buy_listing(602,listing["id"],guild_id=778)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT COUNT(*) FROM ledger_entries WHERE guild_id=778 AND description LIKE '%anúncio%'")
            self.assertEqual((await cur.fetchone())[0],2)
        self.assertEqual(await database.ledger_integrity(),[])


    async def test_replayed_market_listing_and_purchase_are_idempotent(self):
        await self.seed()
        listing=await market.create_listing(601,"quill",1,database.GALEAO,idempotency_key="market:create:1")
        replay_listing=await market.create_listing(601,"quill",1,database.GALEAO,idempotency_key="market:create:1")
        self.assertEqual(listing,replay_listing)
        first=await market.buy_listing(602,listing["id"],idempotency_key="market:buy:1")
        replay=await market.buy_listing(602,listing["id"],idempotency_key="market:buy:1")
        self.assertEqual(first,replay)
        self.assertEqual((await shop.get_inventory(602))[0][2],1)
        self.assertEqual(await database.ledger_integrity(),[])


if __name__=="__main__":unittest.main()
