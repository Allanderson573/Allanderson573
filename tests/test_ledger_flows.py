import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database
import savings
import vaults


class LedgerFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "flows.db"
        self.patches = [
            patch.object(database, "DB", self.db_path),
            patch.object(savings, "DB", self.db_path),
            patch.object(vaults, "DB", self.db_path),
        ]
        for item in self.patches:
            item.start()
        await database.init_db()
        await vaults.init_vaults()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tempdir.cleanup()

    async def assert_event_balanced(self, event_id):
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT direction,SUM(amount) FROM ledger_entries WHERE event_id=? GROUP BY direction",
                (event_id,),
            )
            totals = dict(await cur.fetchall())
        self.assertEqual(totals.get("debit", 0), totals.get("credit", 0))

    async def event_for_description(self, description):
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description=? LIMIT 1",
                (description,),
            )
            return (await cur.fetchone())[0]

    async def test_savings_deposit_and_withdraw_have_balanced_entries(self):
        await database.balances(201)
        await savings.deposit_savings(201, 1000)
        event = await self.event_for_description("Depósito na poupança")
        await self.assert_event_balanced(event)
        await savings.withdraw_savings(201, 500)
        event = await self.event_for_description("Resgate da poupança")
        await self.assert_event_balanced(event)

    async def test_vault_deposit_and_withdraw_have_balanced_entries(self):
        await database.balances(202)
        vault_id, _ = await vaults.open_vault(202, "Cofre de teste", "standard")
        await vaults.move_to_vault(202, vault_id, 1000)
        event = await self.event_for_description(f"Depósito no cofre #{vault_id}")
        await self.assert_event_balanced(event)
        await vaults.withdraw_from_vault(202, vault_id, 400)
        event = await self.event_for_description(f"Resgate do cofre #{vault_id}")
        await self.assert_event_balanced(event)


if __name__ == "__main__":
    unittest.main()
