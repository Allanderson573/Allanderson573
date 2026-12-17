import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database


class BankControlTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "controls.db"
        self.patch = patch.object(database, "DB", self.db_path)
        self.patch.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db()

    async def asyncTearDown(self):
        self.env_patch.stop()
        self.patch.stop()
        self.tempdir.cleanup()

    async def test_module_maintenance_blocks_operations_until_reenabled(self):
        await database.balances(501)
        await database.set_module_enabled(900, "banking", False, "Manutenção programada")
        with self.assertRaisesRegex(ValueError, "manutenção"):
            await database.move(501, 100, "bank", "wallet", "withdraw")
        await database.set_module_enabled(900, "banking", True, "Manutenção concluída")
        await database.move(501, 100, "bank", "wallet", "withdraw")
        bank, wallet = await database.balances(501)
        self.assertEqual((bank, wallet), (100 * database.GALEAO - 100, 100))

    async def test_control_panel_lists_every_department_with_safe_defaults(self):
        emergency, modules = await database.get_bank_controls()
        self.assertEqual(emergency[0], 0)
        self.assertEqual({row[0] for row in modules}, database.MODULES)
        self.assertTrue(all(row[1] == 1 for row in modules))

    async def test_emergency_stop_blocks_financial_operations_and_is_audited(self):
        await database.balances(502)
        await database.balances(503)
        await database.set_emergency_stop(900, True, "Suspeita de atividade irregular")
        with self.assertRaisesRegex(ValueError, "pausa de emergência"):
            await database.transfer(502, 503, 100, 5)
        await database.set_emergency_stop(900, False, "Incidente resolvido")
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute("SELECT COUNT(*) FROM control_audit")
            self.assertEqual((await cur.fetchone())[0], 2)
            cur = await db.execute("SELECT emergency_stop FROM bank_control_state WHERE id=1")
            self.assertEqual((await cur.fetchone())[0], 0)


if __name__ == "__main__":
    unittest.main()
