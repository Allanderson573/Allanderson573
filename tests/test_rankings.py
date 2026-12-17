import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import aiosqlite
import database, vaults, properties, rankings

class RankingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"rank.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(vaults,"DB",self.path),patch.object(properties,"DB",self.path),patch.object(rankings,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db();await vaults.init_vaults();await properties.init_properties()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_net_worth_includes_bank_wallet_savings_vault_and_property(self):
        await database.balances(801)
        async with aiosqlite.connect(self.path) as db:
            await db.execute("INSERT INTO savings_accounts(user_id,balance) VALUES(?,?)",(801,500))
            await db.execute("INSERT INTO personal_vaults(user_id,name,vault_type,balance) VALUES(?,?,?,?)",(801,"Reserva","standard",700))
            await db.execute("INSERT INTO owned_properties(user_id,property_code,purchase_price) VALUES(?,?,?)",(801,"cottage",1000))
            await db.commit()
        expected=100*database.GALEAO+500+700+1000
        self.assertEqual(await rankings.get_net_worth(801),expected)
        self.assertEqual((await rankings.get_richest())[0][1],expected)
if __name__=="__main__":unittest.main()
