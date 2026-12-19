import tempfile
import unittest
from pathlib import Path

import database
from commands import governance


class GovernanceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = governance.DB
        self.old_database_db = database.DB
        database.DB = Path(self.temp.name) / "governance.sqlite3"
        governance.DB = database.DB
        await database.init_db()
        await governance.init_governance_db()

    async def asyncTearDown(self):
        governance.DB = self.old_db
        database.DB = self.old_database_db
        self.temp.cleanup()

    async def test_reputation_defaults_and_audited_bounded_adjustment(self):
        self.assertEqual(await governance.get_reputation(101), 50)
        score = await governance.adjust_reputation(900, 101, -8, "Decisão fundamentada após revisão.")
        self.assertEqual(score, 42)
        score = await governance.adjust_reputation(900, 101, -10, "Nova revisão documentada.")
        self.assertEqual(score, 32)
        with self.assertRaises(ValueError):
            await governance.adjust_reputation(900, 101, -11, "Fora do limite permitido.")

    async def test_case_is_private_by_owner_id_and_terminal_cases_cannot_reopen(self):
        case_id = await governance.create_case(
            101, 202, "Compra contestada",
            "O pagamento foi realizado, mas o item não apareceu no inventário do comprador.",
        )
        case = await governance.case_detail(case_id)
        self.assertEqual(case[1], 101)
        self.assertEqual(case[2], 202)
        await governance.update_case(900, case_id, "investigating", "Conferir o lançamento e o registro do inventário.")
        await governance.update_case(900, case_id, "resolved", "A entrega foi confirmada pelo registro de estoque.")
        with self.assertRaises(ValueError):
            await governance.update_case(900, case_id, "investigating", "Tentativa de reabrir caso encerrado.")

    async def test_appeal_can_reopen_a_closed_case_once(self):
        case_id = await governance.create_case(
            101, 202, "Compra contestada",
            "O pagamento foi registrado, mas o produto não foi entregue ao comprador.",
        )
        await governance.update_case(900, case_id, "resolved", "O primeiro exame considerou a entrega confirmada.")
        appeal_id = await governance.create_appeal(
            101, case_id, "Apresento novo comprovante de pagamento e solicito revisão da decisão anterior.",
        )
        self.assertGreater(appeal_id, 0)
        with self.assertRaises(ValueError):
            await governance.create_appeal(
                101, case_id, "Tento apresentar um segundo recurso para o mesmo protocolo encerrado.",
            )
        await governance.decide_appeal(900, case_id, True, "O novo documento justifica reabrir a análise do protocolo.")
        case = await governance.case_detail(case_id)
        self.assertEqual(case[5], "investigating")
        self.assertIn("Reaberto após recurso", case[6])

    async def test_case_submission_limit_is_enforced(self):
        for index in range(5):
            await governance.create_case(
                101, None, f"Relato {index}",
                "Há uma divergência documentada em uma operação comercial registrada.",
            )
        with self.assertRaises(ValueError):
            await governance.create_case(
                101, None, "Sexto relato",
                "Há outra divergência documentada em uma operação comercial registrada.",
            )

    async def test_news_publication_persists_and_returns_latest(self):
        article_id = await governance.publish_article(
            900, "Comunicado da Câmara", "A Câmara informa que os indicadores econômicos foram atualizados.",
        )
        articles = await governance.latest_articles()
        self.assertEqual(articles[0][0], article_id)
        self.assertEqual(articles[0][1], "Comunicado da Câmara")

    async def test_tournament_points_are_audited_and_ranked(self):
        season_id = await governance.create_season(
            900, "Copa de Gringotes", "Competição de teste com pontuação registrada pela administração.", 20,
        )
        await governance.join_season(101)
        await governance.join_season(202)
        self.assertEqual(await governance.award_season_points(900, season_id, 101, 20, "Vitória na etapa classificatória."), 20)
        self.assertEqual(await governance.award_season_points(900, season_id, 202, 35, "Resultado da prova final."), 35)
        rows = await governance.season_leaderboard(season_id)
        self.assertEqual(rows[0][0], 202)
        self.assertEqual(rows[0][1], 35)
        with self.assertRaises(ValueError):
            await governance.award_season_points(900, season_id, 303, 10, "Participante não inscrito no torneio.")

    async def test_expired_season_closes_and_new_season_can_start(self):
        season_id = await governance.create_season(
            900, "Temporada encerrada", "Temporada de teste para verificar encerramento automático.", 30,
        )
        async with database.aiosqlite.connect(database.DB) as db:
            await db.execute(
                "UPDATE seasons SET ends_at='2000-01-01T00:00:00+00:00' WHERE id=?",
                (season_id,),
            )
            await db.commit()
        self.assertIsNone(await governance.active_season())
        next_id = await governance.create_season(
            900, "Nova temporada", "Uma nova temporada após o encerramento da anterior.", 10,
        )
        self.assertGreater(next_id, season_id)

    async def test_only_one_active_season_and_duplicate_join_is_safe(self):
        season_id = await governance.create_season(
            900, "Temporada inaugural", "Uma temporada de participação e desafios comunitários.", 30,
        )
        with self.assertRaises(ValueError):
            await governance.create_season(
                900, "Temporada paralela", "Esta temporada não deve substituir a temporada ativa.", 7,
            )
        self.assertEqual(await governance.join_season(101), season_id)
        self.assertEqual(await governance.join_season(101), season_id)
        season = await governance.active_season()
        self.assertEqual(season[0], season_id)
        self.assertEqual(season[5], 1)


if __name__ == "__main__":
    unittest.main()
