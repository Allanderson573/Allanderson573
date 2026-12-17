import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, properties, insurance

class InsuranceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"insurance.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(properties,"DB",self.path),patch.object(insurance,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db();await properties.init_properties();await insurance.init_insurance()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def setup_policy(self):
        await database.balances(2001)
        await properties.buy_property(2001,"cottage")
        await insurance.configure_insurance(900,500,10000,365)
        policy=await insurance.buy_policy(2001,"cottage")
        return policy
    async def test_policy_premium_and_approved_claim_balance_ledger(self):
        policy=await self.setup_policy()
        self.assertGreater(policy["premium"],0)
        claim=await insurance.file_claim(2001,policy["id"],5*database.GALEAO,"Danos estruturais foram observados após um incidente.")
        async with __import__("aiosqlite").connect(self.path) as db:
            await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(10*database.GALEAO,));await db.commit()
        result=await insurance.decide_claim(claim,900,True,"Documentação conferida e cobertura confirmada.")
        self.assertEqual(result["status"],"approved")
        self.assertEqual((await database.balances(2001))[0],100*database.GALEAO-25*database.GALEAO-policy["premium"]+5*database.GALEAO)
        self.assertEqual(await database.ledger_integrity(),[])
    async def test_claim_requires_policy_ownership_and_coverage(self):
        policy=await self.setup_policy()
        with self.assertRaisesRegex(ValueError,"Apólice não encontrada"):
            await insurance.file_claim(2002,policy["id"],database.GALEAO,"Descrição suficientemente longa do sinistro.")
        with self.assertRaisesRegex(ValueError,"ultrapassa"):
            await insurance.file_claim(2001,policy["id"],policy["coverage"]+1,"Descrição suficientemente longa do sinistro.")
    async def test_claim_rejection_does_not_pay_customer(self):
        policy=await self.setup_policy()
        claim=await insurance.file_claim(2001,policy["id"],database.GALEAO,"Descrição suficientemente longa do sinistro.")
        before=(await database.balances(2001))[0]
        result=await insurance.decide_claim(claim,900,False,"Não há evidências suficientes para cobertura.")
        self.assertEqual(result["status"],"rejected")
        self.assertEqual((await database.balances(2001))[0],before)
    async def test_insurance_defaults_disabled_and_module_guarded(self):
        await database.balances(2003)
        await properties.buy_property(2003,"cottage")
        with self.assertRaisesRegex(ValueError,"não foi configurado"):
            await insurance.buy_policy(2003,"cottage")
        await database.set_module_enabled(900,"insurance",False,"Manutenção")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await insurance.configure_insurance(900,500,10000,365)
    async def test_insurance_configuration_and_claim_decision_require_director(self):
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await insurance.configure_insurance(901,500,10000,365)
        policy=await self.setup_policy()
        claim=await insurance.file_claim(2001,policy["id"],database.GALEAO,"Descrição suficientemente longa do sinistro.")
        with self.assertRaisesRegex(ValueError,"exclusiva"):
            await insurance.decide_claim(claim,901,False,"Tentativa sem autorização da Diretoria.")

if __name__=="__main__":unittest.main()
