from __future__ import annotations

import os

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, fmt
from presentation import embed_color, reset_global_color, set_global_color


def owner_id() -> int:
    try:
        return int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        return 0


def is_owner(interaction: discord.Interaction) -> bool:
    configured = owner_id()
    return bool(configured and interaction.user.id == configured)


async def admin_snapshot() -> dict:
    """Read a consistent, read-only overview of the global Gringotts economy."""
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN")
        cur = await db.execute(
            "SELECT COUNT(*),COALESCE(SUM(bank),0),COALESCE(SUM(wallet),0) FROM accounts"
        )
        accounts, bank_total, wallet_total = await cur.fetchone()

        cur = await db.execute(
            "SELECT "
            "SUM(CASE WHEN status='active' THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END),"
            "COALESCE(SUM(CASE WHEN status='active' THEN due ELSE 0 END),0) "
            "FROM loans"
        )
        active_loans, pending_loans, active_debt = await cur.fetchone()

        cur = await db.execute(
            "SELECT COUNT(*) FROM market_listings WHERE status='active'"
        )
        active_listings = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT "
            "SUM(CASE WHEN status='open' THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='answered' THEN 1 ELSE 0 END) "
            "FROM support_requests"
        )
        open_requests, answered_requests = await cur.fetchone()

        cur = await db.execute(
            "SELECT COUNT(*),COALESCE(SUM(stock),0) FROM shop_catalog WHERE active=1"
        )
        active_products, official_stock = await cur.fetchone()

        cur = await db.execute("SELECT COUNT(*) FROM transactions")
        transaction_count = (await cur.fetchone())[0]

        cur = await db.execute(
            "SELECT SUM(CASE WHEN status IN ('open','investigating') THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='resolved' THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='dismissed' THEN 1 ELSE 0 END) FROM financial_cases"
        )
        open_cases, resolved_cases, dismissed_cases = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*),COALESCE(AVG(score),0) FROM reputation")
        rated_users, average_reputation = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM seasons WHERE status='active'")
        active_seasons = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM property_catalog WHERE active=1")
        available_properties = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM property_ownership")
        owned_properties = (await cur.fetchone())[0]
        cur = await db.execute(
            "SELECT SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='active' THEN 1 ELSE 0 END),"
            "SUM(CASE WHEN status='disputed' THEN 1 ELSE 0 END) FROM contracts"
        )
        pending_contracts, active_contracts, disputed_contracts = await cur.fetchone()
        cur = await db.execute("SELECT COUNT(*) FROM case_appeals WHERE status='pending'")
        pending_appeals = (await cur.fetchone())[0]
        cur = await db.execute("SELECT balance FROM insurance_fund WHERE id=1")
        insurance_reserve = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM insurance_plans WHERE active=1")
        insurance_plans = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM insurance_claims WHERE status='pending'")
        pending_claims = (await cur.fetchone())[0]
        await db.commit()

    return {
        "accounts": accounts,
        "bank_total": bank_total,
        "wallet_total": wallet_total,
        "active_loans": active_loans or 0,
        "pending_loans": pending_loans or 0,
        "active_debt": active_debt,
        "active_listings": active_listings,
        "open_requests": open_requests or 0,
        "answered_requests": answered_requests or 0,
        "active_products": active_products,
        "official_stock": official_stock,
        "transaction_count": transaction_count,
        "open_cases": open_cases or 0,
        "resolved_cases": resolved_cases or 0,
        "dismissed_cases": dismissed_cases or 0,
        "rated_users": rated_users,
        "average_reputation": round(average_reputation, 1),
        "active_seasons": active_seasons,
        "available_properties": available_properties,
        "owned_properties": owned_properties,
        "pending_contracts": pending_contracts or 0,
        "active_contracts": active_contracts or 0,
        "disputed_contracts": disputed_contracts or 0,
        "pending_appeals": pending_appeals,
        "insurance_reserve": insurance_reserve,
        "insurance_plans": insurance_plans,
        "pending_claims": pending_claims,
    }


class Administration(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="adminpanel", description="Proprietário: abra o painel global de administração de Gringotes.")
    async def adminpanel(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message(
                "Acesso restrito ao proprietário global de Gringotes.",
                ephemeral=True,
            )
            return

        snapshot = await admin_snapshot()
        embed = discord.Embed(
            title="🏛️ Câmara Central de Administração",
            description="Visão consolidada da economia global e dos serviços de Gringotes.",
            color=embed_color("ADMIN_PANEL_COLOR", discord.Color.dark_gold()),
        )
        embed.add_field(
            name="Economia global",
            value=(
                f"> Titulares: **{snapshot['accounts']:,}**\n"
                f"> Cofres bancários: **{fmt(snapshot['bank_total'])}**\n"
                f"> Carteiras: **{fmt(snapshot['wallet_total'])}**\n"
                f"> Movimentações registradas: **{snapshot['transaction_count']:,}**"
            ),
            inline=False,
        )
        embed.add_field(
            name="Crédito e empréstimos",
            value=(
                f"> Empréstimos ativos: **{snapshot['active_loans']}**\n"
                f"> Solicitações pendentes: **{snapshot['pending_loans']}**\n"
                f"> Dívida ativa: **{fmt(snapshot['active_debt'])}**"
            ),
            inline=True,
        )
        embed.add_field(
            name="Comércio mágico",
            value=(
                f"> Anúncios entre jogadores: **{snapshot['active_listings']}**\n"
                f"> Produtos oficiais: **{snapshot['active_products']}**\n"
                f"> Unidades em estoque: **{snapshot['official_stock']}**"
            ),
            inline=True,
        )
        embed.add_field(
            name="Investigação e reputação",
            value=(
                f"> Casos em aberto/análise: **{snapshot['open_cases']}**\n"
                f"> Casos resolvidos: **{snapshot['resolved_cases']}**\n"
                f"> Casos arquivados: **{snapshot['dismissed_cases']}**\n"
                f"> Titulares avaliados: **{snapshot['rated_users']}** · média **{snapshot['average_reputation']}/100**\n"
                f"> Temporadas ativas: **{snapshot['active_seasons']}**\n"
                f"> Imóveis no catálogo: **{snapshot['available_properties']}**\n"
                f"> Escrituras registradas: **{snapshot['owned_properties']}**\n"
                f"> Contratos pendentes/ativos: **{snapshot['pending_contracts']} / {snapshot['active_contracts']}**\n"
                f"> Contratos em disputa: **{snapshot['disputed_contracts']}**\n"
                f"> Recursos pendentes: **{snapshot['pending_appeals']}**\\n"
                f"> Planos de seguro ativos: **{snapshot['insurance_plans']}**\\n"
                f"> Sinistros pendentes: **{snapshot['pending_claims']}**\\n"
                f"> Reserva da seguradora: **{fmt(snapshot['insurance_reserve'])}**"
            ),
            inline=False,
        )
        embed.add_field(
            name="Atendimento",
            value=(
                f"> Aguardando resposta: **{snapshot['open_requests']}**\n"
                f"> Respondidas: **{snapshot['answered_requests']}**"
            ),
            inline=True,
        )
        embed.set_footer(text="Painel privado • Dados globais • Valores contabilizados em Nuques")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="setbotcolor", description="Proprietário: defina uma cor única para todos os painéis de Gringotes.")
    async def setbotcolor(self, interaction: discord.Interaction, color: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode alterar a identidade visual.", ephemeral=True)
            return
        try:
            selected = await set_global_color(interaction.user.id, color)
            await interaction.response.send_message(
                f"Identidade visual atualizada. Todos os painéis usarão **{selected}**.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="resetbotcolor", description="Proprietário: restaure as cores padrão configuradas para cada painel.")
    async def resetbotcolor(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode alterar a identidade visual.", ephemeral=True)
            return
        await reset_global_color(interaction.user.id)
        await interaction.response.send_message(
            "As cores globais foram removidas. Cada painel voltou à sua cor padrão configurada.",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Administration(bot))
