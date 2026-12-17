import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, quests

class QuestTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"quests.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(quests,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db();await quests.init_quests()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_quest_requires_real_activity_and_claims_once(self):
        await database.balances(1101)
        with self.assertRaises(ValueError):await quests.claim_quest(1101,"dailyreward")
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("INSERT INTO transactions(user_id,kind,amount) VALUES(?,?,?)",(1101,"daily_reward",1));await db.commit()
        xp=await quests.claim_quest(1101,"dailyreward")
        self.assertEqual(xp,25)
        with self.assertRaises(ValueError):await quests.claim_quest(1101,"dailyreward")
    async def test_daily_quest_status_reflects_activity_and_claim(self):
        await database.balances(1102)
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("INSERT INTO transactions(user_id,kind,amount) VALUES(?,?,?)",(1102,"job_salary",1));await db.commit()
        rows=await quests.daily_quests(1102)
        item=next(x for x in rows if x["code"]=="workshift")
        self.assertTrue(item["completed"]);self.assertFalse(item["claimed"])
if __name__=="__main__":unittest.main()
