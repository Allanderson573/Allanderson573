import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, credit, adminpanel, monitoring

class AdminPanelTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/"admin.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(credit,"DB",self.path),patch.object(adminpanel,"DB",self.path),patch.object(monitoring,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_overview_returns_private_aggregate_metrics(self):
        await database.balances(1301); await database.balances(1302)
        result=await adminpanel.admin_overview()
        self.assertEqual(result["customers"],2)
        self.assertEqual(result["ledger_issues"],0)
        self.assertFalse(result["emergency"])
        self.assertIn("modules",result)
if __name__=="__main__":unittest.main()
