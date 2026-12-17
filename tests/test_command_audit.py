import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiosqlite
import database


class CommandAuditTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "audit.db"
        self.patch = patch.object(database, "DB", self.path)
        self.patch.start()
        await database.init_db()

    async def asyncTearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    async def test_records_global_command_origin_and_outcome(self):
        await database.record_command_audit(12345, 67890, "transfer", "success")
        await database.record_command_audit(12345, None, "balance", "error", "ValueError")
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "SELECT user_id,guild_id,command_name,outcome,error_type "
                "FROM command_audit ORDER BY id"
            )
            rows = await cur.fetchall()
        self.assertEqual(rows, [
            (12345, 67890, "transfer", "success", None),
            (12345, None, "balance", "error", "ValueError"),
        ])

    async def test_rejects_invalid_audit_metadata(self):
        with self.assertRaises(ValueError):
            await database.record_command_audit(0, None, "balance", "success")
        with self.assertRaises(ValueError):
            await database.record_command_audit(123, None, "", "success")
        with self.assertRaises(ValueError):
            await database.record_command_audit(123, None, "balance", "pending")


if __name__ == "__main__":
    unittest.main()
