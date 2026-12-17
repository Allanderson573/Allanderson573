import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database


class LegacyCreditSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "legacy-credit.db"
        self.patch = patch.object(database, "DB", self.path)
        self.patch.start()
        await database.init_db()

    async def asyncTearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    async def test_legacy_loan_cannot_issue_unfunded_money(self):
        with self.assertRaisesRegex(ValueError, "desativado por segurança"):
            await database.loan(9001, 1000, 10)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM loans")
            self.assertEqual((await cur.fetchone())[0], 0)
            cur = await db.execute("SELECT COUNT(*) FROM accounts")
            self.assertEqual((await cur.fetchone())[0], 0)
            cur = await db.execute("SELECT COUNT(*) FROM ledger_entries")
            self.assertEqual((await cur.fetchone())[0], 0)

    async def test_legacy_loan_payment_cannot_bypass_contracts(self):
        with self.assertRaisesRegex(ValueError, "desativado por segurança"):
            await database.pay_loan(9001, 1000)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM loans")
            self.assertEqual((await cur.fetchone())[0], 0)
            cur = await db.execute("SELECT COUNT(*) FROM ledger_entries")
            self.assertEqual((await cur.fetchone())[0], 0)


if __name__ == "__main__":
    unittest.main()
