import tempfile
import unittest
from pathlib import Path
import sqlite3
from restore_backup import restore_backup

class RestoreBackupTests(unittest.TestCase):
    def test_restore_validates_and_preserves_previous_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/"backup.sqlite3";target=root/"gringotes.db"
            with sqlite3.connect(source) as db:
                db.execute("CREATE TABLE valueset(value INTEGER)")
                db.execute("INSERT INTO valueset VALUES(42)")
            with sqlite3.connect(target) as db:
                db.execute("CREATE TABLE valueset(value INTEGER)")
                db.execute("INSERT INTO valueset VALUES(7)")
            result=restore_backup(source,target)
            with sqlite3.connect(target) as db:
                self.assertEqual(db.execute("SELECT value FROM valueset").fetchone()[0],42)
            self.assertTrue(Path(result["safety_copy"]).exists())
            with sqlite3.connect(result["safety_copy"]) as db:
                self.assertEqual(db.execute("SELECT value FROM valueset").fetchone()[0],7)
    def test_corrupt_backup_is_rejected_without_touching_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/"bad.sqlite3";target=root/"gringotes.db"
            source.write_bytes(b"not a database")
            with sqlite3.connect(target) as db:db.execute("CREATE TABLE safe(value INTEGER)")
            with self.assertRaises(ValueError):restore_backup(source,target)
            with sqlite3.connect(target) as db:
                self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE name='safe'").fetchone()[0],"safe")
if __name__=="__main__":unittest.main()
