from __future__ import annotations

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, balances, fmt
from presentation import embed_color

DEPARTMENTS = {
    "banking": "Departamento Bancário",
    "maintenance": "Departamento de Manutenção",
    "services": "Departamento de Serviços",
}


def _status_label(status: str) -> str:
    return {
        "active": "Ativa",
        "suspended": "Suspensa",
        "dismissed": "Desligada",
    }.get(status, "Indefinida")


class Portfolio(commands.Cog):
    """Private account intelligence and global, read-only leaderboards."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="profile", description="Consulte seu dossiê financeiro e profissional completo.")
    async def profile(self, interaction: discord.Interaction):
        bank, wallet = await balances(interaction.user.id)
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT COALESCE(SUM(due),0) FROM loans WHERE user_id=? AND status='active'",
                (interaction.user.id,),
            )
            debt = (await cur.fetchone())[0]
            cur = await db.execute(
                "SELECT department,level,xp,completed,performance,status FROM careers "
                "WHERE user_id=? ORDER BY department",
                (interaction.user.id,),
            )
            careers = await cur.fetchall()

        net_worth = bank + wallet - debt
        embed = discord.Embed(
            title="🪪 Dossiê do Titular • Gringotes",
            description=(
                f"Registro global de {interaction.user.mention}. "
                "Seu histórico acompanha você em todos os servidores integrados."
            ),
            color=embed_color("PROFILE_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="🏦 Cofre bancário", value=f"**{fmt(bank)}**", inline=True)
        embed.add_field(name="👛 Carteira", value=f"**{fmt(wallet)}**", inline=True)
        embed.add_field(name="📜 Dívida ativa", value=f"**{fmt(debt)}**", inline=True)
        embed.add_field(name="⚖️ Patrimônio líquido", value=f"**{fmt(net_worth)}**", inline=False)

        if careers:
            for department, level, xp, shifts, performance, status in careers:
                label = DEPARTMENTS.get(department, department.title())
                embed.add_field(
                    name=f"{label} • Nível {level}",
                    value=(
                        f"**Situação:** {_status_label(status)}\n"
                        f"**Experiência:** {xp:,} XP · **Expedientes:** {shifts:,}\n"
                        f"**Desempenho:** {performance}/100"
                    ),
                    inline=True,
                )
        else:
            embed.add_field(
                name="🎖️ Vida profissional",
                value="Você ainda não iniciou uma carreira. Consulte /careers.",
                inline=False,
            )
        embed.set_footer(
            text="Patrimônio = banco + carteira − dívidas ativas. Bens não implementados não são estimados."
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="networth", description="Apure seus ativos, dívidas e patrimônio líquido.")
    async def networth(self, interaction: discord.Interaction):
        bank, wallet = await balances(interaction.user.id)
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT COALESCE(SUM(due),0) FROM loans WHERE user_id=? AND status='active'",
                (interaction.user.id,),
            )
            debt = (await cur.fetchone())[0]
        gross = bank + wallet
        net = gross - debt
        embed = discord.Embed(
            title="⚖️ Balanço patrimonial",
            description="Apuração consolidada dos ativos financeiros e obrigações registradas.",
            color=embed_color("NETWORTH_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Ativos no banco", value=fmt(bank), inline=True)
        embed.add_field(name="Ativos na carteira", value=fmt(wallet), inline=True)
        embed.add_field(name="Ativos totais", value=f"**{fmt(gross)}**", inline=True)
        embed.add_field(name="Dívidas ativas", value=f"**{fmt(debt)}**", inline=True)
        embed.add_field(name="Patrimônio líquido", value=f"**{fmt(net)}**", inline=True)
        embed.set_footer(text="Cálculo sem estimativas: banco + carteira − saldo devedor.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="richest", description="Consulte os dez maiores patrimônios líquidos globais.")
    async def richest(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT a.user_id,a.bank+a.wallet-COALESCE(l.debt,0) AS net_worth "
                "FROM accounts a LEFT JOIN ("
                "SELECT user_id,SUM(due) AS debt FROM loans WHERE status='active' GROUP BY user_id"
                ") l ON l.user_id=a.user_id ORDER BY net_worth DESC,a.user_id ASC LIMIT 10"
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="🏆 Os maiores patrimônios de Gringotes",
            description="Classificação global por patrimônio líquido, com dívidas descontadas.",
            color=embed_color("RICHES_PANEL_COLOR", discord.Color.gold()),
        )
        if rows:
            embed.description += "\n\n" + "\n".join(
                f"**{position}.** <@{user_id}> — **{fmt(net_worth)}**"
                for position, (user_id, net_worth) in enumerate(rows, 1)
            )
        else:
            embed.description = "Ainda não há titulares registrados na contabilidade."
        embed.set_footer(text="Ranking global e somente de consulta; nenhum saldo pode ser alterado por aqui.")
        await interaction.response.send_message(
            embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
        )

    @app_commands.command(name="workrank", description="Veja o ranking global de experiência profissional.")
    async def workrank(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT user_id,SUM(xp) AS total_xp,SUM(completed) AS total_shifts "
                "FROM careers GROUP BY user_id ORDER BY total_xp DESC,total_shifts DESC,user_id ASC LIMIT 10"
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="🎖️ Quadro de Mérito de Gringotes",
            description="Os dez titulares com maior experiência acumulada nas três carreiras.",
            color=embed_color("WORKRANK_PANEL_COLOR", discord.Color.blurple()),
        )
        if rows:
            embed.description += "\n\n" + "\n".join(
                f"**{position}.** <@{user_id}> — **{xp:,} XP** · {shifts:,} expedientes"
                for position, (user_id, xp, shifts) in enumerate(rows, 1)
            )
        else:
            embed.description = "Nenhum expediente foi registrado até o momento."
        embed.set_footer(text="Empates são ordenados de forma estável pelo número de titular.")
        await interaction.response.send_message(
            embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
        )

    @app_commands.command(name="careerboard", description="Consulte o quadro de mérito de um departamento.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def careerboard(self, interaction: discord.Interaction, department: app_commands.Choice[str]):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT user_id,level,xp,completed,performance,status FROM careers "
                "WHERE department=? AND status='active' ORDER BY xp DESC,completed DESC,user_id ASC LIMIT 10",
                (department.value,),
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title=f"🏅 Quadro de Mérito • {DEPARTMENTS[department.value]}",
            description="Classificação dos vínculos ativos por experiência, expedientes e desempenho registrado.",
            color=embed_color("CAREERBOARD_PANEL_COLOR", discord.Color.blurple()),
        )
        if rows:
            lines = []
            for position, (user_id, level, xp, shifts, performance, status) in enumerate(rows, 1):
                lines.append(
                    f"**{position}.** <@{user_id}> · Nível {level} · {xp:,} XP\n"
                    f"{shifts:,} expedientes · desempenho {performance}/100 · {_status_label(status)}"
                )
            embed.description += "\n\n" + "\n\n".join(lines)
        else:
            embed.description = "Este departamento ainda não possui registros profissionais."
        await interaction.response.send_message(
            embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
        )

    @app_commands.command(name="myloans", description="Consulte seu histórico completo de solicitações e empréstimos.")
    async def myloans(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT id,principal,due,status,requested_at FROM loans "
                "WHERE user_id=? ORDER BY id DESC LIMIT 10",
                (interaction.user.id,),
            )
            rows = await cur.fetchall()
        embed = discord.Embed(
            title="📜 Livro de Crédito do Titular",
            description="As dez solicitações e operações mais recentes registradas em seu nome.",
            color=embed_color("MYLOANS_PANEL_COLOR", discord.Color.gold()),
        )
        if rows:
            labels = {
                "active": "Em andamento",
                "pending": "Aguardando análise",
                "paid": "Quitado",
                "rejected": "Recusado",
            }
            for loan_id, principal, due, status, requested_at in rows:
                embed.add_field(
                    name=f"Contrato #{loan_id} · {labels.get(status, 'Situação não identificada')}",
                    value=(
                        f"**Valor original:** {fmt(principal)}\n"
                        f"**Saldo registrado:** {fmt(due)}\n"
                        f"**Data do registro:** {requested_at}"
                    ),
                    inline=False,
                )
        else:
            embed.description = "Não há empréstimos ou solicitações registrados em seu nome."
        embed.set_footer(text="Consulta privada; este histórico não altera contratos nem saldos.")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Portfolio(bot))
