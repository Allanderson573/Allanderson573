import asyncio
import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database


class FinanceSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "finance.db"
        database.DB = self.db_path
        await database.init_db()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    async def test_amount_parser_rejects_ambiguous_and_oversized_values(self):
        self.assertEqual(database.parse_amount("2g 3s 4n"), 2 * 493 + 3 * 29 + 4)
        for raw in ("", "1g 2g", "-1g", "1.5g", "1x", "999999999999999999999g"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                database.parse_amount(raw)

    async def test_transfer_is_atomic_under_concurrent_requests(self):
        sender, recipient = 1001, 1002
        await database.balances(sender)
        results = await asyncio.gather(
            database.transfer(sender, recipient, 60 * database.GALEAO, 5),
            database.transfer(sender, recipient, 60 * database.GALEAO, 5),
            return_exceptions=True,
        )
        self.assertEqual(sum(not isinstance(item, Exception) for item in results), 1)
        self.assertEqual(sum(isinstance(item, ValueError) for item in results), 1)
        bank, _ = await database.balances(sender)
        self.assertEqual(bank, 37 * database.GALEAO)
        recipient_bank, _ = await database.balances(recipient)
        self.assertEqual(recipient_bank, 160 * database.GALEAO)

    async def test_same_interaction_key_cannot_repeat_transfer(self):
        sender, recipient = 1011, 1012
        await database.balances(sender)
        await database.transfer(sender, recipient, 10 * database.GALEAO, 5, "discord:interaction:abc")
        with self.assertRaisesRegex(ValueError, "já foi processada"):
            await database.transfer(sender, recipient, 10 * database.GALEAO, 5, "discord:interaction:abc")
        bank, _ = await database.balances(sender)
        self.assertEqual(bank, 100 * database.GALEAO - 10 * database.GALEAO - 247)

    async def test_same_interaction_key_cannot_repeat_wallet_move(self):
        user = 1013
        await database.balances(user)
        await database.move(user, 10 * database.GALEAO, "bank", "wallet", "withdraw", "discord:interaction:def")
        with self.assertRaisesRegex(ValueError, "já foi processada"):
            await database.move(user, 10 * database.GALEAO, "bank", "wallet", "withdraw", "discord:interaction:def")
        bank, wallet = await database.balances(user)
        self.assertEqual(bank, 90 * database.GALEAO)
        self.assertEqual(wallet, 10 * database.GALEAO)

    async def test_same_interaction_key_cannot_repeat_loan_request(self):
        user = 1014
        result = await database.loan(
            user, 20 * database.GALEAO, 10, 500 * database.GALEAO, "discord:loan:once"
        )
        self.assertEqual(result["status"], "active")
        with self.assertRaisesRegex(ValueError, "já foi processada"):
            await database.loan(
                user, 20 * database.GALEAO, 10, 500 * database.GALEAO, "discord:loan:once"
            )
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, 20 * database.GALEAO)

    async def test_transfer_cannot_overflow_recipient_and_rolls_back_sender(self):
        sender, recipient = 2020, 2021
        await database.balances(sender)
        await database.balances(recipient)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE accounts SET bank=? WHERE user_id=?", (database.MAX_MONEY, recipient))
            await db.commit()
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await database.transfer(sender, recipient, 1, 0)
        sender_bank, _ = await database.balances(sender)
        self.assertEqual(sender_bank, 100 * database.GALEAO)

    async def test_wallet_move_cannot_overflow_destination(self):
        user = 2022
        await database.balances(user)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE accounts SET wallet=? WHERE user_id=?", (database.MAX_MONEY, user))
            await db.commit()
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await database.move(user, 1, "bank", "wallet", "deposit")
        bank, wallet = await database.balances(user)
        self.assertEqual(bank, 100 * database.GALEAO)
        self.assertEqual(wallet, database.MAX_MONEY)

    async def test_admin_credit_cannot_overflow_account(self):
        user = 2023
        await database.balances(user)
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await database.adjust(999, user, "bank", database.MAX_MONEY, "Limite")
        bank, _ = await database.balances(user)
        self.assertEqual(bank, 100 * database.GALEAO)

    async def test_financial_api_rejects_boolean_integer_values(self):
        with self.assertRaises(ValueError):
            await database.transfer(1, True, 1, 5)
        with self.assertRaises(ValueError):
            await database.transfer(1, 2, 1, True)
        with self.assertRaises(ValueError):
            await database.loan(1, 1, True, 100)
        with self.assertRaises(ValueError):
            await database.adjust(1, 2, "bank", True, "Boolean não é valor monetário")

    async def test_transfer_rejects_self_and_invalid_fee(self):
        with self.assertRaises(ValueError):
            await database.transfer(5, 5, 1, 5)
        with self.assertRaises(ValueError):
            await database.transfer(5, 6, 1, 101)

    async def test_loan_status_reports_active_and_pending_contracts(self):
        active_user, pending_user = 1015, 1016
        await database.loan(active_user, 10 * database.GALEAO, 10, 500 * database.GALEAO)
        await database.loan(pending_user, 600 * database.GALEAO, 10, 500 * database.GALEAO)
        active = await database.loan_status(active_user)
        pending = await database.loan_status(pending_user)
        self.assertEqual(active[3], "active")
        self.assertEqual(active[2], 11 * database.GALEAO)
        self.assertEqual(pending[3], "pending")
        self.assertEqual(pending[2], 660 * database.GALEAO)

    async def test_small_loan_is_automatic_and_repayable(self):
        user = 2001
        result = await database.loan(user, 100 * database.GALEAO, 10, 500 * database.GALEAO)
        self.assertEqual(result["status"], "active")
        self.assertEqual(result["due"], 110 * database.GALEAO)
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, 100 * database.GALEAO)
        remaining = await database.pay_loan(user, 40 * database.GALEAO)
        self.assertEqual(remaining, 70 * database.GALEAO)

    async def test_large_loan_requires_owner_approval_and_is_not_credited_early(self):
        user = 2002
        result = await database.loan(user, 600 * database.GALEAO, 10, 500 * database.GALEAO)
        self.assertEqual(result["status"], "pending")
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, 0)
        pending = await database.pending_loans()
        self.assertEqual(len(pending), 1)
        uid, principal, due = await database.decide_loan(999, result["id"], True)
        self.assertEqual((uid, principal, due), (user, 600 * database.GALEAO, 660 * database.GALEAO))
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, 600 * database.GALEAO)
        with self.assertRaisesRegex(ValueError, "já analisada"):
            await database.decide_loan(999, result["id"], True)

    async def test_loan_approval_overflow_keeps_request_pending_atomically(self):
        user = 2030
        request = await database.loan(user, 600 * database.GALEAO, 10, 500 * database.GALEAO)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE accounts SET wallet=? WHERE user_id=?",
                (database.MAX_MONEY, user),
            )
            await db.commit()
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await database.decide_loan(999, request["id"], True)
        status = await database.loan_status(user)
        self.assertEqual(status[3], "pending")
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, database.MAX_MONEY)

    async def test_rejected_loan_never_credits_wallet(self):
        user = 2003
        result = await database.loan(user, 700 * database.GALEAO, 10, 500 * database.GALEAO)
        await database.decide_loan(999, result["id"], False)
        _, wallet = await database.balances(user)
        self.assertEqual(wallet, 0)

    async def test_adjustment_is_audited_and_economy_report_reconciles(self):
        user = 2005
        await database.adjust(999, user, "bank", 25 * database.GALEAO, "Correção autorizada")
        rows = await database.audit_history()
        self.assertEqual(rows[0][0], 999)
        self.assertEqual(rows[0][1], user)
        self.assertEqual(rows[0][3], 25 * database.GALEAO)
        report = await database.economy_report()
        self.assertEqual(report["accounts"], 1)
        self.assertEqual(report["bank_total"], 125 * database.GALEAO)
        self.assertEqual(report["money_supply"], 125 * database.GALEAO)

    async def test_user_cannot_have_two_active_or_pending_loans(self):
        user = 2004
        await database.loan(user, 50 * database.GALEAO, 10, 500 * database.GALEAO)
        with self.assertRaisesRegex(ValueError, "empréstimo ativo"):
            await database.loan(user, 60 * database.GALEAO, 10, 500 * database.GALEAO)


if __name__ == "__main__":
    unittest.main()
