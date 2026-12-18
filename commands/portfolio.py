from __future__ import annotations

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, fmt
from presentation import embed_color


class Portfolio(commands.Cog):
    """Public-facing account summaries and global, read-only rankings."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="profile", description="Consulte seu perfil financeiro e profissional em Gringotes.")
    async def profile(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT bank,wallet FROM accounts WHERE user_id=?", (interaction.user.id,)
            )
            account = await cur.fetchone()
            cur = await db.execute(
                "SELECT COUNT(*),COALESCE(SUM(xp),0),COALESCE(SUM(completed),0) "
                "FROM careers WHERE user_id=?", (interaction.user.id,)
            )
            career_count, xp, shifts = await cur.fetchone()
            cur = await db.execute(
                "SELECT COALESCE(SUM(due),0) FROM loans "
                "WHERE user_id=? AND status='active'", (interaction.user.id,)
            )
            debt = (await cur.fetchone())[0]
        bank, wallet = account or (0, 0)
        net_worth = bank + wallet - debt
        embed = discord.Embed(
            title="🪪 Registro do Titular • Gringotes",
            description=f"Perfil global de {interaction.user.mention}. Seus dados acompanham você entre servidores.",
            color=embed_color("PROFILE_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Conta bancária", value=fmt(bank), inline=True)
        embed.add_field(name="Carteira", value=fmt(wallet), inline=True)
        embed.add_field(name="Dívida ativa", value=fmt(debt), inline=True)
        embed.add_field(name="Patrimônio líquido", value=f"**{fmt(net_worth)}**", inline=False)
        embed.add_field(name="Carreiras", value=str(career_count), inline=True)
        embed.add_field(name="Experiência profissional", value=f"{xp:,} XP", inline=True)
        embed.add_field(name="Expedientes concluídos", value=f"{shifts:,}", inline=True)
        embed.set_footer(text="O patrimônio considera banco + carteira − dívidas ativas; não inclui bens ainda não implementados.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="networth", description="Calcule seu patrimônio líquido, descontando dívidas ativas.")
    async def networth(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT COALESCE(bank,0),COALESCE(wallet,0) FROM accounts WHERE user_id=?",
                (interaction.user.id,),
            )
            account = await cur.fetchone()
            cur = await db.execute(
                "SELECT COALESCE(SUM(due),0) FROM loans WHERE user_id=? AND status='active'",
                (interaction.user.id,),
            )
            debt = (await cur.fetchone())[0]
        bank, wallet = account or (0, 0)
        gross = bank + wallet
        embed = discord.Embed(
            title="⚖️ Câmara de Patrimônio",
            description="Apuração consolidada das contas registradas em Gringotes.",
            color=embed_color("NETWORTH_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Ativos financeiros", value=fmt(gross), inline=True)
        embed.add_field(name="Dívidas ativas", value=fmt(debt), inline=True)
        embed.add_field(name="Patrimônio líquido", value=f"**{fmt(gross - debt)}**", inline=False)
        embed.set_footer(text="Cálculo: banco + carteira − saldo devedor. Propriedades e itens não estão incluídos.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="richest", description="Veja o ranking global dos maiores patrimônios líquidos.")
    async def richest(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT a.user_id, a.bank+a.wallet-COALESCE(l.debt,0) AS net_worth "
                "FROM accounts a LEFT JOIN ("
                "SELECT user_id,SUM(due) AS debt FROM loans WHERE status='active' GROUP BY user_id"
                ") l ON l.user_id=a.user_id ORDER BY net_worth DESC,a.user_id ASC LIMIT 10"
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="🏆 Os maiores patrimônios de Gringotes",
            description="Classificação global, compartilhada entre todos os servidores.",
            color=embed_color("RICHES_PANEL_COLOR", discord.Color.gold()),
        )
        if not rows:
            embed.description = "Ainda não há titulares registrados na contabilidade."
        else:
            lines = []
            for position, (user_id, net_worth) in enumerate(rows, 1):
                lines.append(f"**{position}.** <@{user_id}> — {fmt(net_worth)}")
            embed.description = "\n".join(lines)
        embed.set_footer(text="Ranking calculado pelo patrimônio líquido; dívidas ativas são descontadas.")
        await interaction.response.send_message(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="workrank", description="Consulte o ranking global de experiência profissional.")
    async def workrank(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT user_id,SUM(xp) AS total_xp,SUM(completed) AS total_shifts "
                "FROM careers GROUP BY user_id ORDER BY total_xp DESC,total_shifts DESC,user_id ASC LIMIT 10"
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="🎖️ Quadro de Mérito de Gringotes",
            description="Ranking global de experiência acumulada nas três carreiras.",
            color=embed_color("WORKRANK_PANEL_COLOR", discord.Color.blurple()),
        )
        if not rows:
            embed.description = "Nenhum expediente foi registrado até o momento."
        else:
            lines = [
                f"**{position}.** <@{user_id}> — **{xp:,} XP** · {shifts:,} expedientes"
                for position, (user_id, xp, shifts) in enumerate(rows, 1)
            ]
            embed.description = "\n".join(lines)
        embed.set_footer(text="A experiência das carreiras bancária, manutenção e serviços é somada.")
        await interaction.response.send_message(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="myloans", description="Consulte seus empréstimos atuais e anteriores.")
    async def myloans(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT id,principal,due,status,requested_at FROM loans "
                "WHERE user_id=? ORDER BY id DESC LIMIT 10", (interaction.user.id,)
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="📜 Livro de Empréstimos",
            description="Registro das suas solicitações e operações de crédito.",
            color=embed_color("MYLOANS_PANEL_COLOR", discord.Color.gold()),
        )
        if not rows:
            embed.description = "Não há empréstimos ou solicitações registrados em seu nome."
        else:
            for loan_id, principal, due, status, requested_at in rows:
                status_label = {
                    "active": "Ativo",
                    "pending": "Aguardando aprovação",
                    "paid": "Quitado",
                    "rejected": "Recusado",
                }.get(status, status)
                embed.add_field(
                    name=f"Empréstimo #{loan_id} · {status_label}",
                    value=f"**Principal:** {fmt(principal)}\n**Saldo devedor:** {fmt(due)}\n**Registro:** {requested_at}",
                    inline=False,
                )
        embed.set_footer(text="Os valores refletem o livro contábil de Gringotes.")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Portfolio(bot))
