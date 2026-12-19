import tempfile
import unittest
from pathlib import Path

import database
from commands import contracts, governance


class ContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = database.DB
        self.old_contract_db = contracts.DB
        self.old_governance_db = governance.DB
        database.DB = contracts.DB = governance.DB = Path(self.temp.name) / "contracts.sqlite3"
        await database.init_db()
        await governance.init_governance_db()
        await contracts.init_contract_db()

    async def asyncTearDown(self):
        database.DB = self.old_db
        contracts.DB = self.old_contract_db
        governance.DB = self.old_governance_db
        self.temp.cleanup()

    async def test_bilateral_acceptance_and_completion(self):
        contract_id = await contracts.create_contract(
            101, 202, "Fornecimento de livros",
            "A primeira parte entregará os livros descritos e a segunda confirmará o recebimento.", 14,
        )
        with self.assertRaises(ValueError):
            await contracts.decide_contract(303, contract_id, True)
        await contracts.decide_contract(202, contract_id, True)
        self.assertEqual(await contracts.complete_contract(101, contract_id), "active")
        self.assertEqual(await contracts.complete_contract(202, contract_id), "completed")
        rows = await contracts.user_contracts(101)
        self.assertEqual(rows[0][4], "completed")

    async def test_rejection_and_dispute_resolution(self):
        rejected = await contracts.create_contract(
            101, 202, "Acordo comercial",
            "As partes descrevem as obrigações e a entrega de mercadorias em prazo acordado.", 10,
        )
        await contracts.decide_contract(202, rejected, False)
        active = await contracts.create_contract(
            101, 202, "Prestação de serviço",
            "A parte contratada realizará o serviço especificado e apresentará evidência de conclusão.", 20,
        )
        await contracts.decide_contract(202, active, True)
        await contracts.dispute_contract(101, active, "A entrega descrita no acordo não foi comprovada até agora.")
        with self.assertRaises(ValueError):
            await contracts.complete_contract(101, active)
        await contracts.resolve_contract(900, active, "cancelled", "A análise não encontrou evidência suficiente de cumprimento.")
        rows = await contracts.user_contracts(101)
        self.assertEqual(rows[0][4], "cancelled")
        self.assertEqual(rows[1][4], "rejected")


if __name__ == "__main__":
    unittest.main()
