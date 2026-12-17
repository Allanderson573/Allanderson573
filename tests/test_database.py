import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database


class DatabaseLedgerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "test.db"
        self.db_patch = patch.object(database, "DB", self.db_path)
        self.db_patch.start()
        await database.init_db()

    async def asyncTearDown(self):
        self.db_patch.stop()
        self.tempdir.cleanup()

    async def ledger_totals(self, event_id):
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT direction,COALESCE(SUM(amount),0) FROM ledger_entries "
                "WHERE event_id=? GROUP BY direction",
                (event_id,),
            )
            return dict(await cur.fetchall())

    async def test_initial_balance_is_recorded_as_issuance(self):
        bank, wallet = await database.balances(101)
        self.assertEqual(bank, 100 * database.GALEAO)
        self.assertEqual(wallet, 0)
        totals = await self.ledger_totals("initial:101")
        self.assertEqual(totals, {"credit": 100 * database.GALEAO, "debit": 100 * database.GALEAO})
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT account_code FROM ledger_entries WHERE event_id='initial:101' AND direction='credit'")
            self.assertEqual((await cur.fetchone())[0], "customer.bank.101")

    async def test_concurrent_account_opening_issues_initial_balance_once(self):
        results = await asyncio.gather(*(database.balances(120) for _ in range(12)))
        self.assertTrue(all(result == (100 * database.GALEAO, 0) for result in results))
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM ledger_entries WHERE event_id='initial:120'"
            )
            self.assertEqual((await cur.fetchone())[0], 2)
            cur = await db.execute(
                "SELECT COUNT(*) FROM transactions WHERE user_id=120 AND kind='bonus_inicial'"
            )
            self.assertEqual((await cur.fetchone())[0], 1)

    async def test_ledger_entries_are_immutable(self):
        await database.balances(121)
        async with aiosqlite.connect(self.db_path) as db:
            with self.assertRaises(aiosqlite.DatabaseError):
                await db.execute("UPDATE ledger_entries SET description='alterado' WHERE event_id='initial:121'")
            with self.assertRaises(aiosqlite.DatabaseError):
                await db.execute("DELETE FROM ledger_entries WHERE event_id='initial:121'")
            with self.assertRaises(aiosqlite.DatabaseError):
                await db.execute(
                    "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
                    ("invalid", "test.account", 0, "debit", "valor inválido"),
                )

    async def test_internal_move_has_balanced_ledger(self):
        await database.balances(102)
        await database.move(102, 500, "bank", "wallet", "withdraw")
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description='Movimentação: withdraw' LIMIT 1"
            )
            event_id = (await cur.fetchone())[0]
        self.assertEqual(await self.ledger_totals(event_id), {"credit": 500, "debit": 500})

    async def test_transfer_fee_is_fully_accounted(self):
        await database.balances(103)
        await database.balances(104)
        fee = await database.transfer(103, 104, 1000, 5)
        self.assertEqual(fee, 50)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description='Transferência enviada' LIMIT 1"
            )
            event_id = (await cur.fetchone())[0]
        self.assertEqual(await self.ledger_totals(event_id), {"credit": 1050, "debit": 1050})

    async def test_concurrent_transfers_cannot_overdraw_sender(self):
        await database.balances(109)
        await database.balances(110)
        await database.balances(111)
        results = await asyncio.gather(
            database.transfer(109, 110, 30000, 5),
            database.transfer(109, 111, 30000, 5),
            return_exceptions=True,
        )
        self.assertEqual(sum(isinstance(result, ValueError) for result in results), 1)
        bank, wallet = await database.balances(109)
        self.assertGreaterEqual(bank, 0)
        self.assertEqual(bank, 100 * database.GALEAO - 31500)

    async def test_ledger_integrity_detects_unbalanced_events(self):
        await database.balances(108)
        self.assertEqual(await database.ledger_integrity(), [])
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
                ("broken-event", "test.account", 10, "debit", "Lançamento de teste"),
            )
            await db.commit()
        issues = await database.ledger_integrity()
        self.assertEqual(issues, [("broken-event", 10, 0)])

    async def test_concurrent_duplicate_transfers_apply_once(self):
        await database.balances(137)
        await database.balances(138)
        results = await asyncio.gather(
            database.transfer(137, 138, 200, 5, idempotency_key="discord:interaction:race"),
            database.transfer(137, 138, 200, 5, idempotency_key="discord:interaction:race"),
        )
        self.assertEqual(results, [10, 10])
        sender, _ = await database.balances(137)
        self.assertEqual(sender, 100 * database.GALEAO - 210)

    async def test_existing_ledger_schema_is_migrated_with_guild_id(self):
        legacy_path = Path(self.tempdir.name) / "legacy.db"
        async with aiosqlite.connect(legacy_path) as db:
            await db.execute("""
                CREATE TABLE ledger_entries(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    account_code TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    direction TEXT NOT NULL,
                    description TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.commit()
        with patch.object(database, "DB", legacy_path):
            await database.init_db()
        async with aiosqlite.connect(legacy_path) as db:
            columns = {row[1] for row in await (await db.execute("PRAGMA table_info(ledger_entries)")).fetchall()}
        self.assertIn("guild_id", columns)

    async def test_transfer_is_idempotent_for_same_interaction(self):
        await database.balances(130)
        await database.balances(131)
        first = await database.transfer(130, 131, 1000, 5, idempotency_key="discord:interaction:1", guild_id=555)
        repeated = await database.transfer(130, 131, 1000, 5, idempotency_key="discord:interaction:1", guild_id=555)
        self.assertEqual(first, repeated)
        sender, _ = await database.balances(130)
        recipient, _ = await database.balances(131)
        self.assertEqual(sender, 100 * database.GALEAO - 1050)
        self.assertEqual(recipient, 100 * database.GALEAO + 1000)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM transactions WHERE user_id=130 AND kind='transferencia_enviada'")
            self.assertEqual((await cur.fetchone())[0], 1)
            cur = await db.execute("SELECT DISTINCT guild_id FROM ledger_entries WHERE description='Transferência enviada'")
            self.assertEqual((await cur.fetchone())[0], 555)

    async def test_zero_fee_transfer_keeps_ledger_valid(self):
        await database.balances(135)
        await database.balances(136)
        self.assertEqual(await database.transfer(135, 136, 100, 0), 0)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_idempotency_key_cannot_be_reused_for_different_transfer(self):
        await database.balances(132)
        await database.balances(133)
        await database.balances(134)
        await database.transfer(132, 133, 100, 5, idempotency_key="discord:interaction:2")
        with self.assertRaises(ValueError):
            await database.transfer(132, 134, 100, 5, idempotency_key="discord:interaction:2")

    async def test_transfer_rejects_invalid_fee_rate(self):
        await database.balances(106)
        await database.balances(107)
        for rate in (-1, 101):
            with self.assertRaises(ValueError):
                await database.transfer(106, 107, 100, rate)

    async def test_admin_adjustment_has_balanced_ledger(self):
        await database.balances(105)
        with patch.dict("os.environ", {"DIRECTOR_USER_ID": "999"}):
            await database.adjust(999, 105, "wallet", 250, "Correção autorizada")
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event_id FROM ledger_entries WHERE description='Correção autorizada' LIMIT 1"
            )
            event_id = (await cur.fetchone())[0]
        self.assertEqual(await self.ledger_totals(event_id), {"credit": 250, "debit": 250})


    async def test_replayed_bank_deposit_or_withdrawal_is_not_repeated(self):
        await database.balances(139)
        await database.move(139, 1000, "bank", "wallet", "withdraw", idempotency_key="move:withdraw:1", guild_id=555)
        await database.move(139, 1000, "bank", "wallet", "withdraw", idempotency_key="move:withdraw:1", guild_id=555)
        bank, wallet = await database.balances(139)
        self.assertEqual(bank, 100 * database.GALEAO - 1000)
        self.assertEqual(wallet, 1000)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM transactions WHERE user_id=139 AND kind='withdraw'")
            self.assertEqual((await cur.fetchone())[0], 1)
        self.assertEqual(await database.ledger_integrity(), [])


if __name__ == "__main__":
    unittest.main()
