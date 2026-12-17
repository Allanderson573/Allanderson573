import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database
import credit


class CreditFineIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "credit.db"
        self.patches = [
            patch.object(database, "DB", self.db_path),
            patch.object(credit, "DB", self.db_path),
        ]
        for item in self.patches:
            item.start()
        await database.init_db()
        await credit.init_credit_schema()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tempdir.cleanup()

    async def test_credit_disbursement_and_repayment_record_originating_guild(self):
        await database.balances(402)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE treasury SET balance=? WHERE id=1", (100 * database.GALEAO,))
            await db.commit()
        contract = await credit.request_credit(402, database.GALEAO, 1, guild_id=781)
        self.assertEqual(contract["status"], "active")
        await credit.pay_credit(402, 100, guild_id=781)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM ledger_entries WHERE guild_id=781"
            )
            self.assertEqual((await cur.fetchone())[0], 4)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_replayed_credit_payment_is_not_charged_twice(self):
        await database.balances(403)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE treasury SET balance=? WHERE id=1", (100 * database.GALEAO,))
            await db.commit()
        contract = await credit.request_credit(403, database.GALEAO, 1)
        first = await credit.pay_credit(403, 100, idempotency_key="credit:payment:1")
        replay = await credit.pay_credit(403, 100, idempotency_key="credit:payment:1")
        self.assertEqual(first, replay)
        rows = await credit.credit_statement(403)
        self.assertEqual(rows[0][3], contract["total"] - 100)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_overdue_fine_is_recorded_once_and_balanced(self):
        due = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO credit_contracts
                (request_id,user_id,principal,total_due,remaining,installment_count,status,requested_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                ("test-request", 401, 1000, 1100, 1100, 1, "active", due),
            )
            cur = await db.execute("SELECT id FROM credit_contracts WHERE request_id='test-request'")
            contract_id = (await cur.fetchone())[0]
            await db.execute(
                """INSERT INTO credit_installments
                (contract_id,installment_no,amount,due_at) VALUES(?,?,?,?)""",
                (contract_id, 1, 500, due),
            )
            await db.commit()

        self.assertEqual(await credit.apply_overdue_fines(), 1)
        self.assertEqual(await credit.apply_overdue_fines(), 0)

        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT remaining,status FROM credit_contracts WHERE id=?",
                (contract_id,),
            )
            self.assertEqual(await cur.fetchone(), (1125, "overdue"))
            cur = await db.execute(
                "SELECT late_fee,penalty_applied FROM credit_installments WHERE contract_id=?",
                (contract_id,),
            )
            self.assertEqual(await cur.fetchone(), (25, 1))
            cur = await db.execute(
                "SELECT amount FROM transactions WHERE user_id=? AND kind='multa_credito'",
                (401,),
            )
            self.assertEqual(await cur.fetchall(), [(25,)])
            cur = await db.execute(
                "SELECT direction,SUM(amount) FROM ledger_entries WHERE event_id='credit-fine:1' GROUP BY direction"
            )
            self.assertEqual(dict(await cur.fetchall()), {"credit": 25, "debit": 25})


if __name__ == "__main__":
    unittest.main()
