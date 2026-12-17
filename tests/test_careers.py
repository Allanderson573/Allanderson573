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

    async def test_invalid_department_and_empty_reason_are_rejected(self):
        with self.assertRaises(ValueError):
            await careers.do_work(3003, "treasury")
        with self.assertRaises(ValueError):
            await careers.change_status(999, 3003, "banking", "warn", "  ")


if __name__ == "__main__":
    unittest.main()
