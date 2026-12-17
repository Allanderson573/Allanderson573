import os
import discord
from discord import app_commands
from discord.ext import commands
from database import balances,move,transfer,loan,pay_loan,history,adjust,parse_amount,fmt

FEE=int(os.getenv("TRANSFER_FEE_PERCENT","5"))
INTEREST=int(os.getenv("LOAN_INTEREST_PERCENT","10"))
ADMIN_ROLE=os.getenv("ADMIN_ROLE_ID")

def bank_admin(i):
    # Economia global: administrador de servidor não recebe poder financeiro automaticamente.
    # Ajustes financeiros ficam restritos ao proprietário configurado por ID.
    owner_id = int(os.getenv("BOT_OWNER_ID", "0") or 0)
    return bool(owner_id and i.user.id == owner_id)

class Banco(commands.Cog):
    def __init__(self,bot): self.bot=bot

    @app_commands.command(name="balance",description="Veja seu saldo no Banco de Gringotes.")
    async def saldo(self,i:discord.Interaction):
        bank,wallet=await balances(i.user.id)
        await i.response.send_message(f"🏦 Banco: {fmt(bank)}\n👛 Carteira: {fmt(wallet)}",ephemeral=True)

    @app_commands.command(name="deposit",description="Deposite da carteira no banco.")
    async def depositar(self,i:discord.Interaction,valor:str):
        try:
            a=parse_amount(valor); await move(i.user.id,a,"wallet","bank","deposito")
            await i.response.send_message(f"Depósito realizado: {fmt(a)}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

    @app_commands.command(name="withdraw",description="Saque do banco para a carteira.")
    async def sacar(self,i:discord.Interaction,valor:str):
        try:
            a=parse_amount(valor); await move(i.user.id,a,"bank","wallet","saque")
            await i.response.send_message(f"Saque realizado: {fmt(a)}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

    @app_commands.command(name="transfer",description="Envie dinheiro para outro bruxo.")
    async def transferir(self,i:discord.Interaction,destinatario:discord.Member,valor:str):
        try:
            a=parse_amount(valor); fee=await transfer(i.user.id,destinatario.id,a,FEE)
            await i.response.send_message(f"Enviado para {destinatario.mention}: {fmt(a)}. Taxa: {fmt(fee)}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

    @app_commands.command(name="loan",description="Solicite um empréstimo.")
    async def emprestimo(self,i:discord.Interaction,valor:str):
        try:
            a=parse_amount(valor); due=await loan(i.user.id,a,INTEREST)
            await i.response.send_message(f"Crédito de {fmt(a)} na carteira. Total com juros ({INTEREST}%): {fmt(due)}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

    @app_commands.command(name="repayloan",description="Pague seu empréstimo com a carteira.")
    async def pagar_emprestimo(self,i:discord.Interaction,valor:str):
        try:
            a=parse_amount(valor); rem=await pay_loan(i.user.id,a)
            await i.response.send_message(f"Pagamento recebido. Restante: {fmt(rem)}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

    @app_commands.command(name="statement",description="Veja suas últimas movimentações.")
    async def extrato(self,i:discord.Interaction):
        rows=await history(i.user.id)
        if not rows:
            await i.response.send_message("Nenhuma movimentação.",ephemeral=True); return
        lines=[f"{k}: {fmt(a)} | taxa {fmt(f)} | {n} | {d}" for k,a,f,n,d in rows]
        await i.response.send_message("\n".join(lines),ephemeral=True)

    @app_commands.command(name="adjustbalance",description="Admin: ajuste o saldo de um bruxo.")
    async def ajustar_saldo(self,i:discord.Interaction,usuario:discord.Member,conta:str,operacao:str,valor:str,motivo:str):
        if not bank_admin(i):
            await i.response.send_message("Sem permissão.",ephemeral=True); return
        try:
            account=conta.lower(); op=operacao.lower()
            if account not in ("bank","wallet") or op not in ("adicionar","retirar"):
                raise ValueError("Conta: bank ou wallet. Operação: adicionar ou retirar.")
            a=parse_amount(valor); await adjust(i.user.id,usuario.id,account,a if op=="adicionar" else -a,motivo)
            await i.response.send_message(f"Ajuste concluído para {usuario.mention}.")
        except ValueError as e: await i.response.send_message(str(e),ephemeral=True)

async def setup(bot):
    await bot.add_cog(Banco(bot))
