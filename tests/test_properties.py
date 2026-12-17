import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, properties

class PropertyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"property.db"
        self.patch=patch.object(database,"DB",self.path);self.patch.start()
        self.ppatch=patch.object(properties,"DB",self.path);self.ppatch.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "999"})
        self.env_patch.start()
        await database.init_db();await properties.init_properties()
    async def asyncTearDown(self):
        self.env_patch.stop()
        self.ppatch.stop();self.patch.stop();self.tmp.cleanup()
    async def test_property_purchase_is_accounted(self):
        await database.balances(701)
        result=await properties.buy_property(701,"cottage")
        self.assertEqual(result["price"],25*database.GALEAO)
        self.assertEqual(len(await properties.my_properties(701)),1)
        self.assertEqual(await database.ledger_integrity(),[])
    async def test_duplicate_purchase_is_rejected_without_second_charge(self):
        await database.balances(702)
        await properties.buy_property(702,"cottage")
        before=(await database.balances(702))[0]
        with self.assertRaises(ValueError):await properties.buy_property(702,"cottage")
        self.assertEqual((await database.balances(702))[0],before)
    async def test_property_department_can_be_paused(self):
        await database.balances(703)
        await database.set_module_enabled(999,"properties",False,"Auditoria imobiliária")
        with self.assertRaises(ValueError):await properties.buy_property(703,"cottage")
if __name__=="__main__":unittest.main()
