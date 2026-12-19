import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database
from commands import market


class MarketplaceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "market-test.sqlite3"
        self.old_database_path = database.DB
        self.old_market_path = market.DB
        database.DB = self.db_path
        market.DB = self.db_path
        await database.init_db()
        await market.init_market_db()

    async def asyncTearDown(self):
        database.DB = self.old_database_path
        market.DB = self.old_market_path
        self.temp.cleanup()

    async def test_purchase_moves_money_and_adds_inventory_atomically(self):
        listing_id = await market.create_listing(101, "Mapa encantado", "Edição artesanal", 10 * database.GALEAO)
        seller_before = (await database.balances(101))[0]
        buyer_before = (await database.balances(202))[0]

        seller_id, item_name, price = await market.buy_listing(202, listing_id, "interaction-202")

        self.assertEqual((seller_id, item_name, price), (101, "Mapa encantado", 10 * database.GALEAO))
        self.assertEqual((await database.balances(101))[0], seller_before + price)
        self.assertEqual((await database.balances(202))[0], buyer_before - price)
        self.assertEqual(await market.inventory(202), [("Mapa encantado", 1)])
        with self.assertRaises(ValueError):
            await market.buy_listing(303, listing_id, "interaction-303")

    async def test_seller_cannot_buy_own_listing(self):
        listing_id = await market.create_listing(101, "Pergaminho", "", 2 * database.GALEAO)
        with self.assertRaisesRegex(ValueError, "próprio anúncio"):
            await market.buy_listing(101, listing_id, "self-buy")

    async def test_only_owner_can_cancel_active_listing(self):
        listing_id = await market.create_listing(101, "Poção cenográfica", "", database.GALEAO)
        with self.assertRaises(ValueError):
            await market.cancel_listing(202, listing_id)
        await market.cancel_listing(101, listing_id)
        self.assertEqual(await market.active_listings(), [])

    async def test_insufficient_funds_leave_listing_active(self):
        listing_id = await market.create_listing(101, "Artefato raro", "", 150 * database.GALEAO)
        with self.assertRaisesRegex(ValueError, "insuficiente"):
            await market.buy_listing(202, listing_id, "poor-buyer")
        self.assertEqual(len(await market.active_listings()), 1)
        self.assertEqual(await market.inventory(202), [])


if __name__ == "__main__":
    unittest.main()
