import asyncio
import tempfile
import unittest
from pathlib import Path

import aiosqlite

import database
import commands.careers as careers


class CareerSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "careers.db"
        database.DB = self.db_path
        careers.DB = self.db_path
        await database.init_db()
        await careers.init_career_db()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    async def test_careers_are_independent_by_department(self):
        user = 3001
        await careers.do_work(user, "banking")
        await careers.do_work(user, "maintenance")
        banking = await careers.fetch_career(user, "banking")
        maintenance = await careers.fetch_career(user, "maintenance")
        services = await careers.fetch_career(user, "services")
        self.assertEqual(banking[2], 1)
        self.assertEqual(maintenance[2], 1)
        self.assertEqual(services[2], 0)

    async def test_salary_credit_respects_account_balance_cap_and_rolls_back_shift(self):
        user = 3008
        await database.balances(user)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE accounts SET bank=? WHERE user_id=?",
                (database.MAX_MONEY, user),
            )
            await db.commit()
        with self.assertRaisesRegex(ValueError, "limite máximo"):
            await careers.do_work(user, "banking")
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[2], 0)
        self.assertIsNone(row[5])

    async def test_concurrent_work_requests_pay_only_one_shift(self):
        user = 3012
        results = await asyncio.gather(
            careers.do_work(user, "banking"),
            careers.do_work(user, "banking"),
            return_exceptions=True,
        )
        self.assertEqual(sum(not isinstance(item, Exception) for item in results), 1)
        self.assertEqual(sum(isinstance(item, ValueError) for item in results), 1)
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[2], 1)
        bank, _ = await database.balances(user)
        self.assertEqual(bank, 110 * database.GALEAO)

    async def test_promotion_requires_xp_shifts_and_performance(self):
        user = 3013
        await careers.fetch_career(user, "banking")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET xp=250,completed=10,performance=84 "
                "WHERE user_id=? AND department='banking'",
                (user,),
            )
            await db.commit()
        with self.assertRaisesRegex(ValueError, "desempenho mínimo"):
            await careers.promote_user(user, "banking")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET performance=85 WHERE user_id=? AND department='banking'",
                (user,),
            )
            await db.commit()
        self.assertEqual(await careers.promote_user(user, "banking"), 2)
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[0], 2)

    async def test_work_cooldown_is_enforced_per_department(self):
        user = 3009
        await careers.do_work(user, "services")
        with self.assertRaisesRegex(ValueError, "Novo expediente disponível"):
            await careers.do_work(user, "services")

    async def test_warning_reduces_performance_and_is_audited(self):
        user = 3002
        await careers.fetch_career(user, "services")
        await careers.change_status(999, user, "services", "warn", "Ausência sem justificativa")
        row = await careers.fetch_career(user, "services")
        self.assertEqual(row[3], 90)
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT event,details,actor_id FROM career_history WHERE user_id=?",
                (user,),
            )
            self.assertEqual(await cur.fetchone(), ("warn", "Ausência sem justificativa", 999))

    async def test_automatic_absence_warning_and_suspension(self):
        user = 3004
        await careers.fetch_career(user, "banking")
        old = (careers.datetime.now(careers.timezone.utc) - careers.timedelta(days=8)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET last_activity_at=? WHERE user_id=? AND department='banking'",
                (old, user),
            )
            await db.commit()
        await careers.apply_absence_discipline()
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[3], 90)
        self.assertEqual(row[4], "active")
        older = (careers.datetime.now(careers.timezone.utc) - careers.timedelta(days=15)).isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET last_activity_at=? WHERE user_id=? AND department='banking'",
                (older, user),
            )
            await db.commit()
        await careers.apply_absence_discipline()
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[4], "suspended")

    async def test_justified_absence_protects_user_during_approved_window(self):
        user = 3005
        await careers.fetch_career(user, "services")
        until = await careers.justify_absence(user, "services", 3, "Compromisso pessoal")
        await careers.apply_absence_discipline(now=careers.datetime.now(careers.timezone.utc) + careers.timedelta(days=1))
        row = await careers.fetch_career(user, "services")
        self.assertEqual(row[3], 100)
        self.assertEqual(row[4], "active")
        self.assertGreater(until, careers.datetime.now(careers.timezone.utc))

    async def test_justification_is_rate_limited_to_once_per_30_days(self):
        user = 3006
        await careers.fetch_career(user, "maintenance")
        await careers.justify_absence(user, "maintenance", 2, "Licença temporária")
        with self.assertRaisesRegex(ValueError, "últimos 30 dias"):
            await careers.justify_absence(user, "maintenance", 2, "Nova justificativa")

    async def test_reinstatement_resets_automatic_absence_stage(self):
        user = 3007
        await careers.fetch_career(user, "banking")
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET status='suspended',absence_stage=2 WHERE user_id=? AND department='banking'",
                (user,),
            )
            await db.commit()
        await careers.change_status(999, user, "banking", "reinstate", "Retorno autorizado")
        row = await careers.fetch_career(user, "banking")
        self.assertEqual(row[4], "active")
        async with aiosqlite.connect(self.db_path) as db:
            cur = await db.execute(
                "SELECT absence_stage,last_activity_at FROM careers WHERE user_id=? AND department='banking'",
                (user,),
            )
            stage, activity = await cur.fetchone()
        self.assertEqual(stage, 0)
        self.assertIsNotNone(activity)

    async def test_justification_rejects_boolean_day_count(self):
        with self.assertRaisesRegex(ValueError, "justificativa deve cobrir"):
            await careers.justify_absence(3010, "banking", True, "Valor booleano não é duração")

    async def test_absence_monitor_requires_timezone_aware_reference(self):
        with self.assertRaisesRegex(ValueError, "fuso horário"):
            await careers.apply_absence_discipline(
                now=careers.datetime(2026, 12, 17, 12, 0, 0)
            )

    async def test_legacy_naive_activity_timestamp_is_interpreted_as_utc(self):
        user = 3011
        await careers.fetch_career(user, "services")
        old = (careers.datetime.now(careers.timezone.utc) - careers.timedelta(days=8))
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE careers SET last_activity_at=? WHERE user_id=? AND department='services'",
                (old.replace(tzinfo=None).isoformat(), user),
            )
            await db.commit()
        await careers.apply_absence_discipline()
        row = await careers.fetch_career(user, "services")
        self.assertEqual(row[3], 90)

    async def test_invalid_department_and_empty_reason_are_rejected(self):
        with self.assertRaises(ValueError):
            await careers.do_work(3003, "treasury")
        with self.assertRaises(ValueError):
            await careers.change_status(999, 3003, "banking", "warn", "  ")


if __name__ == "__main__":
    unittest.main()
