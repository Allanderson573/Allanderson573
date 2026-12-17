import unittest

import discord
from discord.ext import commands

from commands import banco


class SlashCommandRegistrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_commands_and_options_register_without_underscores(self):
        bot = commands.Bot(command_prefix="!", intents=discord.Intents.none())
        try:
            await banco.setup(bot)
            registered = bot.tree.get_commands()
            names = [command.name for command in registered]
            self.assertGreaterEqual(len(names), 20)
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(all("_" not in name for name in names))
            for command in registered:
                self.assertTrue(
                    all("_" not in parameter.name for parameter in command.parameters),
                    msg=f"Underscore found in options for /{command.name}",
                )
            self.assertIn("modulecontrol", names)
            self.assertIn("emergencystop", names)
            self.assertIn("bankcontrols", names)
        finally:
            await bot.close()


if __name__ == "__main__":
    unittest.main()
