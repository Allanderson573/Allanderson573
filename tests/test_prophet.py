import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, prophet

class ProphetTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"prophet.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(prophet,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_bulletin_contains_only_aggregated_public_activity(self):
        await database.balances(1401)
        await database.balances(1402)
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT COUNT(*) FROM transactions")
            baseline=(await cur.fetchone())[0]
            await db.executemany("INSERT INTO transactions(user_id,kind,amount) VALUES(?,?,?)",[(1401,"transferencia_enviada",100),(1402,"daily_reward",20)])
            await db.commit()
        report=await prophet.daily_bulletin()
        self.assertEqual(report["transactions"],baseline+2)
        self.assertEqual(report["active_customers"],2)
        self.assertEqual(report["transfers"],1)
        self.assertNotIn("user_ids",report)
if __name__=="__main__":unittest.main()
