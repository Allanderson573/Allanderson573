import unittest

from config import command_sync_settings, validate_runtime_config


class RuntimeConfigTests(unittest.TestCase):
    def test_guild_sync_is_the_default_and_requires_a_positive_server_id(self):
        self.assertEqual(command_sync_settings({"GUILD_ID": "12345"}), ("guild", 12345))
        for guild_id in ("", "0", "-1", "not-a-number", "9223372036854775808"):
            with self.subTest(guild_id=guild_id), self.assertRaises(ValueError):
                command_sync_settings({"GUILD_ID": guild_id})

    def test_global_sync_requires_an_explicit_second_switch(self):
        with self.assertRaisesRegex(ValueError, "bloqueada"):
            command_sync_settings({"COMMAND_SYNC_MODE": "global"})
        self.assertEqual(
            command_sync_settings({
                "COMMAND_SYNC_MODE": "global",
                "ALLOW_GLOBAL_COMMAND_SYNC": "true",
            }),
            ("global", None),
        )

    def test_unknown_sync_mode_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "COMMAND_SYNC_MODE"):
            command_sync_settings({"COMMAND_SYNC_MODE": "automatic"})

    def test_runtime_requires_token_owner_and_safe_sync_target(self):
        valid = {
            "DISCORD_TOKEN": "test-token-not-a-real-secret",
            "BOT_OWNER_ID": "123456789",
            "GUILD_ID": "987654321",
        }
        result = validate_runtime_config(valid)
        self.assertEqual(result["owner_id"], 123456789)
        self.assertEqual(result["sync_mode"], "guild")
        oversized_owner = dict(valid)
        oversized_owner["BOT_OWNER_ID"] = "9223372036854775808"
        with self.assertRaises(ValueError):
            validate_runtime_config(oversized_owner)
        for placeholder in ("COLOQUE_SEU_TOKEN_AQUI", "TOKEN_DO_BOT_DE_TESTE"):
            invalid = dict(valid)
            invalid["DISCORD_TOKEN"] = placeholder
            with self.subTest(token=placeholder), self.assertRaises(ValueError):
                validate_runtime_config(invalid)
        for key in ("DISCORD_TOKEN", "BOT_OWNER_ID", "GUILD_ID"):
            invalid = dict(valid)
            invalid[key] = ""
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_runtime_config(invalid)

    def test_global_runtime_requires_both_explicit_switches(self):
        values = {
            "DISCORD_TOKEN": "test-token-not-a-real-secret",
            "BOT_OWNER_ID": "123456789",
            "COMMAND_SYNC_MODE": "global",
            "ALLOW_GLOBAL_COMMAND_SYNC": "true",
        }
        self.assertEqual(validate_runtime_config(values)["sync_mode"], "global")
        values["ALLOW_GLOBAL_COMMAND_SYNC"] = "false"
        with self.assertRaises(ValueError):
            validate_runtime_config(values)


if __name__ == "__main__":
    unittest.main()
