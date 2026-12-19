import tempfile
import unittest
from pathlib import Path

import database
from commands import admin, catalog, contracts, estate, governance, insurance, market, support


class AdministrationDashboardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_paths = (database.DB, admin.DB, catalog.DB, contracts.DB, estate.DB, governance.DB, insurance.DB, market.DB, support.DB)
        path = Path(self.temp.name) / "admin-test.sqlite3"
        database.DB = admin.DB = catalog.DB = contracts.DB = estate.DB = governance.DB = insurance.DB = market.DB = support.DB = path
        await database.init_db()
        await market.init_market_db()
        await catalog.init_catalog_db()
        await support.init_support_db()
        await governance.init_governance_db()
        await estate.init_estate_db()
        await contracts.init_contract_db()
        await insurance.init_insurance_db()

    async def asyncTearDown(self):
        database.DB, admin.DB, catalog.DB, contracts.DB, estate.DB, governance.DB, insurance.DB, market.DB, support.DB = self.old_paths
        self.temp.cleanup()

    async def test_dashboard_summarizes_global_systems(self):
        await database.balances(101)
        await database.balances(202)
        await market.create_listing(101, "Mapa antigo", "Mapa de colecionador", 2 * database.GALEAO)
        await catalog.add_catalog_item(999, "Livro bancário", "Livro oficial de registros", 5, 7)
        await insurance.create_plan(900, "Plano teste", "Plano administrativo para validar o painel da seguradora.", 5 * database.GALEAO, 20 * database.GALEAO, 30)
        await contracts.create_contract(101, 202, "Acordo de teste", "As partes registram obrigações de entrega e confirmação em prazo definido.", 10)
        await estate.add_property(900, "Residência de teste", "Uma residência mágica usada no teste administrativo.", 20 * database.GALEAO)
        await governance.create_case(101, 202, 'Pagamento contestado', 'O pagamento foi registrado, mas o produto não foi entregue ao comprador.')
        await governance.get_reputation(101)
        await support.open_request(
            101, "Dúvida sobre transferência",
            "Preciso confirmar uma movimentação que aparece no meu extrato.",
        )
        async with database.aiosqlite.connect(database.DB) as db:
            await db.execute(
                "INSERT INTO loans(user_id,principal,due,status) VALUES(?,?,?,'pending')",
                (202, 10 * database.GALEAO, 11 * database.GALEAO),
            )
            await db.commit()

        snapshot = await admin.admin_snapshot()
        self.assertEqual(snapshot["accounts"], 2)
        self.assertEqual(snapshot["bank_total"], 200 * database.GALEAO)
        self.assertEqual(snapshot["active_listings"], 1)
        self.assertEqual(snapshot["active_products"], 4)  # three seeded products plus the test fixture
        self.assertEqual(snapshot["official_stock"], 307)  # 3 seeded products at 100 each plus 7 test units
        self.assertEqual(snapshot["open_requests"], 1)
        self.assertEqual(snapshot["pending_loans"], 1)
        self.assertEqual(snapshot["open_cases"], 1)
        self.assertEqual(snapshot["rated_users"], 1)
        self.assertEqual(snapshot["active_seasons"], 0)
        self.assertEqual(snapshot["available_properties"], 1)
        self.assertEqual(snapshot["owned_properties"], 0)
        self.assertEqual(snapshot["pending_contracts"], 1)
        self.assertEqual(snapshot["active_contracts"], 0)
        self.assertEqual(snapshot["disputed_contracts"], 0)
        self.assertEqual(snapshot["insurance_plans"], 1)
        self.assertEqual(snapshot["pending_claims"], 0)
        self.assertEqual(snapshot["insurance_reserve"], 0)
        self.assertEqual(snapshot["transaction_count"], 2)


if __name__ == "__main__":
    unittest.main()
