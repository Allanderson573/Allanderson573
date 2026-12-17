import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database
import savings
import vaults


class SavingsVaultIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "savings-vaults.db"
        self.patches = [
            patch.object(database, "DB", self.db_path),
            patch.object(savings, "DB", self.db_path),
            patch.object(vaults, "DB", self.db_path),
        ]
        for item in self.patches:
            item.start()
        await database.init_db()
        await database.balances(101)
        await database.balances(202)
        await vaults.init_vaults()

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tempdir.cleanup()

    async def test_savings_deposit_and_withdraw_preserve_total(self):
        await savings.deposit_savings(101, 2_000)
        self.assertEqual(await savings.withdraw_savings(101, 500), 1_500)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT bank FROM accounts WHERE user_id=101"
            )
            bank = (await cur.fetchone())[0]
            cur = await db.execute(
                "SELECT balance FROM savings_accounts WHERE user_id=101"
            )
            saved = (await cur.fetchone())[0]
        self.assertEqual(bank + saved, 100 * database.GALEAO)

    async def test_vault_moves_are_owner_scoped_and_balanced(self):
        vault_id, _ = await vaults.open_vault(101, "Cofre de teste", "standard")
        await vaults.move_to_vault(101, vault_id, 3_000)
        await vaults.withdraw_from_vault(101, vault_id, 1_000)
        with self.assertRaisesRegex(ValueError, "não pertence"):
            await vaults.withdraw_from_vault(202, vault_id, 1)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT balance FROM personal_vaults WHERE id=?",
                (vault_id,),
            )
            self.assertEqual((await cur.fetchone())[0], 2_000)
            cur = await db.execute(
                "SELECT bank FROM accounts WHERE user_id=101"
            )
            self.assertEqual((await cur.fetchone())[0], 100 * database.GALEAO - 2_000)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_savings_and_vault_ledger_keep_originating_guild(self):
        await savings.deposit_savings(101, 500, guild_id=777)
        await savings.withdraw_savings(101, 100, guild_id=777)
        vault_id, _ = await vaults.open_vault(101, "Origem", "standard")
        await vaults.move_to_vault(101, vault_id, 200, guild_id=777)
        await vaults.withdraw_from_vault(101, vault_id, 50, guild_id=777)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT COUNT(*) FROM ledger_entries WHERE guild_id=777 AND description IN "
                "('Depósito na poupança','Resgate da poupança','Depósito no cofre #1','Resgate do cofre #1')"
            )
            self.assertEqual((await cur.fetchone())[0], 8)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_monthly_interest_is_funded_and_idempotent(self):
        await savings.deposit_savings(101, 10_000)
        await savings.deposit_savings(202, 20_000)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE treasury SET balance=5000 WHERE id=1")
            await db.commit()
        first = await savings.accrue_monthly_interest(1000)
        second = await savings.accrue_monthly_interest(1000)
        self.assertEqual(first["status"], "paid")
        self.assertEqual(first["paid"], 3_000)
        self.assertEqual(second["status"], "already_processed")
        self.assertEqual(await database.ledger_integrity(), [])


    async def test_replayed_savings_and_vault_interactions_do_not_repeat_movements(self):
        first = await savings.deposit_savings(101, 600, idempotency_key="savings:deposit:1")
        replay = await savings.deposit_savings(101, 600, idempotency_key="savings:deposit:1")
        self.assertEqual(first, replay)
        vault_id, _ = await vaults.open_vault(101, "Idempotente", "standard")
        await vaults.move_to_vault(101, vault_id, 200, idempotency_key="vault:deposit:1")
        await vaults.move_to_vault(101, vault_id, 200, idempotency_key="vault:deposit:1")
        await vaults.withdraw_from_vault(101, vault_id, 50, idempotency_key="vault:withdraw:1")
        await vaults.withdraw_from_vault(101, vault_id, 50, idempotency_key="vault:withdraw:1")
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT balance FROM savings_accounts WHERE user_id=101")
            self.assertEqual((await cur.fetchone())[0], 600)
            cur = await db.execute("SELECT balance FROM personal_vaults WHERE id=?", (vault_id,))
            self.assertEqual((await cur.fetchone())[0], 150)
        self.assertEqual(await database.ledger_integrity(), [])

    async def test_idempotency_key_reuse_with_different_savings_amount_is_rejected(self):
        await savings.deposit_savings(101, 100, idempotency_key="savings:conflict")
        with self.assertRaises(ValueError):
            await savings.deposit_savings(101, 200, idempotency_key="savings:conflict")


if __name__ == "__main__":
    unittest.main()
