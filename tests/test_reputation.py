import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import database, shop, market, reputation, taxes

class ReputationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"reputation.db"
        self.patches=[patch.object(database,"DB",self.path),patch.object(shop,"DB",self.path),patch.object(market,"DB",self.path),patch.object(reputation,"DB",self.path),patch.object(taxes,"DB",self.path)]
        for p in self.patches:p.start()
        self.env_patch = patch.dict("os.environ", {"DIRECTOR_USER_ID": "900"})
        self.env_patch.start()
        await database.init_db();await shop.init_shop();await market.init_market();await reputation.init_reputation()
    async def asyncTearDown(self):
        for p in reversed(self.patches):p.stop()
        self.env_patch.stop()
        self.tmp.cleanup()
    async def seed_sold_listing(self):
        await database.balances(1801);await database.balances(1802)
        await database.move(1801,2*database.GALEAO,"bank","wallet","withdraw")
        await database.move(1802,2*database.GALEAO,"bank","wallet","withdraw")
        await shop.buy_item(1801,"quill",1)
        listing=await market.create_listing(1801,"quill",1,database.GALEAO)
        await market.buy_listing(1802,listing["id"])
        return listing["id"]
    async def test_only_counterparties_can_review_completed_trade(self):
        listing=await self.seed_sold_listing()
        target=await reputation.review_trade(1802,listing,5,"Entrega correta e negociação tranquila.")
        self.assertEqual(target,1801)
        result=await reputation.get_reputation(1801)
        self.assertEqual(result["count"],1);self.assertEqual(result["average"],5.0)
        with self.assertRaisesRegex(ValueError,"já avaliou"):
            await reputation.review_trade(1802,listing,4,"Outra avaliação do mesmo negócio.")
        with self.assertRaisesRegex(ValueError,"comprador e vendedor"):
            await reputation.review_trade(1803,listing,5,"Não participei desta negociação.")
    async def test_review_rejected_for_uncompleted_trade(self):
        await database.balances(1801)
        await database.move(1801,database.GALEAO,"bank","wallet","withdraw")
        await shop.buy_item(1801,"quill",1)
        listing=await market.create_listing(1801,"quill",1,database.GALEAO)
        with self.assertRaisesRegex(ValueError,"concluídos"):
            await reputation.review_trade(1801,listing["id"],5,"Avaliação prematura do anúncio.")
    async def test_reputation_module_can_be_paused(self):
        listing=await self.seed_sold_listing()
        await database.set_module_enabled(900,"reputation",False,"Revisão")
        with self.assertRaisesRegex(ValueError,"manutenção"):
            await reputation.review_trade(1802,listing,5,"Transação concluída e satisfatória.")
if __name__=="__main__":unittest.main()
