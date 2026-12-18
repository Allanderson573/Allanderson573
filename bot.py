import os
import logging
import discord
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

from database import init_db
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gringotes")
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")


class GringotesBot(commands.Bot):
    async def setup_hook(self):
        await init_db()
        await self.load_extension("commands.banco")
        await self.load_extension("commands.careers")
        await self.load_extension("commands.rewards")
        await self.load_extension("commands.maintenance")
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


bot = GringotesBot(command_prefix="!", intents=discord.Intents.default())


@bot.event
async def on_ready():
    logger.info("Gringotes conectado como %s.", bot.user)


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    logger.error(
        "Falha em comando de aplicação %s para usuário %s",
        interaction.command.qualified_name if interaction.command else "desconhecido",
        interaction.user.id,
        exc_info=(type(error), error, error.__traceback__),
    )
    message = "A Câmara encontrou uma falha ao processar a solicitação. Nenhuma confirmação deve ser considerada válida; consulte novamente seu saldo ou extrato."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    if not TOKEN or TOKEN == "COLOQUE_SEU_TOKEN_AQUI":
        raise SystemExit("Configure DISCORD_TOKEN no arquivo .env.")
    bot.run(TOKEN)
