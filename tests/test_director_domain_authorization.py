import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database


class DirectorDomainAuthorizationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "director.db"
        self.db_patch = patch.object(database, "DB", self.path)
        self.db_patch.start()
        await database.init_db()

    async def asyncTearDown(self):
        self.db_patch.stop()
        self.tmp.cleanup()

    async def test_missing_director_configuration_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "não configurado"):
                await database.set_emergency_stop(100, True, "Teste")
            with self.assertRaisesRegex(ValueError, "não configurado"):
                await database.set_module_enabled(100, "banking", False, "Teste")

    async def test_non_director_cannot_change_global_controls(self):
        with patch.dict(os.environ, {"DIRECTOR_USER_ID": "200"}):
            with self.assertRaisesRegex(ValueError, "exclusiva"):
                await database.set_emergency_stop(100, True, "Teste")
            with self.assertRaisesRegex(ValueError, "exclusiva"):
                await database.set_module_enabled(100, "banking", False, "Teste")
            with self.assertRaisesRegex(ValueError, "exclusiva"):
                await database.adjust(100, 300, "bank", 1, "Teste")

    async def test_configured_director_can_change_global_controls(self):
        with patch.dict(os.environ, {"DIRECTOR_USER_ID": "200"}):
            await database.set_emergency_stop(200, True, "Teste autorizado")
            emergency, _ = await database.get_bank_controls()
            self.assertEqual(emergency[0], 1)


if __name__ == "__main__":
    unittest.main()
