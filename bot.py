import logging

import discord
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()

from config import validate_runtime_config
from database import init_db
from presentation import init_presentation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gringotes")
RUNTIME_CONFIG = None


class GringotesBot(commands.Bot):
    async def setup_hook(self):
        await init_db()
        await init_presentation()
        for extension in (
            "commands.banco",
            "commands.careers",
            "commands.rewards",
            "commands.maintenance",
            "commands.portfolio",
            "commands.market",
            "commands.catalog",
            "commands.admin",
            "commands.governance",
            "commands.estate",
            "commands.contracts",
            "commands.insurance",
            "commands.support",
        ):
            await self.load_extension(extension)
        if RUNTIME_CONFIG["sync_mode"] == "guild":
            guild = discord.Object(id=RUNTIME_CONFIG["guild_id"])
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info("Comandos sincronizados somente no servidor de staging %s.", guild.id)
        else:
            await self.tree.sync()
            logger.warning("Comandos sincronizados globalmente por configuração explícita.")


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
    message = (
        "A Câmara encontrou uma falha ao processar a solicitação. "
        "Nenhuma confirmação deve ser considerada válida; consulte novamente seu saldo ou extrato."
    )
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    try:
        RUNTIME_CONFIG = validate_runtime_config()
    except ValueError as exc:
        raise SystemExit(f"Configuração insegura ou incompleta: {exc}") from None
    bot.run(RUNTIME_CONFIG["token"])
