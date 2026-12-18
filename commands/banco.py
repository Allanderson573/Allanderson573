from __future__ import annotations

import os

import discord
from discord import app_commands
from discord.ext import commands

from presentation import embed_color
from config import env_int
from database import (
    balances, move, transfer, loan, pay_loan, history, adjust,
    pending_loans, decide_loan, loan_status as fetch_loan_status, parse_amount, fmt, GALEAO, audit_history, economy_report,
)

FEE = env_int("TRANSFER_FEE_PERCENT", 5, 0, 100)
INTEREST = env_int("LOAN_INTEREST_PERCENT", 10, 0, 100)
AUTO_LOAN_LIMIT = env_int("AUTO_LOAN_LIMIT_GALLEONS", 500, 1, 100000) * GALEAO


def configured_owner_id() -> int:
    try:
        return int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        return 0


def bank_admin(interaction: discord.Interaction) -> bool:
    owner_id = configured_owner_id()
    return bool(owner_id and interaction.user.id == owner_id)


class Banco(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="balance", description="Veja seu saldo no Banco de Gringotes.")
    async def saldo(self, interaction: discord.Interaction):
        bank, wallet = await balances(interaction.user.id)
        embed = discord.Embed(
            title="🏦 Câmara de Contas de Gringotes",
            description="Seu patrimônio está protegido nos registros da contabilidade central.",
            color=embed_color("BALANCE_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Cofre bancário", value=f"**{fmt(bank)}**", inline=False)
        embed.add_field(name="Carteira", value=f"**{fmt(wallet)}**", inline=False)
        embed.set_footer(text="Economia global • Valores apresentados em Galeões, Sicles e Nuques")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="deposit", description="Deposite Galeões da carteira no banco.")
    async def depositar(self, interaction: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            await move(interaction.user.id, amount, "wallet", "bank", "deposito", str(interaction.id))
            await interaction.response.send_message(
                f"🏦 **Depósito confirmado.** {fmt(amount)} foram guardados em seu cofre.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="withdraw", description="Retire Galeões do banco para sua carteira.")
    async def sacar(self, interaction: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            await move(interaction.user.id, amount, "bank", "wallet", "saque", str(interaction.id))
            await interaction.response.send_message(
                f"🔐 **Saque autorizado.** {fmt(amount)} foram transferidos para sua carteira.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="transfer", description="Envie Galeões para outro bruxo.")
    async def transferir(
        self, interaction: discord.Interaction, recipient: discord.User, amount: str
    ):
        if recipient.bot:
            await interaction.response.send_message("Contas de criaturas automatizadas não recebem transferências.", ephemeral=True)
            return
        try:
            amount = parse_amount(amount)
            fee = await transfer(interaction.user.id, recipient.id, amount, FEE, str(interaction.id))
            embed = discord.Embed(
                title="✨ Transferência concluída",
                description=f"Os cofres registraram o envio para {recipient.mention}.",
                color=embed_color("TRANSFER_PANEL_COLOR", discord.Color.gold()),
            )
            embed.add_field(name="Valor enviado", value=fmt(amount), inline=True)
            embed.add_field(name=f"Taxa ({FEE}%)", value=fmt(fee), inline=True)
            embed.add_field(name="Débito total", value=f"**{fmt(amount + fee)}**", inline=False)
            await interaction.response.send_message(embed=embed, ephemeral=True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="loan", description="Solicite crédito; valores altos exigem aprovação do proprietário.")
    async def emprestimo(self, interaction: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            result = await loan(interaction.user.id, amount, INTEREST, AUTO_LOAN_LIMIT, str(interaction.id))
            if result["status"] == "pending":
                await interaction.response.send_message(
                    f"📜 **Solicitação registrada sob o número #{result['id']}.** "
                    f"O valor de {fmt(result['principal'])} excede o limite de aprovação automática. "
                    "A quantia ainda não foi creditada; aguarde a análise da direção de Gringotes.",
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
                    f"💰 **Crédito aprovado automaticamente.** {fmt(result['principal'])} foram "
                    f"depositados em sua carteira. Juros únicos de {INTEREST}%: "
                    f"total devido de **{fmt(result['due'])}**.",
                    ephemeral=True,
                )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="repayloan", description="Pague total ou parcialmente seu empréstimo.")
    async def pagar_emprestimo(self, interaction: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            remaining = await pay_loan(interaction.user.id, amount, str(interaction.id))
            await interaction.response.send_message(
                f"🪙 **Pagamento registrado.** Saldo restante da dívida: **{fmt(remaining)}**.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="loanstatus", description="Consulte sua dívida ou solicitação de empréstimo atual.")
    async def loanstatus(self, interaction: discord.Interaction):
        row = await fetch_loan_status(interaction.user.id)
        if not row:
            await interaction.response.send_message(
                "📜 Você não possui empréstimo ativo nem solicitação aguardando aprovação.",
                ephemeral=True,
            )
            return
        loan_id, principal, due, status, requested_at = row
        embed = discord.Embed(
            title="📜 Registro de Crédito de Gringotes",
            description=f"Solicitação/contrato **#{loan_id}**",
            color=embed_color("LOAN_STATUS_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Situação", value="Aguardando aprovação" if status == "pending" else "Empréstimo ativo", inline=False)
        embed.add_field(name="Valor solicitado", value=fmt(principal), inline=True)
        if status == "active":
            embed.add_field(name="Saldo devedor", value=f"**{fmt(due)}**", inline=True)
            embed.add_field(name="Juros únicos", value=f"{INTEREST}%", inline=True)
        embed.add_field(name="Solicitado em", value=requested_at, inline=False)
        embed.set_footer(text="Vencimento e eventual multa ainda dependem de política financeira definida.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="statement", description="Consulte suas últimas movimentações bancárias.")
    async def extrato(self, interaction: discord.Interaction):
        rows = await history(interaction.user.id)
        if not rows:
            await interaction.response.send_message("📖 Seu livro-caixa ainda não possui movimentações.", ephemeral=True)
            return
        embed = discord.Embed(
            title="📖 Livro-caixa pessoal",
            description="As dez movimentações mais recentes registradas pela contabilidade.",
            color=embed_color("STATEMENT_PANEL_COLOR", discord.Color.blurple()),
        )
        for kind, amount, fee, note, created in rows:
            detail = f"Valor: **{fmt(amount)}**"
            if fee:
                detail += f"\nTaxa: {fmt(fee)}"
            if note:
                detail += f"\n{note[:250]}"
            embed.add_field(name=f"{kind.replace('_', ' ').title()} • {created}", value=detail, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="loanrequests", description="Proprietário: consulte empréstimos aguardando aprovação.")
    async def loanrequests(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode analisar solicitações.", ephemeral=True)
            return
        rows = await pending_loans()
        if not rows:
            await interaction.response.send_message("📜 Não há solicitações aguardando análise.", ephemeral=True)
            return
        embed = discord.Embed(title="📜 Solicitações de crédito", color=embed_color("LOAN_ADMIN_PANEL_COLOR", discord.Color.gold()))
        for loan_id, user_id, principal, due, requested_at in rows[:20]:
            embed.add_field(
                name=f"Solicitação #{loan_id} • <@{user_id}>",
                value=f"Principal: {fmt(principal)}\nTotal devido: {fmt(due)}\nRecebida: {requested_at}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _decide_loan(self, interaction: discord.Interaction, loan_id: int, approve: bool):
        if not bank_admin(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode analisar solicitações.", ephemeral=True)
            return
        try:
            user_id, principal, due = await decide_loan(interaction.user.id, loan_id, approve)
            action = "aprovada" if approve else "recusada"
            await interaction.response.send_message(
                f"📜 Solicitação **#{loan_id} {action}**. Titular: <@{user_id}>. "
                + (f"Crédito concedido: {fmt(principal)}; total devido: {fmt(due)}." if approve else "Nenhum valor foi creditado."),
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="approveloan", description="Proprietário: aprove uma solicitação de empréstimo.")
    async def approveloan(self, interaction: discord.Interaction, loanid: app_commands.Range[int, 1]):
        await self._decide_loan(interaction, loanid, True)

    @app_commands.command(name="rejectloan", description="Proprietário: recuse uma solicitação de empréstimo.")
    async def rejectloan(self, interaction: discord.Interaction, loanid: app_commands.Range[int, 1]):
        await self._decide_loan(interaction, loanid, False)

    @app_commands.command(name="adjustbalance", description="Proprietário: ajuste o saldo de uma conta.")
    @app_commands.choices(account=[
        app_commands.Choice(name="Cofre bancário", value="bank"),
        app_commands.Choice(name="Carteira", value="wallet"),
    ])
    @app_commands.choices(operation=[
        app_commands.Choice(name="Adicionar", value="add"),
        app_commands.Choice(name="Retirar", value="remove"),
    ])
    async def ajustar_saldo(
        self, interaction: discord.Interaction, target: discord.User,
        account: app_commands.Choice[str], operation: app_commands.Choice[str],
        amount: str, reason: str,
    ):
        if not bank_admin(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode ajustar saldos.", ephemeral=True)
            return
        try:
            amount = parse_amount(amount)
            delta = amount if operation.value == "add" else -amount
            await adjust(interaction.user.id, target.id, account.value, delta, reason, str(interaction.id))
            await interaction.response.send_message(
                f"🔏 Ajuste contábil concluído para {target.mention}. Motivo registrado no livro de auditoria.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)


    @app_commands.command(name="auditlog", description="Proprietário: consulte os últimos ajustes financeiros.")
    async def auditlog(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode consultar a auditoria.", ephemeral=True)
            return
        rows = await audit_history(20)
        if not rows:
            await interaction.response.send_message("📚 O livro de auditoria ainda não possui ajustes.", ephemeral=True)
            return
        embed = discord.Embed(
            title="🔏 Livro de Auditoria de Gringotes",
            description="Últimos ajustes administrativos de saldo, com responsável e justificativa.",
            color=embed_color("AUDIT_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for admin_id, target_id, account, delta, reason, created in rows:
            direction = "Crédito" if delta > 0 else "Débito"
            embed.add_field(
                name=f"{direction} • {created}",
                value=f"Responsável: <@{admin_id}>\nTitular: <@{target_id}>\nConta: {account}\n"
                      f"Variação: **{fmt(delta)}**\nMotivo: {reason[:180]}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="economyreport", description="Proprietário: consulte o relatório da economia global.")
    async def economyreport(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode consultar este relatório.", ephemeral=True)
            return
        report = await economy_report()
        embed = discord.Embed(
            title="📊 Relatório da Economia Global",
            description="Consolidação dos cofres, carteiras, dívidas e taxas registradas.",
            color=embed_color("ECONOMY_PANEL_COLOR", discord.Color.dark_gold()),
        )
        embed.add_field(name="Contas cadastradas", value=str(report["accounts"]), inline=True)
        embed.add_field(name="Empréstimos ativos", value=str(report["active_loans"]), inline=True)
        embed.add_field(name="Moeda nos bancos", value=fmt(report["bank_total"]), inline=False)
        embed.add_field(name="Moeda nas carteiras", value=fmt(report["wallet_total"]), inline=False)
        embed.add_field(name="Oferta monetária", value=f"**{fmt(report['money_supply'])}**", inline=False)
        embed.add_field(name="Dívida em aberto", value=fmt(report["outstanding_debt"]), inline=True)
        embed.add_field(name="Taxas de transferência acumuladas", value=fmt(report["transfer_fees"]), inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Banco(bot))
