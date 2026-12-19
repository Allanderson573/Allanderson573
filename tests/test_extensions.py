import unittest

import discord
from discord.ext import commands

from commands.banco import Banco
from commands.careers import Careers
from commands.rewards import Rewards
from commands.maintenance import Maintenance
from commands.portfolio import Portfolio
from commands.market import Market
from commands.support import Support
from commands.catalog import Catalog
from commands.admin import Administration
from commands.governance import Governance
from commands.estate import Estate
from commands.contracts import Contracts
from commands.insurance import Insurance


class ExtensionRegistrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_cogs_register_without_invalid_slash_commands(self):
        bot = commands.Bot(command_prefix="!", intents=discord.Intents.none())
        await bot.add_cog(Banco(bot))
        await bot.add_cog(Careers(bot))
        await bot.add_cog(Rewards(bot))
        await bot.add_cog(Maintenance(bot))
        await bot.add_cog(Portfolio(bot))
        await bot.add_cog(Market(bot))
        await bot.add_cog(Support(bot))
        await bot.add_cog(Catalog(bot))
        await bot.add_cog(Administration(bot))
        await bot.add_cog(Governance(bot))
        await bot.add_cog(Estate(bot))
        await bot.add_cog(Contracts(bot))
        await bot.add_cog(Insurance(bot))
        names = {command.name for command in bot.tree.get_commands()}
        expected = {
            "balance", "deposit", "withdraw", "transfer", "loan", "repayloan", "loanstatus",
            "statement", "loanrequests", "approveloan", "rejectloan",
            "adjustbalance", "auditlog", "economyreport", "backupdatabase",
            "careers", "career", "work", "promotion", "workhistory", "staffdiscipline", "justifyabsence", "staffrecords",
            "rewards", "dailyreward", "weeklyreward", "monthlyreward",
            "profile", "networth", "richest", "workrank", "myloans", "careerboard",
            "shop", "sellitem", "marketplace", "buylisting", "cancellisting", "inventory",
            "openrequest", "myrequests", "pendingrequests", "answerrequest", "closerequest",
            "catalogadd", "catalogstock", "catalogremove", "buyshopitem", "useitem", "adminpanel", "setbotcolor", "resetbotcolor",
            "centralbank", "councilreport", "reputation", "reputationadjust", "reportcase",
            "casefile", "investigationlist", "investigationupdate", "caseappeal", "appeals", "appealdecide", "prophet", "publishnews",
            "seasonstatus", "seasonjoin", "seasoncreate", "tournamentrank", "seasonpoints",
            "properties", "myproperties", "propertyadd", "propertyremove", "buyproperty",
            "contractcreate", "contractinbox", "contractaccept", "contractreject",
            "contractcomplete", "contractdispute", "contractresolve", "contractlist",
            "insuranceplans", "insurancecreate", "insurancefund", "policybuy", "mypolicies", "claimopen", "claimlist", "claimdecide",
        }
        self.assertEqual(names, expected)
        self.assertEqual(len(names), 91)
        self.assertTrue(all("_" not in name and " " not in name for name in names))
        allowed_options = {
            "amount", "recipient", "loanid", "target", "account", "operation", "reason",
            "department", "days", "member", "action", "item", "price", "description", "listingid", "subject", "details", "requestid", "response", "name", "stock", "itemid", "quantity", "color", "member", "delta", "caseid", "status", "decision", "category", "details", "title", "body", "duration", "propertyid", "terms", "contractid", "outcome", "points", "premium", "coverage", "claimid", "policyid",
        }
        for command in bot.tree.get_commands():
            for option in command.parameters:
                self.assertIn(option.name, allowed_options, f"Invalid option: {command.name}.{option.name}")
                self.assertNotIn("_", option.name)
        await bot.close()


if __name__ == "__main__":
    unittest.main()
