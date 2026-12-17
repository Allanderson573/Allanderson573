import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, shop, cards

class VirtualCardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"cards.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(shop,"DB",self.path),patch.object(cards,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db();await shop.init_shop();await cards.init_cards()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def test_card_purchase_debits_bank_and_adds_inventory(self):
        await database.balances(1901)
        await cards.issue_card(1901)
        result=await cards.pay_with_card(1901,"quill",1)
        self.assertEqual(result["total"],database.GALEAO)
        self.assertEqual((await database.balances(1901))[0],99*database.GALEAO)
        self.assertEqual((await cards.card_details(1901))["spent_today"],database.GALEAO)
        self.assertEqual(await database.ledger_integrity(),[])
    async def test_card_lock_and_daily_limit_are_enforced(self):
        await database.balances(1902);await cards.issue_card(1902)
        await cards.set_card_limit(1902,database.GALEAO//2)
        with self.assertRaisesRegex(ValueError,"limite diário"):
            await cards.pay_with_card(1902,"quill",1)
        await cards.set_card_locked(1902,True)
        with self.assertRaisesRegex(ValueError,"bloqueado"):
            await cards.pay_with_card(1902,"owlpost",1)
        await cards.set_card_locked(1902,False)
        await cards.set_card_limit(1902,database.GALEAO)
        await cards.pay_with_card(1902,"owlpost",1)
    async def test_card_issuance_is_unique_and_module_can_be_paused(self):
        await database.balances(1903);await cards.issue_card(1903)
        with self.assertRaisesRegex(ValueError,"já possui"):
            await cards.issue_card(1903)
        await database.set_module_enabled(900,"cards",False,"Manutenção")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await cards.pay_with_card(1903,"owlpost",1)
    async def test_replayed_card_purchase_does_not_charge_twice(self):
        await database.balances(2004)
        await cards.issue_card(2004)
        first=await cards.pay_with_card(2004,"quill",1,guild_id=782,idempotency_key="card:purchase:1")
        replay=await cards.pay_with_card(2004,"quill",1,guild_id=782,idempotency_key="card:purchase:1")
        self.assertEqual(first,replay)
        inventory=await shop.get_inventory(2004)
        self.assertEqual(inventory[0][2],1)
        self.assertEqual(await database.ledger_integrity(),[])


if __name__=="__main__":unittest.main()
