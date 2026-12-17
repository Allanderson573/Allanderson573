import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, taxes

class MagicalTaxTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"taxes.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(taxes,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db();await taxes.init_taxes()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def test_tax_rates_start_at_zero_and_are_audited(self):
        rows=await taxes.tax_status()
        self.assertTrue(all(row[1]==0 for row in rows))
        old,new=await taxes.configure_tax(900,"market",250)
        self.assertEqual((old,new),(0,250))
        async with __import__("aiosqlite").connect(self.path) as db:
            cur=await db.execute("SELECT old_rate_bps,new_rate_bps FROM magical_tax_audit")
            self.assertEqual(await cur.fetchone(),(0,250))
    async def test_invalid_tax_rate_is_rejected(self):
        with self.assertRaises(ValueError):await taxes.configure_tax(900,"market",10001)
        with self.assertRaises(ValueError):await taxes.configure_tax(900,"unknown",100)
    async def test_tax_configuration_respects_department_maintenance(self):
        await database.set_module_enabled(900,"taxes",False,"Revisão fiscal")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await taxes.configure_tax(900,"auction",500)
    async def test_tax_configuration_is_restricted_to_configured_director(self):
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await taxes.configure_tax(901,"market",100)

if __name__=="__main__":unittest.main()
