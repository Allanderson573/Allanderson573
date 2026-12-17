import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, monitoring

class MonitoringTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"monitor.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(monitoring,"DB",self.path)]
        for p in self.patches:p.start()
        await database.init_db()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.tmp.cleanup()
    async def test_database_health_checks_sqlite_and_ledger(self):
        await database.balances(1601)
        result=await monitoring.database_health()
        self.assertTrue(result["healthy"])
        self.assertEqual(result["sqlite_check"],"ok")
        self.assertEqual(result["accounts"],1)
        self.assertEqual(result["ledger_issues"],0)
if __name__=="__main__":unittest.main()
