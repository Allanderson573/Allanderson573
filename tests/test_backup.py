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

    async def test_restore_replaces_database_only_after_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database.DB = root / "live.db"
            backup.DB = database.DB
            backup.BACKUP_DIR = root / "backups"
            await database.init_db()
            await database.balances(777)
            saved = await backup.create_backup()
            await database.adjust(999, 777, "bank", 25 * database.GALEAO, "Teste")
            before_restore, _ = await database.balances(777)
            self.assertEqual(before_restore, 125 * database.GALEAO)

            await backup.restore_backup(saved, database.DB)
            restored, _ = await database.balances(777)
            self.assertEqual(restored, 100 * database.GALEAO)

    async def test_restore_rejects_corrupt_backup_without_changing_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "live.db"
            database.DB = target
            backup.DB = target
            await database.init_db()
            await database.balances(778)
            corrupt = root / "corrupt.sqlite3"
            corrupt.write_bytes(b"not a sqlite database")
            with self.assertRaises(Exception):
                await backup.restore_backup(corrupt, target)
            bank, _ = await database.balances(778)
            self.assertEqual(bank, 100 * database.GALEAO)

    async def test_restore_rejects_valid_sqlite_file_with_wrong_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "live.db"
            database.DB = target
            backup.DB = target
            await database.init_db()
            await database.balances(779)
            invalid = root / "not_gringotes.sqlite3"
            async with aiosqlite.connect(invalid) as db:
                await db.execute("CREATE TABLE unrelated(id INTEGER PRIMARY KEY)")
                await db.commit()
            with self.assertRaisesRegex(Exception, "esquema mínimo"):
                await backup.restore_backup(invalid, target)
            bank, _ = await database.balances(779)
            self.assertEqual(bank, 100 * database.GALEAO)

    async def test_restore_rejects_database_with_invalid_financial_balances(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "live.db"
            database.DB = target
            backup.DB = target
            await database.init_db()
            await database.balances(780)
            invalid = root / "invalid-balance.sqlite3"
            async with aiosqlite.connect(invalid) as db:
                await db.executescript("""
                    CREATE TABLE accounts(user_id INTEGER PRIMARY KEY, bank INTEGER, wallet INTEGER);
                    CREATE TABLE transactions(user_id INTEGER, kind TEXT, amount INTEGER);
                    CREATE TABLE loans(user_id INTEGER, principal INTEGER, due INTEGER, status TEXT);
                    CREATE TABLE audit(admin_id INTEGER, target_id INTEGER, account TEXT, delta INTEGER, reason TEXT);
                    INSERT INTO accounts(user_id,bank,wallet) VALUES(1,-1,0);
                """)
                await db.commit()
            with self.assertRaisesRegex(Exception, "saldo negativo"):
                await backup.restore_backup(invalid, target)
            bank, _ = await database.balances(780)
            self.assertEqual(bank, 100 * database.GALEAO)

    async def test_backup_file_permissions_are_private_on_posix(self):
        if os.name != "posix":
            self.skipTest("Permissões POSIX não se aplicam neste sistema.")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database.DB = root / "source.db"
            backup.DB = database.DB
            backup.BACKUP_DIR = root / "backups"
            await database.init_db()
            path = await backup.create_backup()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(backup.BACKUP_DIR.stat().st_mode & 0o777, 0o700)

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
