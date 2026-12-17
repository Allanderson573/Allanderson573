import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import aiosqlite
import database, backup

class BackupTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.db=self.root/"source.db"
        self.patches=[patch.object(database,"DB",self.db),patch.object(backup,"DB",self.db)]
        for p in self.patches:p.start()
        await database.init_db()
        await database.balances(1501)
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_backup_is_readable_and_contains_consistent_database(self):
        target=self.root/"backups"
        result=await backup.create_backup(target)
        self.assertTrue(Path(result["path"]).exists())
        async with aiosqlite.connect(result["path"]) as db:
            cur=await db.execute("PRAGMA integrity_check")
            self.assertEqual((await cur.fetchone())[0],"ok")
            cur=await db.execute("SELECT COUNT(*) FROM accounts")
            self.assertEqual((await cur.fetchone())[0],1)
        self.assertEqual(result["removed"],0)
    async def test_retention_removes_only_old_gringotts_backups(self):
        target=self.root/"backups";target.mkdir()
        old=target/"gringotes-20000101T000000Z.sqlite3";old.write_bytes(b"old")
        import os
        os.utime(old,(1,1))
        keep=target/"manual-copy.sqlite3";keep.write_bytes(b"keep")
        result=await backup.create_backup(target,retention_days=14)
        self.assertFalse(old.exists());self.assertTrue(keep.exists())
        self.assertEqual(result["removed"],1)
    async def test_invalid_retention_is_rejected(self):
        with self.assertRaises(ValueError):await backup.create_backup(self.root/"backups",0)
if __name__=="__main__":unittest.main()
