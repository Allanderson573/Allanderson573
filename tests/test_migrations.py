import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database


class DatabaseMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_database_initialization_creates_configured_parent_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            database.DB = Path(directory) / "isolated" / "staging.sqlite3"
            await database.init_db()
            self.assertTrue(database.DB.exists())

    async def test_database_file_permissions_are_private_on_posix(self):
        import os
        if os.name != "posix":
            self.skipTest("Permissões POSIX não se aplicam neste sistema.")
        with tempfile.TemporaryDirectory() as directory:
            database.DB = Path(directory) / "private.db"
            await database.init_db()
            self.assertEqual(database.DB.stat().st_mode & 0o777, 0o600)

    async def test_legacy_tables_receive_additive_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            database.DB = Path(directory) / "legacy.db"
            async with aiosqlite.connect(database.DB) as db:
                await db.execute(
                    "CREATE TABLE loans(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,"
                    "principal INTEGER NOT NULL,due INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'active')"
                )
                await db.execute(
                    "CREATE TABLE transactions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,"
                    "kind TEXT NOT NULL,amount INTEGER NOT NULL,fee INTEGER NOT NULL DEFAULT 0,"
                    "note TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
                )
                await db.execute(
                    "INSERT INTO loans(user_id,principal,due,status) VALUES(77,100,110,'pending')"
                )
                await db.commit()
            await database.init_db()
            async with aiosqlite.connect(database.DB) as db:
                loan_columns = {
                    row[1] for row in await (await db.execute("PRAGMA table_info(loans)")).fetchall()
                }
                transaction_columns = {
                    row[1] for row in await (await db.execute("PRAGMA table_info(transactions)")).fetchall()
                }
            self.assertIn("approved_by", loan_columns)
            self.assertIn("due_at", loan_columns)
            self.assertIn("requested_at", loan_columns)
            self.assertIn("operation_key", transaction_columns)
            pending = await database.pending_loans()
            self.assertEqual(len(pending), 1)
            self.assertIsNotNone(pending[0][4])


if __name__ == "__main__":
    unittest.main()
