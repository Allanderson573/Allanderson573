import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database
import economy


class EconomyLedgerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "economy.db"
        self.patches = [
            patch.object(database, "DB", self.db_path),
            patch.object(economy, "DB", self.db_path),
        ]
        for item in self.patches:
            item.start()
        await database.init_db()
        await economy.init_economy()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE treasury SET balance=? WHERE id=1", (100 * database.GALEAO,))
            await db.commit()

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

    async def test_daily_reward_is_double_entry(self):
        await economy.daily_reward(301)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description='Recompensa diária' LIMIT 1"
            )
            event_id = (await cur.fetchone())[0]
        await self.assert_event_balanced(event_id)

    async def test_concurrent_daily_claims_pay_only_once(self):
        results = await asyncio.gather(
            economy.daily_reward(303),
            economy.daily_reward(303),
            return_exceptions=True,
        )
        self.assertEqual(sum(isinstance(result, ValueError) for result in results), 1)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM daily_claims WHERE user_id=303")
            self.assertEqual((await cur.fetchone())[0], 1)

    async def test_rewards_and_payroll_record_originating_guild(self):
        await economy.daily_reward(304, guild_id=780)
        await economy.choose_job(305, "auror")
        await economy.work_shift(305, guild_id=780)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM ledger_entries WHERE guild_id=780 AND description IN "
                "('Recompensa diária','Salário: Auror')"
            )
            self.assertEqual((await cur.fetchone())[0], 4)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_salary_is_double_entry(self):
        await economy.choose_job(302, "auror")
        await economy.work_shift(302)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description LIKE 'Salário:%' LIMIT 1"
            )
            event_id = (await cur.fetchone())[0]
        await self.assert_event_balanced(event_id)


if __name__ == "__main__":
    unittest.main()
