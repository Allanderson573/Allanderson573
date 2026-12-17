import unittest
from types import SimpleNamespace
from unittest.mock import patch

import discord
from discord.ext import commands

from commands import banco
import bot as bot_module
from bot import startup_enabled


class StartupSafetyTests(unittest.TestCase):
    def test_startup_is_disabled_by_default_and_for_false_values(self):
        with patch.object(bot_module, "ENABLE_BOT", "false"):
            self.assertFalse(startup_enabled())
        for value in ("", "false", "0", "no", "off", "disabled"):
            self.assertFalse(startup_enabled(value))

    def test_startup_requires_explicit_positive_value(self):
        for value in ("true", "1", "yes", "on", " TRUE "):
            self.assertTrue(startup_enabled(value))


class GlobalDirectorAuthorizationTests(unittest.TestCase):
    def test_director_is_authorized_without_owning_current_guild(self):
        interaction = SimpleNamespace(user=SimpleNamespace(id=123456789), guild=None)
        with patch.dict("os.environ", {"DIRECTOR_USER_ID": "123456789"}):
            self.assertTrue(banco.bank_admin(interaction))

    def test_server_owner_is_not_automatically_global_director(self):
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=222),
            guild=SimpleNamespace(owner_id=222),
        )
        with patch.dict("os.environ", {"DIRECTOR_USER_ID": "111"}):
            self.assertFalse(banco.bank_admin(interaction))

    def test_missing_or_invalid_director_id_fails_closed(self):
        interaction = SimpleNamespace(user=SimpleNamespace(id=123), guild=None)
        with patch.dict("os.environ", {"DIRECTOR_USER_ID": "not-a-discord-id"}):
            self.assertFalse(banco.bank_admin(interaction))
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(banco.bank_admin(interaction))


class SlashCommandRegistrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_commands_and_options_register_without_underscores(self):
        bot = commands.Bot(command_prefix="!", intents=discord.Intents.none())
        try:
            await banco.setup(bot)
            registered = bot.tree.get_commands()
            names = [command.name for command in registered]
            self.assertEqual(len(names), 79, "O inventário aprovado contém 79 comandos slash.")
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
            for required in ("openrequest","myrequests","pendingrequests","answerrequest","closerequest","adminpanel","prophet","healthcheck","createevent","events","joinevent","leaveevent","closeevent","reviewtrade","reputation","taxconfig","taxstatus","issuecard","mycard","lockcard","unlockcard","cardlimit","cardbuy","insuranceconfig","insuranceinfo","insureproperty","mypolicies","fileclaim","pendingclaims","decideclaim"):
                self.assertIn(required,names)
            module_control=next(command for command in registered if command.name=="modulecontrol")
            module_parameter=next(parameter for parameter in module_control.parameters if parameter.name=="module")
            self.assertIn("support",[choice.value for choice in module_parameter.choices])
            self.assertIn("events",[choice.value for choice in module_parameter.choices])
            self.assertIn("reputation",[choice.value for choice in module_parameter.choices])
            self.assertIn("taxes",[choice.value for choice in module_parameter.choices])
            self.assertIn("cards",[choice.value for choice in module_parameter.choices])
            self.assertIn("insurance",[choice.value for choice in module_parameter.choices])
        finally:
            await bot.close()


if __name__ == "__main__":
    unittest.main()
