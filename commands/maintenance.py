from __future__ import annotations

import logging
import os

import discord
from discord import app_commands
from discord.ext import commands, tasks

from backup import create_backup
from config import env_int

OWNER_ID = env_int("BOT_OWNER_ID", 0, 0, 9_223_372_036_854_775_807)
logger = logging.getLogger("gringotes.maintenance")


class Maintenance(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        if not self.daily_backup.is_running():
            self.daily_backup.start()

    def cog_unload(self):
        self.daily_backup.cancel()

    @tasks.loop(hours=24)
    async def daily_backup(self):
        try:
            path = await create_backup()
            logger.info("Backup diário concluído: %s", path.name)
        except Exception:
            logger.exception("Falha ao criar backup diário do banco.")

    @daily_backup.before_loop
    async def before_daily_backup(self):
        await self.bot.wait_until_ready()
        try:
            path = await create_backup()
            logger.info("Backup inicial concluído: %s", path.name)
        except Exception:
            logger.exception("Falha ao criar backup inicial do banco.")

    @app_commands.command(name="backupdatabase", description="Proprietário: gere e baixe um backup verificado do banco.")
    async def backupdatabase(self, interaction: discord.Interaction):
        if not OWNER_ID or interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "Apenas o proprietário global pode gerar e baixar cópias do banco.",
                ephemeral=True,
            )
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            path = await create_backup()
            await interaction.followup.send(
                "🔐 **Backup concluído e verificado.** Guarde este arquivo em local seguro.",
                file=discord.File(path, filename=path.name),
                ephemeral=True,
            )
        except Exception:
            logger.exception("Falha no backup manual solicitado pelo proprietário.")
            await interaction.followup.send(
                "A Câmara não conseguiu concluir o backup. Consulte os registros técnicos.",
                ephemeral=True,
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(Maintenance(bot))
