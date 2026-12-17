import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import aiosqlite

import backup
import database


class BackupTests(unittest.IsolatedAsyncioTestCase):
    async def test_backup_is_created_and_passes_integrity_check(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database.DB = root / "source.db"
            backup.DB = database.DB
            backup.BACKUP_DIR = root / "backups"
            await database.init_db()
            await database.balances(1234)

            path = await backup.create_backup()
            self.assertTrue(path.exists())
            async with aiosqlite.connect(path) as db:
                result = await (await db.execute("PRAGMA integrity_check")).fetchone()
                account = await (await db.execute(
                    "SELECT bank FROM accounts WHERE user_id=1234"
                )).fetchone()
            self.assertEqual(result[0], "ok")
            self.assertEqual(account[0], 100 * database.GALEAO)

    async def test_backup_retention_removes_expired_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database.DB = root / "source.db"
            backup.DB = database.DB
            backup.BACKUP_DIR = root / "backups"
            await database.init_db()
            backup.BACKUP_DIR.mkdir()
            expired = backup.BACKUP_DIR / "gringotes-expired.sqlite3"
            expired.write_bytes(b"old")
            old_time = (datetime.now(timezone.utc) - timedelta(days=30)).timestamp()
            os.utime(expired, (old_time, old_time))

            await backup.create_backup()
            self.assertFalse(expired.exists())


if __name__ == "__main__":
    unittest.main()
