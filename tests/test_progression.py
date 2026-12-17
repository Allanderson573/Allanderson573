import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, economy, shop, vaults, properties, progression, quests

class ProgressionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"progress.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(economy,"DB",self.path),patch.object(shop,"DB",self.path),patch.object(vaults,"DB",self.path),patch.object(properties,"DB",self.path),patch.object(progression,"DB",self.path),patch.object(quests,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db();await economy.init_economy();await shop.init_shop();await vaults.init_vaults();await properties.init_properties()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_xp_and_level_derive_from_transactions(self):
        await database.balances(901)
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.executemany("INSERT INTO transactions(user_id,kind,amount) VALUES(?,?,?)",[(901,"daily_reward",1),(901,"job_salary",1),(901,"compra_loja",1)])
            await db.commit()
        result=await progression.get_progress(901)
        self.assertEqual(result["xp"],60)
        self.assertEqual(result["level"],1)
        self.assertEqual(result["next_level_xp"],40)
        self.assertIn("firststeps",[x[0] for x in result["achievements"]])
    async def test_achievement_unlocks_from_real_property_record(self):
        await database.balances(902)
        await properties.buy_property(902,"cottage")
        result=await progression.get_progress(902)
        self.assertIn("landowner",[x[0] for x in result["achievements"]])
if __name__=="__main__":unittest.main()
