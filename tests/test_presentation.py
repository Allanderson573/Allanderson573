import tempfile
import unittest
from pathlib import Path

import discord
import database
import presentation


class PresentationSettingsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_database = database.DB
        self.old_presentation_database = presentation.DB
        self.old_color = presentation._global_color
        path = Path(self.temp.name) / "presentation-test.sqlite3"
        database.DB = presentation.DB = path
        await database.init_db()
        await presentation.init_presentation()

    async def asyncTearDown(self):
        database.DB = self.old_database
        presentation.DB = self.old_presentation_database
        presentation._global_color = self.old_color
        self.temp.cleanup()

    async def test_global_color_overrides_every_panel_fallback(self):
        selected = await presentation.set_global_color(999, "#123aBC")
        self.assertEqual(selected, "#123ABC")
        self.assertEqual(
            presentation.embed_color("BALANCE_PANEL_COLOR", discord.Color.gold()).value,
            0x123ABC,
        )
        self.assertEqual(
            presentation.embed_color("WORK_PANEL_COLOR", discord.Color.green()).value,
            0x123ABC,
        )

    async def test_global_color_persists_after_reinitialization(self):
        await presentation.set_global_color(999, "AABBCC")
        presentation._global_color = None
        await presentation.init_presentation()
        self.assertEqual(
            presentation.embed_color("ANY_PANEL_COLOR", discord.Color.gold()).value,
            0xAABBCC,
        )

    async def test_invalid_color_is_rejected_without_changing_current_setting(self):
        await presentation.set_global_color(999, "#112233")
        with self.assertRaises(ValueError):
            await presentation.set_global_color(999, "not-a-color")
        self.assertEqual(
            presentation.embed_color("ANY_PANEL_COLOR", discord.Color.gold()).value,
            0x112233,
        )

    async def test_reset_restores_panel_fallbacks(self):
        await presentation.set_global_color(999, "#123456")
        await presentation.reset_global_color(999)
        self.assertEqual(
            presentation.embed_color("ANY_PANEL_COLOR", discord.Color.green()).value,
            discord.Color.green().value,
        )


if __name__ == "__main__":
    unittest.main()
