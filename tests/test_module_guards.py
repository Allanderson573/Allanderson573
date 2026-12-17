import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import savings
import credit
import economy
import vaults


class ProtectedModuleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tempdir.name) / "modules.db"
        self.patches = [
            patch.object(database, "DB", self.db_path),
            patch.object(savings, "DB", self.db_path),
            patch.object(credit, "DB", self.db_path),
            patch.object(economy, "DB", self.db_path),
            patch.object(vaults, "DB", self.db_path),
        ]
        for item in self.patches:
            item.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db()
        await database.balances(701)

    async def asyncTearDown(self):
        self.env_patch.stop()
        for item in reversed(self.patches):
            item.stop()
        self.tempdir.cleanup()

    async def test_module_switches_guard_money_and_service_operations(self):
        cases = [
            ("savings", lambda: savings.deposit_savings(701, 100)),
            ("credit", lambda: credit.request_credit(701, 100, 1)),
            ("rewards", lambda: economy.daily_reward(701)),
            ("jobs", lambda: economy.choose_job(701, "auror")),
            ("vaults", lambda: vaults.open_vault(701, "Cofre pausado", "standard")),
            ("treasury", lambda: credit.fund_treasury(701, 100)),
            ("administration", lambda: database.adjust(900, 701, "wallet", 10, "Teste")),
        ]
        for module, operation in cases:
            await database.set_module_enabled(900, module, False, "Teste de manutenção")
            with self.subTest(module=module):
                with self.assertRaisesRegex(ValueError, "manutenção"):
                    await operation()
            await database.set_module_enabled(900, module, True, "Teste concluído")


if __name__ == "__main__":
    unittest.main()
