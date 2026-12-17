import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database
import shop

class ShopTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.path = Path(self.tempdir.name) / "shop.db"
        self.db_patch = patch.object(database, "DB", self.path)
        self.db_patch.start()
        self.shop_patch = patch.object(shop, "DB", self.path)
        self.shop_patch.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "999"})
        self.env_patch.start()
        await database.init_db()
        await shop.init_shop()

    async def asyncTearDown(self):
        self.shop_patch.stop()
        self.env_patch.stop()
        self.db_patch.stop()
        self.tempdir.cleanup()

    async def test_purchase_debits_wallet_and_adds_inventory_once(self):
        await database.balances(501)
        await database.move(501, 3 * database.GALEAO, "bank", "wallet", "withdraw")
        result = await shop.buy_item(501, "quill", 2)
        self.assertEqual(result["total"], 2 * database.GALEAO)
        inventory = await shop.get_inventory(501)
        self.assertEqual(inventory[0][2], 2)
        _, wallet = await database.balances(501)
        self.assertEqual(wallet, database.GALEAO)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_concurrent_purchases_cannot_overdraw_wallet(self):
        await database.balances(502)
        await database.move(502, database.GALEAO, "bank", "wallet", "withdraw")
        results = await asyncio.gather(
            shop.buy_item(502, "quill", 1),
            shop.buy_item(502, "quill", 1),
            return_exceptions=True,
        )
        self.assertEqual(sum(isinstance(x, ValueError) for x in results), 1)
        inventory = await shop.get_inventory(502)
        self.assertEqual(sum(row[2] for row in inventory), 1)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_shop_maintenance_blocks_purchase(self):
        await database.balances(503)
        await database.move(503, database.GALEAO, "bank", "wallet", "withdraw")
        await database.set_module_enabled(999, "shop", False, "Revisão do estoque")
        with self.assertRaises(ValueError):
            await shop.buy_item(503, "quill", 1)
        self.assertEqual(await shop.get_inventory(503), [])

    async def test_purchase_ledger_records_originating_guild(self):
        await database.balances(504)
        await database.move(504, 2 * database.GALEAO, "bank", "wallet", "withdraw")
        await shop.buy_item(504, "quill", 1, guild_id=777)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM ledger_entries WHERE guild_id=777 AND description LIKE 'Compra:%'")
            self.assertEqual((await cur.fetchone())[0], 1)
        self.assertEqual(await database.ledger_integrity(), [])


    async def test_replayed_shop_interaction_does_not_buy_twice(self):
        await database.balances(505)
        await database.move(505, 3 * database.GALEAO, "bank", "wallet", "withdraw")
        first = await shop.buy_item(505, "quill", 1, idempotency_key="shop:interaction:1")
        replay = await shop.buy_item(505, "quill", 1, idempotency_key="shop:interaction:1")
        self.assertEqual(first, replay)
        inventory = await shop.get_inventory(505)
        self.assertEqual(inventory[0][2], 1)
        self.assertEqual(await database.ledger_integrity(), [])


if __name__ == "__main__":
    unittest.main()
