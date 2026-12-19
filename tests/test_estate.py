import tempfile
import unittest
from pathlib import Path

import database
from commands import estate, governance


class EstateTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = database.DB
        self.old_estate_db = estate.DB
        self.old_governance_db = governance.DB
        database.DB = estate.DB = governance.DB = Path(self.temp.name) / "estate.sqlite3"
        await database.init_db()
        await governance.init_governance_db()
        await estate.init_estate_db()

    async def asyncTearDown(self):
        database.DB = self.old_db
        estate.DB = self.old_estate_db
        governance.DB = self.old_governance_db
        self.temp.cleanup()

    async def test_purchase_is_atomic_and_single_owner(self):
        property_id = await estate.add_property(900, "Casa da Travessa", "Uma residência mágica próxima ao centro comercial.", 50 * database.GALEAO)
        await database.balances(101)
        price = await estate.buy_property(101, property_id, "interaction-1")
        self.assertEqual(price, 50 * database.GALEAO)
        bank, wallet = await database.balances(101)
        self.assertEqual(bank, 50 * database.GALEAO)
        self.assertEqual(wallet, 0)
        self.assertEqual(len(await estate.owned_properties(101)), 1)
        with self.assertRaises(ValueError):
            await estate.buy_property(202, property_id, "interaction-2")
        with self.assertRaises(ValueError):
            await estate.buy_property(101, property_id, "interaction-1")

    async def test_insufficient_balance_does_not_create_ownership(self):
        property_id = await estate.add_property(900, "Torre Prateada", "Uma torre reservada para colecionadores experientes.", 500 * database.GALEAO)
        await database.balances(101)
        with self.assertRaises(ValueError):
            await estate.buy_property(101, property_id, "interaction-3")
        self.assertEqual(await estate.owned_properties(101), [])

    async def test_deactivation_preserves_existing_deed(self):
        property_id = await estate.add_property(900, "Solar Antigo", "Uma propriedade histórica de arquitetura encantada.", 10 * database.GALEAO)
        await database.balances(101)
        await estate.buy_property(101, property_id, "interaction-4")
        await estate.deactivate_property(900, property_id)
        self.assertEqual(len(await estate.owned_properties(101)), 1)
        self.assertEqual(await estate.list_properties(), [])


if __name__ == "__main__":
    unittest.main()
