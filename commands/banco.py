import os
import discord
from discord import app_commands
from discord.ext import commands

from database import (
    balances, move, transfer, loan, pay_loan, history, adjust,
    parse_amount, fmt
)
from savings import savings_balance, deposit_savings, withdraw_savings

FEE = int(os.getenv("TRANSFER_FEE_PERCENT", "5"))
INTEREST = int(os.getenv("LOAN_INTEREST_PERCENT", "10"))
ADMIN_ROLE = os.getenv("ADMIN_ROLE_ID")


def bank_admin(i):
    if not i.guild:
        return False
    if i.user.guild_permissions.administrator:
        return True
    return bool(
        ADMIN_ROLE
        and isinstance(i.user, discord.Member)
        and any(r.id == int(ADMIN_ROLE) for r in i.user.roles)
    )


class Banco(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="saldo", description="Consulte seu patrimônio bancário em Gringotes.")
    async def saldo(self, i: discord.Interaction):
        bank, wallet = await balances(i.user.id)
        savings = await savings_balance(i.user.id)
        await i.response.send_message(
            f"🏦 **Conta bancária:** {fmt(bank)}\n"
            f"👛 **Carteira:** {fmt(wallet)}\n"
            f"✨ **Poupança:** {fmt(savings)}",
            ephemeral=True
        )

    @app_commands.command(name="depositar", description="Deposite Galeões da carteira na conta bancária.")
    async def depositar(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            await move(i.user.id, amount, "wallet", "bank", "deposito")
            await i.response.send_message(
                f"Os duendes confirmam o depósito de **{fmt(amount)}**. Não foi cobrada tarifa.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="sacar", description="Retire Galeões da conta bancária para sua carteira.")
    async def sacar(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            await move(i.user.id, amount, "bank", "wallet", "saque")
            await i.response.send_message(
                f"Saque de **{fmt(amount)}** concluído. Não foi cobrada tarifa.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="transferir", description="Envie Galeões a outro cliente de Gringotes.")
    async def transferir(self, i: discord.Interaction, destinatario: discord.Member, valor: str):
        try:
            amount = parse_amount(valor)
            fee = await transfer(i.user.id, destinatario.id, amount, FEE)
            await i.response.send_message(
                f"Transferência concluída para {destinatario.mention}.\n"
                f"Valor enviado: **{fmt(amount)}**\n"
                f"Tarifa de Gringotes (5%): **{fmt(fee)}**",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="poupanca", description="Consulte seu saldo e as condições da poupança.")
    async def poupanca(self, i: discord.Interaction):
        balance = await savings_balance(i.user.id)
        await i.response.send_message(
            f"✨ **Poupança de Gringotes**\n"
            f"Saldo reservado: **{fmt(balance)}**\n"
            f"Rendimento previsto: **1% ao mês**, sujeito à disponibilidade da Tesouraria.\n"
            "Depósitos e resgates são gratuitos.",
            ephemeral=True
        )

    @app_commands.command(name="depositar_poupanca", description="Transfira Galeões da conta bancária para a poupança.")
    async def depositar_poupanca(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            balance = await deposit_savings(i.user.id, amount)
            await i.response.send_message(
                f"Depósito de **{fmt(amount)}** efetuado.\n"
                f"Novo saldo da poupança: **{fmt(balance)}**.\n"
                "Nenhuma tarifa foi cobrada.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="resgatar_poupanca", description="Transfira Galeões da poupança para sua conta bancária.")
    async def resgatar_poupanca(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            balance = await withdraw_savings(i.user.id, amount)
            await i.response.send_message(
                f"Resgate de **{fmt(amount)}** concluído.\n"
                f"Saldo restante na poupança: **{fmt(balance)}**.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="emprestimo", description="Solicite crédito sujeito às regras do Departamento de Crédito.")
    async def emprestimo(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            due = await loan(i.user.id, amount, INTEREST)
            await i.response.send_message(
                f"Crédito de **{fmt(amount)}** liberado na carteira.\n"
                f"Total contratado com juros únicos de {INTEREST}%: **{fmt(due)}**.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="pagar_emprestimo", description="Pague uma parcela ou quite seu empréstimo.")
    async def pagar_emprestimo(self, i: discord.Interaction, valor: str):
        try:
            amount = parse_amount(valor)
            remaining = await pay_loan(i.user.id, amount)
            await i.response.send_message(
                f"Pagamento recebido pelos duendes. Saldo restante da dívida: **{fmt(remaining)}**.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="extrato", description="Consulte suas últimas movimentações bancárias.")
    async def extrato(self, i: discord.Interaction):
        rows = await history(i.user.id)
        if not rows:
            await i.response.send_message("Ainda não há movimentações registradas.", ephemeral=True)
            return
        lines = [f"**{kind}**: {fmt(amount)} | tarifa {fmt(fee)} | {note} | {date}"
                 for kind, amount, fee, note, date in rows]
        await i.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="ajustar_saldo", description="Diretoria: registre um ajuste administrativo.")
    async def ajustar_saldo(
        self, i: discord.Interaction, usuario: discord.Member,
        conta: str, operacao: str, valor: str, motivo: str
    ):
        if not bank_admin(i):
            await i.response.send_message("Esta operação é reservada à Diretoria autorizada.", ephemeral=True)
            return
        try:
            account = conta.lower()
            operation = operacao.lower()
            if account not in ("bank", "wallet") or operation not in ("adicionar", "retirar"):
                raise ValueError("Conta: bank ou wallet. Operação: adicionar ou retirar.")
            amount = parse_amount(valor)
            await adjust(
                i.user.id, usuario.id, account,
                amount if operation == "adicionar" else -amount, motivo
            )
            await i.response.send_message(
                f"Ajuste registrado para {usuario.mention}. Consulte a auditoria para os detalhes.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Banco(bot))
