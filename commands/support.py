from __future__ import annotations

import os
import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB
from presentation import embed_color


def owner_id() -> int:
    try:
        return int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        return 0


def is_owner(interaction: discord.Interaction) -> bool:
    configured = owner_id()
    return bool(configured and interaction.user.id == configured)


async def init_support_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS support_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open'
                    CHECK(status IN ('open','answered','closed')),
                response TEXT NOT NULL DEFAULT '',
                answered_by INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_support_status ON support_requests(status,id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_support_user ON support_requests(user_id,id DESC)")
        await db.commit()


async def open_request(user_id: int, subject: str, details: str) -> int:
    subject, details = subject.strip(), details.strip()
    if not 5 <= len(subject) <= 80:
        raise ValueError("O assunto deve ter entre 5 e 80 caracteres.")
    if not 20 <= len(details) <= 1500:
        raise ValueError("Descreva a solicitação em 20 a 1.500 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT COUNT(*) FROM support_requests WHERE user_id=? AND status IN ('open','answered')",
            (user_id,),
        )
        if (await cur.fetchone())[0] >= 5:
            await db.rollback()
            raise ValueError("Você já possui cinco solicitações em andamento. Aguarde o atendimento.")
        cur = await db.execute(
            "INSERT INTO support_requests(user_id,subject,details) VALUES(?,?,?)",
            (user_id, subject, details),
        )
        await db.commit()
        return cur.lastrowid


async def user_requests(user_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,subject,status,response,created_at FROM support_requests "
            "WHERE user_id=? ORDER BY id DESC LIMIT 15",
            (user_id,),
        )
        return await cur.fetchall()


async def pending_requests():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,user_id,subject,details,status,created_at FROM support_requests "
            "WHERE status IN ('open','answered') ORDER BY id LIMIT 25"
        )
        return await cur.fetchall()


async def answer_request(actor_id: int, request_id: int, response: str):
    response = response.strip()
    if not 5 <= len(response) <= 1500:
        raise ValueError("A resposta deve ter entre 5 e 1.500 caracteres.")
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "UPDATE support_requests SET response=?,status='answered',answered_by=?,"
            "updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='open'",
            (response, actor_id, request_id),
        )
        await db.commit()
        if cur.rowcount != 1:
            raise ValueError("Solicitação inexistente ou que já recebeu resposta.")


async def close_request(actor_id: int, request_id: int, privileged: bool):
    async with aiosqlite.connect(DB) as db:
        if privileged:
            cur = await db.execute(
                "UPDATE support_requests SET status='closed',updated_at=CURRENT_TIMESTAMP "
                "WHERE id=? AND status IN ('open','answered')",
                (request_id,),
            )
        else:
            cur = await db.execute(
                "UPDATE support_requests SET status='closed',updated_at=CURRENT_TIMESTAMP "
                "WHERE id=? AND user_id=? AND status IN ('open','answered')",
                (request_id, actor_id),
            )
        await db.commit()
        if cur.rowcount != 1:
            raise ValueError("Solicitação não encontrada, já encerrada ou sem autorização.")


class Support(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="openrequest", description="Abra uma solicitação confidencial com Gringotes.")
    async def openrequest(
        self, interaction: discord.Interaction,
        subject: str,
        details: str,
    ):
        try:
            request_id = await open_request(interaction.user.id, subject, details)
            await interaction.response.send_message(
                f"📜 **Solicitação registrada.**\n> Protocolo: **#{request_id}**\n"
                "> A equipe de Gringotes poderá consultar seu pedido. Use /myrequests para acompanhar.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="myrequests", description="Consulte suas solicitações de atendimento.")
    async def myrequests(self, interaction: discord.Interaction):
        rows = await user_requests(interaction.user.id)
        embed = discord.Embed(
            title="📜 Correspondências com Gringotes",
            color=embed_color("SUPPORT_PANEL_COLOR", discord.Color.gold()),
        )
        if not rows:
            embed.description = "Você ainda não abriu solicitações."
        for request_id, subject, status, response, created in rows:
            detail = f"> Estado: **{status}**\n> Aberta: {created}"
            if response:
                detail += f"\n**Resposta:** {discord.utils.escape_markdown(response[:700])}"
            embed.add_field(name=f"#{request_id} • {discord.utils.escape_markdown(subject)}", value=detail, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="pendingrequests", description="Proprietário: consulte a fila de atendimento.")
    async def pendingrequests(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode consultar a fila.", ephemeral=True)
            return
        rows = await pending_requests()
        embed = discord.Embed(title="📨 Fila de Atendimento", color=embed_color("SUPPORT_ADMIN_COLOR", discord.Color.dark_gold()))
        if not rows:
            embed.description = "Não há solicitações pendentes."
        for request_id, user_id, subject, details, status, created in rows:
            embed.add_field(
                name=f"#{request_id} • {discord.utils.escape_markdown(subject)} • {status}",
                value=f"> Titular: <@{user_id}>\n> Aberta: {created}\n{discord.utils.escape_markdown(details[:700])}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="answerrequest", description="Proprietário: responda a uma solicitação.")
    async def answerrequest(
        self, interaction: discord.Interaction,
        requestid: app_commands.Range[int, 1],
        response: str,
    ):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode responder solicitações.", ephemeral=True)
            return
        try:
            await answer_request(interaction.user.id, requestid, response)
            await interaction.response.send_message(f"Resposta registrada no protocolo **#{requestid}**.", ephemeral=True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="closerequest", description="Encerre uma solicitação sua ou, como proprietário, qualquer protocolo.")
    async def closerequest(self, interaction: discord.Interaction, requestid: app_commands.Range[int, 1]):
        try:
            await close_request(interaction.user.id, requestid, is_owner(interaction))
            await interaction.response.send_message(f"Solicitação **#{requestid}** encerrada.", ephemeral=True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)


async def setup(bot: commands.Bot):
    await init_support_db()
    await bot.add_cog(Support(bot))
