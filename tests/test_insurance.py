import tempfile
import unittest
from pathlib import Path

import database
from commands import governance, insurance


class InsuranceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = database.DB
        self.old_insurance_db = insurance.DB
        self.old_governance_db = governance.DB
        database.DB = insurance.DB = governance.DB = Path(self.temp.name) / "insurance.sqlite3"
        await database.init_db()
        await governance.init_governance_db()
        await insurance.init_insurance_db()

    async def asyncTearDown(self):
        database.DB = self.old_db
        insurance.DB = self.old_insurance_db
        governance.DB = self.old_governance_db
        self.temp.cleanup()

    async def test_policy_purchase_and_claim_payout_are_atomic(self):
        plan_id = await insurance.create_plan(
            900, "Proteção de artefatos", "Proteção de bens mágicos com análise documental de sinistros.",
            10 * database.GALEAO, 50 * database.GALEAO, 30,
        )
        await database.balances(101)
        policy_id = await insurance.buy_policy(101, plan_id, "policy-purchase-1")
        bank, _ = await database.balances(101)
        self.assertEqual(bank, 90 * database.GALEAO)
        claim_id = await insurance.open_claim(
            101, policy_id, 5 * database.GALEAO,
            "O artefato segurado foi danificado durante o transporte e precisa de avaliação.",
        )
        await insurance.decide_claim(900, claim_id, True, "A documentação foi analisada e a cobertura foi confirmada.")
        bank, _ = await database.balances(101)
        self.assertEqual(bank, 95 * database.GALEAO)
        with self.assertRaises(ValueError):
            await insurance.decide_claim(900, claim_id, True, "Tentativa de aprovar novamente o mesmo sinistro.")

    async def test_claim_waits_when_reserve_is_insufficient(self):
        plan_id = await insurance.create_plan(
            900, "Cobertura ampliada", "Plano com cobertura alta e reserva financiada pelos prêmios.",
            1 * database.GALEAO, 50 * database.GALEAO, 30,
        )
        await database.balances(101)
        policy_id = await insurance.buy_policy(101, plan_id, "policy-purchase-2")
        claim_id = await insurance.open_claim(
            101, policy_id, 10 * database.GALEAO,
            "O bem protegido sofreu dano documentado e solicita indenização dentro da cobertura.",
        )
        with self.assertRaises(ValueError):
            await insurance.decide_claim(900, claim_id, True, "A análise foi concluída e o pedido está coberto.")
        await database.balances(900)
        await insurance.fund_insurance(900, 9 * database.GALEAO, "reserve-topup-1")
        await insurance.decide_claim(900, claim_id, True, "A reserva foi recomposta e a cobertura foi validada.")
        self.assertEqual((await database.balances(101))[0], 109 * database.GALEAO)

    async def test_policy_coverage_and_duplicate_active_policy_are_enforced(self):
        plan_id = await insurance.create_plan(
            900, "Cobertura básica", "Proteção básica com limite de indenização claramente definido.",
            2 * database.GALEAO, 5 * database.GALEAO, 30,
        )
        await database.balances(101)
        policy_id = await insurance.buy_policy(101, plan_id, "policy-purchase-3")
        with self.assertRaises(ValueError):
            await insurance.buy_policy(101, plan_id, "policy-purchase-4")
        with self.assertRaises(ValueError):
            await insurance.open_claim(
                101, policy_id, 6 * database.GALEAO,
                "O valor solicitado ultrapassa a cobertura máxima contratada para o bem protegido.",
            )


if __name__ == "__main__":
    unittest.main()
