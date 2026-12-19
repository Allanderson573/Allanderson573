import asyncio
import tempfile
import unittest
from pathlib import Path

from commands import support


class SupportRequestTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_db = support.DB
        support.DB = Path(self.temp.name) / "support.sqlite3"
        await support.init_support_db()

    async def asyncTearDown(self):
        support.DB = self.old_db
        self.temp.cleanup()

    async def test_request_can_be_answered_and_closed_by_owner(self):
        request_id = await support.open_request(101, "Problema no cofre", "Preciso de ajuda para entender uma movimentação registrada.")
        await support.answer_request(999, request_id, "A movimentação foi localizada e está em análise.")
        rows = await support.user_requests(101)
        self.assertEqual(rows[0][2], "answered")
        self.assertIn("movimentação", rows[0][3])
        await support.close_request(999, request_id, True)
        self.assertEqual((await support.user_requests(101))[0][2], "closed")

    async def test_requester_can_close_own_request_but_not_another_users(self):
        request_id = await support.open_request(101, "Dúvida bancária", "Gostaria de confirmar uma informação do meu extrato.")
        with self.assertRaises(ValueError):
            await support.close_request(202, request_id, False)
        await support.close_request(101, request_id, False)
        self.assertEqual((await support.user_requests(101))[0][2], "closed")

    async def test_active_request_limit_is_enforced(self):
        for index in range(5):
            await support.open_request(101, f"Pedido de suporte {index}", "Preciso de orientação sobre uma operação bancária.")
        with self.assertRaisesRegex(ValueError, "cinco solicitações"):
            await support.open_request(101, "Sexto pedido", "Preciso de mais uma orientação sobre minha conta.")

    async def test_concurrent_requests_cannot_exceed_active_limit(self):
        async def submit(index):
            return await support.open_request(
                303,
                f"Solicitação simultânea {index}",
                "Preciso de orientação sobre uma operação registrada na minha conta.",
            )

        results = await asyncio.gather(*(submit(index) for index in range(8)), return_exceptions=True)
        created = [value for value in results if isinstance(value, int)]
        rejected = [value for value in results if isinstance(value, ValueError)]
        self.assertEqual(len(created), 5)
        self.assertEqual(len(rejected), 3)
        self.assertEqual(len(await support.user_requests(303)), 5)

    async def test_answer_requires_open_request(self):
        request_id = await support.open_request(101, "Consulta de protocolo", "Preciso consultar o andamento de uma solicitação.")
        await support.close_request(101, request_id, False)
        with self.assertRaises(ValueError):
            await support.answer_request(999, request_id, "Este pedido já foi encerrado.")


if __name__ == "__main__":
    unittest.main()
