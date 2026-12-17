import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database


class DatabaseMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_legacy_loan_table_receives_new_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            database.DB = Path(directory) / "legacy.db"
            async with aiosqlite.connect(database.DB) as db:
                await db.execute(
                    "CREATE TABLE loans(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,"
                    "principal INTEGER NOT NULL,due INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'active')"
                )
                await db.commit()
            await database.init_db()
            async with aiosqlite.connect(database.DB) as db:
                columns = {row[1] for row in await (await db.execute("PRAGMA table_info(loans)")).fetchall()}
            self.assertIn("approved_by", columns)
            self.assertIn("due_at", columns)


if __name__ == "__main__":
    unittest.main()
