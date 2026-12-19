import tempfile
import unittest

import aiosqlite
from pathlib import Path

import database
from commands import market, catalog, careers


class OfficialCatalogTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_database_path = database.DB
        self.old_market_path = market.DB
        self.old_catalog_path = catalog.DB
        self.old_careers_path = careers.DB
        path = Path(self.temp.name) / "catalog-test.sqlite3"
        database.DB = path
        market.DB = path
        catalog.DB = path
        careers.DB = path
        await database.init_db()
        await market.init_market_db()
        await careers.init_career_db()
        await catalog.init_catalog_db()
        # Keep ordinary unit tests isolated from the production starter catalog.
        async with aiosqlite.connect(path) as db:
            await db.execute("DELETE FROM shop_catalog")
            await db.commit()

    async def asyncTearDown(self):
        database.DB = self.old_database_path
        market.DB = self.old_market_path
        catalog.DB = self.old_catalog_path
        careers.DB = self.old_careers_path
        self.temp.cleanup()


    async def test_seed_products_are_created_once_with_working_effects(self):
        await catalog.init_catalog_db()
        first = await catalog.catalog_items()
        await catalog.init_catalog_db()
        second = await catalog.catalog_items()
        self.assertEqual(len(first), 3)
        self.assertEqual(len(second), 3)
        by_name = {row[1]: row[0] for row in second}
        async with aiosqlite.connect(database.DB) as db:
            await db.execute("INSERT INTO careers(user_id,department) VALUES(?,?)", (101, "banking"))
            await db.execute(
                "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,?)",
                (101, "Elixir de Aprendizagem", 1),
            )
            await db.commit()
        name, details, remaining = await catalog.use_catalog_item(
            101, by_name["Elixir de Aprendizagem"], "banking", "use-xp-1"
        )
        self.assertEqual(name, "Elixir de Aprendizagem")
        self.assertIn("+100 XP", details)
        self.assertEqual(remaining, 0)
        async with aiosqlite.connect(database.DB) as db:
            xp = (await (await db.execute("SELECT xp FROM careers WHERE user_id=? AND department=?", (101, "banking"))).fetchone())[0]
        self.assertEqual(xp, 100)


    async def test_performance_and_cooldown_items_apply_only_when_useful(self):
        from datetime import datetime, timezone

        await catalog.init_catalog_db()
        products = {row[1]: row[0] for row in await catalog.catalog_items()}
        async with aiosqlite.connect(database.DB) as db:
            await db.execute(
                "INSERT INTO careers(user_id,department,performance,last_work_at) VALUES(?,?,?,?)",
                (202, "maintenance", 75, datetime.now(timezone.utc).isoformat()),
            )
            await db.execute(
                "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,?)",
                (202, "Poção de Recuperação", 1),
            )
            await db.execute(
                "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,?)",
                (202, "Ampulheta de Turno", 1),
            )
            await db.commit()
        _, details, remaining = await catalog.use_catalog_item(
            202, products["Poção de Recuperação"], "maintenance", "use-performance-1"
        )
        self.assertIn("10 pontos", details)
        self.assertEqual(remaining, 0)
        _, details, remaining = await catalog.use_catalog_item(
            202, products["Ampulheta de Turno"], "maintenance", "use-cooldown-1"
        )
        self.assertIn("Tempo de espera removido", details)
        self.assertEqual(remaining, 0)
        async with aiosqlite.connect(database.DB) as db:
            row = await (await db.execute(
                "SELECT performance,last_work_at FROM careers WHERE user_id=? AND department=?",
                (202, "maintenance"),
            )).fetchone()
        self.assertEqual(row[0], 85)
        self.assertIsNone(row[1])

    async def test_item_is_not_consumed_when_effect_would_do_nothing(self):
        await catalog.init_catalog_db()
        products = {row[1]: row[0] for row in await catalog.catalog_items()}
        async with aiosqlite.connect(database.DB) as db:
            await db.execute("INSERT INTO careers(user_id,department,performance) VALUES(?,?,100)", (303, "services"))
            await db.execute(
                "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,?)",
                (303, "Poção de Recuperação", 1),
            )
            await db.commit()
        with self.assertRaisesRegex(ValueError, "já está em 100%"):
            await catalog.use_catalog_item(303, products["Poção de Recuperação"], "services", "no-effect-1")
        self.assertEqual(await market.inventory(303), [("Poção de Recuperação", 1)])

    async def test_purchase_debits_balance_updates_stock_inventory_and_ledger(self):
        item_id = await catalog.add_catalog_item(999, "Varinha de treino", "Modelo seguro para estudantes.", 12, 5)
        before = (await database.balances(101))[0]
        result = await catalog.buy_catalog_item(101, item_id, 2, "catalog-purchase-1")
        self.assertEqual(result, ("Varinha de treino", 2, 24 * database.GALEAO, 3))
        self.assertEqual((await database.balances(101))[0], before - 24 * database.GALEAO)
        self.assertEqual(await market.inventory(101), [("Varinha de treino", 2)])
        self.assertEqual((await catalog.catalog_items())[0][4], 3)

    async def test_duplicate_operation_is_rejected_without_second_debit(self):
        item_id = await catalog.add_catalog_item(999, "Pergaminho oficial", "Pergaminho de arquivo bancário.", 2, 10)
        await catalog.buy_catalog_item(101, item_id, 1, "same-operation")
        after_first = (await database.balances(101))[0]
        with self.assertRaisesRegex(ValueError, "já foi processada"):
            await catalog.buy_catalog_item(101, item_id, 1, "same-operation")
        self.assertEqual((await database.balances(101))[0], after_first)
        self.assertEqual((await catalog.catalog_items())[0][4], 9)

    async def test_insufficient_stock_and_funds_do_not_mutate_catalog(self):
        item_id = await catalog.add_catalog_item(999, "Kit de escrita", "Conjunto de escrita oficial.", 1000, 1)
        with self.assertRaisesRegex(ValueError, "Estoque insuficiente"):
            await catalog.buy_catalog_item(101, item_id, 2, "stock-short")
        with self.assertRaisesRegex(ValueError, "Saldo bancário insuficiente"):
            await catalog.buy_catalog_item(101, item_id, 1, "funds-short")
        self.assertEqual((await catalog.catalog_items())[0][4], 1)

    async def test_restock_and_deactivation_are_audited_and_enforced(self):
        item_id = await catalog.add_catalog_item(999, "Selo mágico", "Selo oficial de correspondência.", 3, 0)
        self.assertEqual(await catalog.restock_catalog_item(999, item_id, 4), 4)
        self.assertEqual(len(await catalog.catalog_items()), 1)
        await catalog.deactivate_catalog_item(999, item_id)
        self.assertEqual(await catalog.catalog_items(), [])
        with self.assertRaisesRegex(ValueError, "desativado"):
            await catalog.restock_catalog_item(999, item_id, 2)

    async def test_duplicate_names_and_invalid_values_are_rejected(self):
        await catalog.add_catalog_item(999, "Livro de registros", "Livro oficial do banco.", 8, 2)
        with self.assertRaisesRegex(ValueError, "Já existe"):
            await catalog.add_catalog_item(999, "livro DE REGISTROS", "Outro texto de descrição.", 9, 2)
        with self.assertRaises(ValueError):
            await catalog.add_catalog_item(999, "x", "Descrição válida para teste.", 8, 2)


if __name__ == "__main__":
    unittest.main()
