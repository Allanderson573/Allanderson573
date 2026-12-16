import os
import discord
from discord import app_commands
from discord.ext import commands

from database import (
    balances, move, transfer, loan, pay_loan, history, adjust,
    parse_amount, fmt
)
from savings import savings_balance, deposit_savings, withdraw_savings
from credit import request_credit, pay_credit, credit_limit, credit_statement, pending_credit, decide_credit, treasury_balance, fund_treasury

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

    @app_commands.command(name="emprestimo", description="Solicite crédito ao Departamento de Crédito.")
    async def emprestimo(self, i: discord.Interaction, valor: str, parcelas: app_commands.Range[int,1,3] = 3):
        try:
            r=await request_credit(i.user.id,parse_amount(valor),parcelas)
            if r["status"]=="active":
                msg=f"📜 **Contrato nº {r['id']} aprovado automaticamente.**\nLiberado: {fmt(r['principal'])}\nTotal com juros únicos de 10%: {fmt(r['total'])}\nParcelas: {r['parts']}. Consulte /meu_credito."
            else:
                msg=f"📜 Pedido nº **{r['id']}** encaminhado à Diretoria-Geral. Nenhum valor foi liberado. Valor: {fmt(r['principal'])}."
            await i.response.send_message(msg,ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="meu_credito", description="Consulte contratos, parcelas e vencimentos.")
    async def meu_credito(self,i:discord.Interaction):
        rows=await credit_statement(i.user.id)
        if not rows:
            await i.response.send_message("Não há contratos registrados em seu nome.",ephemeral=True); return
        lines=[]; seen=set()
        for cid,principal,total,remaining,status,no,amount,paid,fine,due,status_i in rows:
            if cid not in seen:
                lines.append(f"**Contrato #{cid}** — {status} | contratado {fmt(total)} | restante {fmt(remaining)}"); seen.add(cid)
            if no is not None: lines.append(f"Parcela {no}: {fmt(amount+fine)} | pago {fmt(paid)} | vence {due[:10]} | {status_i}")
        await i.response.send_message("\n".join(lines),ephemeral=True)

    @app_commands.command(name="pagar_emprestimo", description="Pague parcelas ou quite seu contrato.")
    async def pagar_emprestimo(self,i:discord.Interaction,valor:str):
        try:
            rem=await pay_credit(i.user.id,parse_amount(valor))
            await i.response.send_message(f"Pagamento registrado. Saldo devedor: **{fmt(rem)}**.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="limite_credito", description="Consulte seu limite estimado.")
    async def limite_credito(self,i:discord.Interaction):
        await i.response.send_message(f"Seu limite calculado pelo histórico é **{fmt(await credit_limit(i.user.id))}**. Aprovação automática limitada a 50 Galeões.",ephemeral=True)

    @app_commands.command(name="pedidos_credito", description="Diretoria-Geral: veja pedidos pendentes.")
    async def pedidos_credito(self,i:discord.Interaction):
        if not i.guild or i.user.id!=i.guild.owner_id:
            await i.response.send_message("Acesso exclusivo do Diretor-Geral.",ephemeral=True); return
        rows=await pending_credit()
        msg="\n".join([f"#{cid} — <@{uid}> — {fmt(principal)} — total {fmt(total)} — {parts} parcela(s)" for cid,uid,principal,total,parts,date in rows])
        await i.response.send_message(msg or "Não há pedidos pendentes.",ephemeral=True)

    @app_commands.command(name="decidir_credito", description="Diretor-Geral: aprove ou recuse um pedido.")
    async def decidir_credito(self,i:discord.Interaction,contrato:int,decisao:str):
        if not i.guild or i.user.id!=i.guild.owner_id:
            await i.response.send_message("Decisão exclusiva do Diretor-Geral.",ephemeral=True); return
        try:
            if decisao.lower() not in ("aprovar","recusar"): raise ValueError("Use aprovar ou recusar.")
            result=await decide_credit(contrato,i.user.id,decisao.lower()=="aprovar")
            await i.response.send_message("Pedido aprovado e crédito liberado." if result["approved"] else "Pedido recusado; nenhum valor foi liberado.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="tesouraria", description="Diretor-Geral: consulte a reserva.")
    async def tesouraria(self,i:discord.Interaction):
        if not i.guild or i.user.id!=i.guild.owner_id:
            await i.response.send_message("Acesso exclusivo do Diretor-Geral.",ephemeral=True); return
        await i.response.send_message(f"Reserva da Tesouraria: **{fmt(await treasury_balance())}**.",ephemeral=True)

    @app_commands.command(name="capitalizar_tesouraria", description="Diretor-Geral: transfira saldo próprio à reserva.")
    async def capitalizar_tesouraria(self,i:discord.Interaction,valor:str):
        if not i.guild or i.user.id!=i.guild.owner_id:
            await i.response.send_message("Aporte exclusivo do Diretor-Geral.",ephemeral=True); return
        try:
            await fund_treasury(i.user.id,parse_amount(valor))
            await i.response.send_message(f"Aporte realizado. Reserva: **{fmt(await treasury_balance())}**.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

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
