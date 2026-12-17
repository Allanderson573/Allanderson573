import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
from database import init_db

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")


class GringotesBot(commands.Bot):
    async def setup_hook(self):
        await init_db()
        await self.load_extension("commands.banco")
        await self.load_extension("commands.careers")
        await self.load_extension("commands.rewards")
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


bot = GringotesBot(command_prefix="!", intents=discord.Intents.default())


@bot.event
async def on_ready():
    print(f"Gringotes conectado como {bot.user}.")


if __name__ == "__main__":
    if not TOKEN or TOKEN == "COLOQUE_SEU_TOKEN_AQUI":
        raise SystemExit("Configure DISCORD_TOKEN no arquivo .env.")
    bot.run(TOKEN)
