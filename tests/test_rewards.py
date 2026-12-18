import asyncio
import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database
import commands.rewards as rewards


class RewardSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_gringotes.db"
        database.DB = self.db_path
        rewards.DB = self.db_path
        await database.init_db()
        await rewards.init_rewards_db()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    async def test_daily_reward_cannot_be_claimed_twice_concurrently(self):
        user_id = 123456789

        results = await asyncio.gather(
            rewards.claim_reward(user_id, "daily"),
            rewards.claim_reward(user_id, "daily"),
            return_exceptions=True,
        )

        successes = [item for item in results if isinstance(item, dict)]
        failures = [item for item in results if isinstance(item, ValueError)]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(failures), 1)

        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM reward_claims WHERE user_id=? AND reward_type='daily'",
                (user_id,),
            )
            self.assertEqual((await cur.fetchone())[0], 1)

            cur = await db.execute(
                "SELECT bank FROM accounts WHERE user_id=?",
                (user_id,),
            )
            bank = (await cur.fetchone())[0]
            self.assertEqual(bank, 100 * database.GALEAO + rewards.DAILY_REWARD * database.GALEAO)

    async def test_reward_credit_respects_account_balance_cap_and_rolls_back_claim(self):
        user_id = 444
        await database.balances(user_id)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE accounts SET bank=? WHERE user_id=?",
                (database.MAX_MONEY, user_id),
            )
            await db.commit()
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await rewards.claim_reward(user_id, "daily")
        async with aiosqlite.connect(self.db_path) as db:
            claims = await (await db.execute(
                "SELECT COUNT(*) FROM reward_claims WHERE user_id=?", (user_id,)
            )).fetchone()
            streak = await (await db.execute(
                "SELECT current_streak FROM reward_streaks WHERE user_id=?", (user_id,)
            )).fetchone()
        self.assertEqual(claims[0], 0)
        self.assertIsNone(streak)

    async def test_weekly_reward_requires_daily_participation(self):
        with self.assertRaisesRegex(ValueError, "resgates diários"):
            await rewards.claim_reward(222, "weekly")

    async def test_monthly_reward_requires_daily_participation(self):
        with self.assertRaisesRegex(ValueError, "resgates diários"):
            await rewards.claim_reward(333, "monthly")


if __name__ == "__main__":
    unittest.main()
