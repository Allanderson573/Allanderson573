import os
import discord
from discord import app_commands
from discord.ext import commands

from database import (
    balances, move, transfer, history, adjust,
    parse_amount, fmt, set_module_enabled, set_emergency_stop, get_bank_controls, ledger_integrity
)
from savings import savings_balance, deposit_savings, withdraw_savings
from credit import request_credit, pay_credit, credit_limit, credit_statement, pending_credit, decide_credit, treasury_balance, fund_treasury
from shop import list_shop, buy_item, get_inventory
from market import list_listings, create_listing, buy_listing, cancel_listing
from properties import list_properties, buy_property, my_properties
from rankings import get_net_worth, get_richest
from progression import get_progress
from auctions import create_auction, list_auctions, place_bid, settle_auction
from quests import daily_quests, claim_quest
from helpdesk import CATEGORIES, open_ticket, my_tickets, pending_tickets, get_ticket, answer_ticket, close_ticket
from adminpanel import admin_overview
from prophet import daily_bulletin
from monitoring import database_health
from events import create_event, list_events, join_event, leave_event, close_event
from reputation import review_trade, get_reputation
from taxes import OPERATIONS, configure_tax, tax_status
from cards import issue_card, card_details, set_card_locked, set_card_limit, pay_with_card
from insurance import configure_insurance, insurance_settings, buy_policy, my_policies, file_claim, pending_claims, decide_claim

FEE = int(os.getenv("TRANSFER_FEE_PERCENT", "5"))


def bank_admin(i):
    # A Diretoria-Geral é global e não depende de ser proprietária de cada servidor.
    director_id = os.getenv("DIRECTOR_USER_ID", "").strip()
    return bool(director_id.isdigit() and i.user.id == int(director_id))


class Banco(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="balance", description="Consulte seu patrimônio bancário em Gringotes.")
    async def saldo(self, i: discord.Interaction):
        bank, wallet = await balances(i.user.id)
        savings = await savings_balance(i.user.id)
        net_worth = await get_net_worth(i.user.id)
        await i.response.send_message(
            "🏦 **BANCO DE GRINGOTES — POSIÇÃO PATRIMONIAL**\n"
            "Os registros dos duendes apresentam a seguinte posição de sua conta:\n\n"
            f"> **Conta bancária:** {fmt(bank)}\n"
            f"> **Carteira:** {fmt(wallet)}\n"
            f"> **Poupança:** {fmt(savings)}\n"
            f"> **Patrimônio bruto registrado:** {fmt(net_worth)}\n\n"
            "O patrimônio bruto também considera os saldos dos cofres e o valor de aquisição "
            "das propriedades registradas. Dívidas e contratos de crédito são consultados em /mycredit. "
            "Esta consulta não movimenta valores.",
            ephemeral=True
        )

    @app_commands.command(name="deposit", description="Deposite Galeões da carteira na conta bancária.")
    async def depositar(self, i: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            await move(i.user.id, amount, "wallet", "bank", "deposito", idempotency_key=str(i.id), guild_id=i.guild_id)
            await i.response.send_message(
                f"Os duendes confirmam o depósito de **{fmt(amount)}**. Não foi cobrada tarifa.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="withdraw", description="Retire Galeões da conta bancária para sua carteira.")
    async def sacar(self, i: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            await move(i.user.id, amount, "bank", "wallet", "saque", idempotency_key=str(i.id), guild_id=i.guild_id)
            await i.response.send_message(
                f"Saque de **{fmt(amount)}** concluído. Não foi cobrada tarifa.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="transfer", description="Envie Galeões a qualquer cliente global de Gringotes.")
    async def transferir(self, i: discord.Interaction, recipientid: str, amount: str):
        try:
            raw_id = recipientid.strip().replace("<@", "").replace(">", "").replace("!", "")
            if not raw_id.isdigit():
                raise ValueError("Informe o ID Discord do destinatário ou mencione o usuário.")
            recipient = await self.bot.fetch_user(int(raw_id))
            if recipient.bot:
                raise ValueError("Contas de bots não podem receber transferências.")
            amount = parse_amount(amount)
            fee = await transfer(i.user.id, recipient.id, amount, FEE, idempotency_key=str(i.id), guild_id=i.guild_id)
            await i.response.send_message(
                f"**🏦 BANCO DE GRINGOTES — COMPROVANTE DE TRANSFERÊNCIA**\n"
                f"Os duendes confirmam que a ordem foi registrada no livro-razão global.\n\n"
                f"> **Titular:** {i.user.mention}\n"
                f"> **Beneficiário:** {recipient.mention}\n"
                f"> **Valor enviado:** {fmt(amount)}\n"
                f"> **Tarifa bancária:** {fmt(fee)}\n"
                f"> **Total debitado:** {fmt(amount + fee)}\n"
                f"> **Estado:** Concluída",
                ephemeral=True
            )
        except discord.NotFound:
            await i.response.send_message("Não foi possível localizar esse usuário no Discord. Confira o ID informado.", ephemeral=True)
        except (ValueError, discord.HTTPException) as e:
            await i.response.send_message(str(e) or "Não foi possível validar o destinatário.", ephemeral=True)

    @app_commands.command(name="savings", description="Consulte seu saldo e as condições da poupança.")
    async def poupanca(self, i: discord.Interaction):
        balance = await savings_balance(i.user.id)
        await i.response.send_message(
            f"✨ **Poupança de Gringotes**\n"
            f"Saldo reservado: **{fmt(balance)}**\n"
            f"Rendimento previsto: **1% ao mês**, sujeito à disponibilidade da Tesouraria.\n"
            "Depósitos e resgates são gratuitos.",
            ephemeral=True
        )

    @app_commands.command(name="savingsdeposit", description="Transfira Galeões da conta bancária para a poupança.")
    async def depositar_poupanca(self, i: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            balance = await deposit_savings(i.user.id, amount, guild_id=i.guild_id, idempotency_key=str(i.id))
            await i.response.send_message(
                f"Depósito de **{fmt(amount)}** efetuado.\n"
                f"Novo saldo da poupança: **{fmt(balance)}**.\n"
                "Nenhuma tarifa foi cobrada.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="savingswithdraw", description="Transfira Galeões da poupança para sua conta bancária.")
    async def resgatar_poupanca(self, i: discord.Interaction, amount: str):
        try:
            amount = parse_amount(amount)
            balance = await withdraw_savings(i.user.id, amount, guild_id=i.guild_id, idempotency_key=str(i.id))
            await i.response.send_message(
                f"Resgate de **{fmt(amount)}** concluído.\n"
                f"Saldo restante na poupança: **{fmt(balance)}**.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)

    @app_commands.command(name="loan", description="Solicite crédito ao Departamento de Crédito.")
    async def emprestimo(self, i: discord.Interaction, amount: str, installments: app_commands.Range[int,1,3] = 3):
        try:
            r=await request_credit(i.user.id,parse_amount(amount),installments,guild_id=i.guild_id)
            if r["status"]=="active":
                msg=f"📜 **Contrato nº {r['id']} aprovado automaticamente.**\nLiberado: {fmt(r['principal'])}\nTotal com juros únicos de 10%: {fmt(r['total'])}\nParcelas: {r['parts']}. Consulte /mycredit."
            else:
                msg=f"📜 Pedido nº **{r['id']}** encaminhado à Diretoria-Geral. Nenhum valor foi liberado. Valor: {fmt(r['principal'])}."
            await i.response.send_message(msg,ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="mycredit", description="Consulte contratos, parcelas e vencimentos.")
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

    @app_commands.command(name="payloan", description="Pague parcelas ou quite seu contrato.")
    async def pagar_emprestimo(self,i:discord.Interaction,amount:str):
        try:
            rem=await pay_credit(i.user.id,parse_amount(amount),guild_id=i.guild_id,idempotency_key=str(i.id))
            await i.response.send_message(f"Pagamento registrado. Saldo devedor: **{fmt(rem)}**.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="creditlimit", description="Consulte seu limite estimado.")
    async def limite_credito(self,i:discord.Interaction):
        await i.response.send_message(f"Seu limite calculado pelo histórico é **{fmt(await credit_limit(i.user.id))}**. Aprovação automática limitada a 50 Galeões.",ephemeral=True)

    @app_commands.command(name="pendingloans", description="Diretoria-Geral: veja pedidos pendentes.")
    async def pedidos_credito(self,i:discord.Interaction):
        if not bank_admin(i):
            await i.response.send_message("Acesso exclusivo do Diretor-Geral.",ephemeral=True); return
        rows=await pending_credit()
        msg="\n".join([f"#{cid} — <@{uid}> — {fmt(principal)} — total {fmt(total)} — {parts} parcela(s)" for cid,uid,principal,total,parts,date in rows])
        await i.response.send_message(msg or "Não há pedidos pendentes.",ephemeral=True)

    @app_commands.command(name="decideloan", description="Diretor-Geral: aprove ou recuse um pedido.")
    async def decidir_credito(self,i:discord.Interaction,contractid:int,decision:str):
        if not bank_admin(i):
            await i.response.send_message("Decisão exclusiva do Diretor-Geral.",ephemeral=True); return
        try:
            if decision.lower() not in ("approve","reject"): raise ValueError("Use approve or reject.")
            result=await decide_credit(contractid,i.user.id,decision.lower()=="approve",guild_id=i.guild_id)
            await i.response.send_message("Pedido aprovado e crédito liberado." if result["approved"] else "Pedido recusado; nenhum valor foi liberado.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="treasury", description="Diretor-Geral: consulte a reserva.")
    async def tesouraria(self,i:discord.Interaction):
        if not bank_admin(i):
            await i.response.send_message("Acesso exclusivo do Diretor-Geral.",ephemeral=True); return
        await i.response.send_message(f"Reserva da Tesouraria: **{fmt(await treasury_balance())}**.",ephemeral=True)

    @app_commands.command(name="fundtreasury", description="Diretor-Geral: transfira saldo próprio à reserva.")
    async def capitalizar_tesouraria(self,i:discord.Interaction,amount:str):
        if not bank_admin(i):
            await i.response.send_message("Aporte exclusivo do Diretor-Geral.",ephemeral=True); return
        try:
            await fund_treasury(i.user.id,parse_amount(amount))
            await i.response.send_message(f"Aporte realizado. Reserva: **{fmt(await treasury_balance())}**.",ephemeral=True)
        except ValueError as ex: await i.response.send_message(str(ex),ephemeral=True)

    @app_commands.command(name="dailyreward", description="Resgate sua recompensa diária de Gringotes.")
    async def daily_reward_command(self, interaction: discord.Interaction):
        from economy import daily_reward
        try:
            amount=await daily_reward(interaction.user.id, guild_id=interaction.guild_id)
            await interaction.response.send_message(f"🎁 Os duendes creditam **{fmt(amount)}** à sua carteira. Volte após 24 horas.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="jobs", description="Consulte as profissões disponíveis no mundo bruxo.")
    async def jobs_command(self, interaction: discord.Interaction):
        from economy import available_jobs
        rows=await available_jobs()
        message="**Quadro de profissões de Gringotes**\n"+ "\n".join(f"**{code}** — {title}: {fmt(salary)} por expediente" for code,title,salary in rows)
        await interaction.response.send_message(message,ephemeral=True)

    @app_commands.command(name="choosejob", description="Registre sua primeira profissão.")
    @app_commands.choices(profession=[
        app_commands.Choice(name="Wandmaker",value="wandmaker"),
        app_commands.Choice(name="St. Mungo's Healer",value="healer"),
        app_commands.Choice(name="Auror",value="auror"),
        app_commands.Choice(name="Herbologist",value="herbologist"),
        app_commands.Choice(name="Magizoologist",value="magizoologist"),
        app_commands.Choice(name="Diagon Alley Shopkeeper",value="shopkeeper")
    ])
    async def choose_job_command(self, interaction: discord.Interaction, profession: app_commands.Choice[str]):
        from economy import choose_job
        try:
            job=await choose_job(interaction.user.id,profession.value)
            await interaction.response.send_message(f"📜 Seu contrato foi registrado: **{job['title']}**. Salário por expediente: **{fmt(job['salary'])}**.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="work", description="Cumpra um expediente e receba seu salário.")
    async def work_command(self, interaction: discord.Interaction):
        from economy import work_shift
        try:
            job,salary=await work_shift(interaction.user.id, guild_id=interaction.guild_id)
            await interaction.response.send_message(f"🪄 Expediente concluído como **{job['title']}**. A Tesouraria creditou **{fmt(salary)}** à sua carteira. Próximo expediente após 20 horas.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="openvault", description="Abra um cofre pessoal em Gringotes.")
    @app_commands.choices(vaulttype=[
        app_commands.Choice(name="Standard Vault",value="standard"),
        app_commands.Choice(name="Reinforced Vault",value="reinforced"),
        app_commands.Choice(name="Enchanted Vault",value="enchanted")
    ])
    async def open_vault_command(self, interaction: discord.Interaction, name: str, vaulttype: app_commands.Choice[str]):
        from vaults import open_vault
        try:
            vault_id,details=await open_vault(interaction.user.id,name,vaulttype.value)
            await interaction.response.send_message(f"🔐 O cofre **{name}** foi aberto. Registro nº **{vault_id}**. Tipo: **{details['title']}**. Proteção: {details['security']}.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="vaults", description="Consulte seus cofres e respectivos saldos.")
    async def vaults_command(self, interaction: discord.Interaction):
        from vaults import list_vaults, VAULT_TYPES
        rows=await list_vaults(interaction.user.id)
        if not rows:
            await interaction.response.send_message("Você ainda não possui cofres. Use /openvault para abrir o primeiro.",ephemeral=True); return
        lines=[f"**#{vid} — {name}** | {VAULT_TYPES[kind]['title']} | Saldo: **{fmt(balance)}**" for vid,name,kind,balance,created in rows]
        await interaction.response.send_message("**Registro de Cofres de Gringotes**\n"+"\n".join(lines),ephemeral=True)

    @app_commands.command(name="vaultdeposit", description="Deposite Galeões da conta bancária em um cofre.")
    async def vault_deposit_command(self, interaction: discord.Interaction, vaultid: int, amount: str):
        from vaults import move_to_vault
        try:
            value=parse_amount(amount); await move_to_vault(interaction.user.id,vaultid,value,guild_id=interaction.guild_id,idempotency_key=str(interaction.id))
            await interaction.response.send_message(f"Depósito de **{fmt(value)}** registrado no cofre **#{vaultid}**.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="vaultwithdraw", description="Resgate Galeões de um cofre para sua conta bancária.")
    async def vault_withdraw_command(self, interaction: discord.Interaction, vaultid: int, amount: str):
        from vaults import withdraw_from_vault
        try:
            value=parse_amount(amount); await withdraw_from_vault(interaction.user.id,vaultid,value,guild_id=interaction.guild_id,idempotency_key=str(interaction.id))
            await interaction.response.send_message(f"Resgate de **{fmt(value)}** concluído do cofre **#{vaultid}**.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)


    @app_commands.command(name="shop", description="Consulte o catálogo do Beco dos Artefatos de Gringotes.")
    async def shop_command(self, interaction: discord.Interaction):
        rows = await list_shop()
        if not rows:
            await interaction.response.send_message("Os balcões estão temporariamente sem artigos.", ephemeral=True)
            return
        lines = [
            f"**{name}** — {fmt(price)}\n{description}\nCódigo: `{code}`"
            for code, name, description, price, stock in rows
        ]
        await interaction.response.send_message(
            "🏬 **Balcão de Artigos Mágicos**\n" + "\n\n".join(lines) +
            "\n\nUse /buyitem para adquirir um artigo. As compras são debitadas da carteira.",
            ephemeral=True,
        )

    @app_commands.command(name="buyitem", description="Compre um artigo no balcão de Gringotes.")
    @app_commands.choices(item=[
        app_commands.Choice(name="Permanent Ink", value="ink"),
        app_commands.Choice(name="Eagle Quill", value="quill"),
        app_commands.Choice(name="Potion Kit", value="potionkit"),
        app_commands.Choice(name="Protection Amulet", value="safeguard"),
        app_commands.Choice(name="Owl Post Stamps", value="owlpost"),
    ])
    async def buy_item_command(
        self, interaction: discord.Interaction, item: app_commands.Choice[str],
        quantity: app_commands.Range[int, 1, 10] = 1,
    ):
        try:
            result = await buy_item(interaction.user.id, item.value, quantity, guild_id=interaction.guild_id, idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"🧾 Compra concluída: **{result['quantity']}x {result['name']}**. "
                f"Total debitado: **{fmt(result['total'])}**. O artigo foi registrado em /inventory.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="inventory", description="Consulte os artigos registrados em seu inventário.")
    async def inventory_command(self, interaction: discord.Interaction):
        rows = await get_inventory(interaction.user.id)
        if not rows:
            await interaction.response.send_message("Seu inventário ainda está vazio. Visite /shop.", ephemeral=True)
            return
        lines = [f"**{name}** — {quantity} unidade(s) `{code}`" for code, name, quantity in rows]
        await interaction.response.send_message("🎒 **Inventário pessoal**\n" + "\n".join(lines), ephemeral=True)


    @app_commands.command(name="marketplace", description="Consulte os anúncios do Mercado Bruxo de Gringotes.")
    async def marketplace_command(self, interaction: discord.Interaction):
        rows = await list_listings()
        if not rows:
            await interaction.response.send_message("O mercado está tranquilo. Ainda não há anúncios ativos.", ephemeral=True)
            return
        lines = [
            f"**#{listing_id} — {name}** | {quantity} unidade(s) | {fmt(price)} cada | vendedor <@{seller}>"
            for listing_id, seller, name, quantity, price in rows
        ]
        await interaction.response.send_message(
            "🛍️ **Mercado Bruxo**\n" + "\n".join(lines) +
            "\n\nUse /buylisting com o número do anúncio para concluir a compra.",
            ephemeral=True,
        )

    @app_commands.command(name="sellitem", description="Anuncie artigos do seu inventário no mercado.")
    @app_commands.choices(item=[
        app_commands.Choice(name="Permanent Ink", value="ink"),
        app_commands.Choice(name="Eagle Quill", value="quill"),
        app_commands.Choice(name="Potion Kit", value="potionkit"),
        app_commands.Choice(name="Protection Amulet", value="safeguard"),
        app_commands.Choice(name="Owl Post Stamps", value="owlpost"),
    ])
    async def sell_item_command(
        self, interaction: discord.Interaction, item: app_commands.Choice[str],
        quantity: app_commands.Range[int, 1, 20], price: str,
    ):
        try:
            listing = await create_listing(interaction.user.id, item.value, quantity, parse_amount(price), idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"📜 Anúncio **#{listing['id']}** publicado: {listing['quantity']}x {listing['name']} "
                f"por {fmt(listing['unit_price'])} cada. Os artigos ficaram reservados até venda ou cancelamento.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="buylisting", description="Compre um anúncio ativo do mercado.")
    async def buy_listing_command(self, interaction: discord.Interaction, listingid: app_commands.Range[int, 1, 2147483647]):
        try:
            result = await buy_listing(interaction.user.id, listingid, guild_id=interaction.guild_id, idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"🤝 Compra concluída. Foram transferidas {result['quantity']} unidade(s) "
                f"por {fmt(result['total'])}. O vendedor recebeu o pagamento.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="cancellisting", description="Retire seu anúncio e devolva os artigos ao inventário.")
    async def cancel_listing_command(self, interaction: discord.Interaction, listingid: app_commands.Range[int, 1, 2147483647]):
        try:
            quantity = await cancel_listing(interaction.user.id, listingid)
            await interaction.response.send_message(
                f"🧾 Anúncio #{listingid} cancelado. {quantity} unidade(s) retornaram ao seu inventário.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)


    @app_commands.command(name="properties", description="Consulte as propriedades disponíveis para aquisição.")
    async def properties_command(self, interaction: discord.Interaction):
        rows = await list_properties()
        lines = [f"**{name}** — {fmt(price)}\n{description}\nCódigo: `{code}`" for code,name,description,price in rows]
        await interaction.response.send_message("🏡 **Registro Imobiliário de Gringotes**\n\n" + "\n\n".join(lines) + "\n\nUse /buyproperty para adquirir uma propriedade.", ephemeral=True)

    @app_commands.command(name="buyproperty", description="Adquira uma propriedade com seu saldo bancário.")
    @app_commands.choices(propertytype=[
        app_commands.Choice(name="Country Cottage", value="cottage"),
        app_commands.Choice(name="Wizard Residence", value="townhouse"),
        app_commands.Choice(name="Enchanted Manor", value="manor"),
    ])
    async def buy_property_command(self, interaction: discord.Interaction, propertytype: app_commands.Choice[str]):
        try:
            result = await buy_property(interaction.user.id, propertytype.value)
            await interaction.response.send_message(f"🏡 Escritura registrada em seu nome: **{result['name']}**. Valor pago: {fmt(result['price'])}.", ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="myproperties", description="Consulte as propriedades registradas em seu nome.")
    async def my_properties_command(self, interaction: discord.Interaction):
        rows = await my_properties(interaction.user.id)
        if not rows:
            await interaction.response.send_message("Não há propriedades registradas em seu nome.", ephemeral=True)
            return
        lines = [f"**{name}** — aquisição por {fmt(price)} em {date}" for code,name,price,date in rows]
        await interaction.response.send_message("📜 **Escrituras registradas**\n" + "\n".join(lines), ephemeral=True)


    @app_commands.command(name="richest", description="Consulte a classificação dos maiores patrimônios de Gringotes.")
    async def richest_command(self, interaction: discord.Interaction):
        rows = await get_richest(10)
        if not rows:
            await interaction.response.send_message("Ainda não há patrimônios registrados.", ephemeral=True)
            return
        lines = [f"**{index}.** <@{uid}> — {fmt(total)}" for index,(uid,total) in enumerate(rows,1)]
        await interaction.response.send_message("🏆 **Os Maiores Patrimônios de Gringotes**\n" + "\n".join(lines))

    @app_commands.command(name="networth", description="Consulte o valor total dos seus bens registrados.")
    async def networth_command(self, interaction: discord.Interaction):
        total = await get_net_worth(interaction.user.id)
        await interaction.response.send_message(
            f"💎 Seu patrimônio registrado em Gringotes é de **{fmt(total)}**. "
            "O cálculo inclui banco, carteira, poupança, cofres e valor de aquisição das propriedades.",
            ephemeral=True,
        )


    @app_commands.command(name="profile", description="Consulte seu nível, experiência e conquistas em Gringotes.")
    async def profile_command(self, interaction: discord.Interaction):
        data = await get_progress(interaction.user.id)
        achievements = len(data["achievements"])
        await interaction.response.send_message(
            f"🧙 **Registro de Cliente — Gringotes**\n"
            f"**Nível:** {data['level']}\n"
            f"**Experiência:** {data['xp']} XP\n"
            f"**Progresso:** {data['current_level_xp']}/100 XP para o próximo nível\n"
            f"**Conquistas:** {achievements}",
            ephemeral=True,
        )

    @app_commands.command(name="achievements", description="Consulte suas conquistas desbloqueadas.")
    async def achievements_command(self, interaction: discord.Interaction):
        data = await get_progress(interaction.user.id)
        if not data["achievements"]:
            await interaction.response.send_message("Seu registro ainda não possui conquistas. Continue participando das atividades de Gringotes.", ephemeral=True)
            return
        lines = [f"🏅 **{name}** — {description}" for code,name,description in data["achievements"]]
        await interaction.response.send_message("📜 **Conquistas Registradas**\n" + "\n".join(lines), ephemeral=True)


    @app_commands.command(name="auctionhouse", description="Consulte os leilões ativos de Gringotes.")
    async def auctionhouse_command(self, interaction: discord.Interaction):
        rows = await list_auctions()
        if not rows:
            await interaction.response.send_message("Não há leilões ativos no momento.", ephemeral=True)
            return
        lines = [
            f"**#{aid} — {name}** | {quantity} unidade(s) | lance atual: {fmt(bid)} "
            f"| mínimo inicial: {fmt(start)} | encerra: {ends} | vendedor <@{seller}>"
            for aid,seller,name,quantity,bid,bidder,start,ends in rows
        ]
        await interaction.response.send_message("🔔 **Salão de Leilões de Gringotes**\n" + "\n".join(lines), ephemeral=True)

    @app_commands.command(name="createauction", description="Envie um artigo do inventário ao salão de leilões.")
    @app_commands.choices(item=[
        app_commands.Choice(name="Permanent Ink", value="ink"),
        app_commands.Choice(name="Eagle Quill", value="quill"),
        app_commands.Choice(name="Potion Kit", value="potionkit"),
        app_commands.Choice(name="Protection Amulet", value="safeguard"),
        app_commands.Choice(name="Owl Post Stamps", value="owlpost"),
    ])
    async def create_auction_command(
        self, interaction: discord.Interaction, item: app_commands.Choice[str],
        quantity: app_commands.Range[int,1,10], startingbid: str,
        duration: app_commands.Range[int,1,168] = 24,
    ):
        try:
            result = await create_auction(interaction.user.id,item.value,quantity,parse_amount(startingbid),duration,idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"🔔 Leilão **#{result['id']}** aberto para {result['quantity']}x {result['name']}. "
                f"Encerramento previsto: {result['ends_at']}. Os artigos estão reservados.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="bidauction", description="Registre um lance em um leilão ativo.")
    async def bid_auction_command(self, interaction: discord.Interaction, auctionid: app_commands.Range[int,1,2147483647], amount: str):
        try:
            result = await place_bid(interaction.user.id,auctionid,parse_amount(amount),guild_id=interaction.guild_id,idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"⚖️ Lance de **{fmt(result['amount'])}** registrado no leilão #{auctionid}. "
                "O valor fica reservado em custódia; lances superados são devolvidos automaticamente.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="settleauction", description="Consulte e liquide um leilão cujo prazo terminou.")
    async def settle_auction_command(self, interaction: discord.Interaction, auctionid: app_commands.Range[int,1,2147483647]):
        try:
            result = await settle_auction(auctionid,guild_id=interaction.guild_id)
            if result["status"] == "sold":
                message=f"🏆 Leilão #{auctionid} encerrado. O vencedor foi <@{result['buyer_id']}>; o vendedor recebeu {fmt(result['amount'])}."
            else:
                message=f"📦 Leilão #{auctionid} encerrado sem lances. Os artigos retornaram ao vendedor."
            await interaction.response.send_message(message,ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)


    @app_commands.command(name="quests", description="Consulte as missões mágicas disponíveis hoje.")
    async def quests_command(self, interaction: discord.Interaction):
        rows = await daily_quests(interaction.user.id)
        lines = []
        for quest in rows:
            status = "Resgatada" if quest["claimed"] else ("Concluída — use /claimquest" if quest["completed"] else "Pendente")
            lines.append(f"**{quest['title']}** — {quest['xp']} XP\n{quest['description']}\nEstado: {status}")
        await interaction.response.send_message("🧭 **Quadro de Missões Diárias**\n\n" + "\n\n".join(lines), ephemeral=True)

    @app_commands.command(name="claimquest", description="Resgate a experiência de uma missão concluída.")
    @app_commands.choices(quest=[
        app_commands.Choice(name="Daily Reward", value="dailyreward"),
        app_commands.Choice(name="Work Shift", value="workshift"),
        app_commands.Choice(name="Shop Purchase", value="shoppurchase"),
        app_commands.Choice(name="Bank Transfer", value="transfer"),
    ])
    async def claim_quest_command(self, interaction: discord.Interaction, quest: app_commands.Choice[str]):
        try:
            xp = await claim_quest(interaction.user.id,quest.value)
            await interaction.response.send_message(f"✨ Missão resgatada. Você recebeu **{xp} XP**.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)


    @app_commands.command(name="openrequest", description="Solicite atendimento privado aos duendes de Gringotes.")
    @app_commands.choices(category=[
        app_commands.Choice(name="Bank Account",value="account"),
        app_commands.Choice(name="Credit Department",value="credit"),
        app_commands.Choice(name="Personal Vaults",value="vault"),
        app_commands.Choice(name="Magical Commerce",value="commerce"),
        app_commands.Choice(name="Other Matters",value="other"),
    ])
    async def open_request_command(self, interaction: discord.Interaction, category: app_commands.Choice[str], subject: str, message: str):
        try:
            ticket_id=await open_ticket(interaction.user.id,category.value,subject,message)
            await interaction.response.send_message(
                f"🧙 Sua solicitação **#{ticket_id}** foi registrada no balcão dos duendes. "
                "O atendimento é privado; consulte /myrequests para acompanhar a resposta.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="myrequests", description="Consulte suas solicitações privadas de atendimento.")
    async def my_requests_command(self, interaction: discord.Interaction):
        rows=await my_tickets(interaction.user.id)
        if not rows:
            await interaction.response.send_message("Você ainda não possui solicitações registradas.",ephemeral=True)
            return
        lines=[]
        for ticket_id,category,subject,status,response,created,updated in rows:
            line=f"**#{ticket_id} — {subject}** | {CATEGORIES.get(category,category)} | {status}"
            if response: line += f"\nResposta dos duendes: {response[:500]}"
            lines.append(line)
        await interaction.response.send_message("📜 **Seus atendimentos em Gringotes**\n\n"+"\n\n".join(lines)[:1900],ephemeral=True)

    @app_commands.command(name="pendingrequests", description="Diretoria-Geral: consulte a fila de atendimento.")
    async def pending_requests_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Acesso exclusivo do Diretor-Geral.",ephemeral=True)
            return
        rows=await pending_tickets()
        if not rows:
            await interaction.response.send_message("A fila de atendimento está vazia.",ephemeral=True)
            return
        lines=[f"**#{tid}** — <@{uid}> | {CATEGORIES.get(category,category)} | {subject} | {status}\n{message[:180]}" for tid,uid,category,subject,message,status,created in rows]
        await interaction.response.send_message("🧾 **Livro de Atendimento dos Duendes**\n\n"+"\n\n".join(lines)[:1900],ephemeral=True)

    @app_commands.command(name="answerrequest", description="Diretoria-Geral: responda a uma solicitação de cliente.")
    async def answer_request_command(self, interaction: discord.Interaction, ticketid: app_commands.Range[int,1,2147483647], response: str):
        if not bank_admin(interaction):
            await interaction.response.send_message("A resposta administrativa é exclusiva do Diretor-Geral.",ephemeral=True)
            return
        try:
            ticket=await get_ticket(ticketid)
            if not ticket: raise ValueError("Solicitação não encontrada.")
            await answer_ticket(ticketid,interaction.user.id,response)
            delivered=False
            try:
                customer=interaction.client.get_user(ticket[1]) or await interaction.client.fetch_user(ticket[1])
                await customer.send(f"🧙 **Uma mensagem dos duendes de Gringotes — solicitação #{ticketid}**\n{response}\nAcompanhe pelo comando /myrequests.")
                delivered=True
            except (discord.HTTPException,discord.NotFound):
                pass
            delivery="O cliente recebeu uma mensagem privada." if delivered else "A resposta foi salva; o cliente poderá consultá-la em /myrequests."
            await interaction.response.send_message(f"Resposta registrada na solicitação **#{ticketid}**. {delivery}",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="closerequest", description="Encerre uma solicitação sua ou, como Diretor-Geral, um atendimento.")
    async def close_request_command(self, interaction: discord.Interaction, ticketid: app_commands.Range[int,1,2147483647]):
        try:
            owner=bank_admin(interaction)
            await close_ticket(ticketid,interaction.user.id,owner_only=owner)
            await interaction.response.send_message(f"Solicitação **#{ticketid}** encerrada.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="adminpanel", description="Diretoria-Geral: consulte o painel operacional de Gringotes.")
    async def admin_panel_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Painel reservado ao Diretor-Geral.",ephemeral=True)
            return
        data=await admin_overview()
        modules=[f"**{name}**: {'Ativo' if enabled else 'Manutenção'}" for name,enabled,reason,by,at in data["modules"]]
        state="ATIVADA" if data["emergency"] else "desativada"
        message=(
            "🏦 **Painel da Diretoria-Geral — Gringotes**\n"
            f"Clientes registrados: **{data['customers']}**\n"
            f"Movimentações nas últimas 24h: **{data['daily_transactions']}**\n"
            f"Atendimentos em andamento: **{data['open_tickets']}**\n"
            f"Reserva da Tesouraria: **{fmt(data['treasury'])}**\n"
            f"Contratos legados ativos: **{data['legacy_loans']}**\n"
            f"Ajustes administrativos: **{data['balance_adjustments']}**\n"
            f"Alterações de controle: **{data['control_changes']}**\n"
            f"Eventos contábeis com divergência: **{data['ledger_issues']}**\n"
            f"Saúde do banco de dados: **{'Saudável' if data['database_health']['healthy'] else 'ATENÇÃO'}**\n"
            f"Pausa de emergência: **{state}**\n"
            "**Departamentos:**\n"+"\n".join(modules)
        )
        await interaction.response.send_message(message[:1950],ephemeral=True)

    @app_commands.command(name="healthcheck", description="Diretoria-Geral: verifique a saúde do banco de dados.")
    async def health_check_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Verificação exclusiva do Diretor-Geral.",ephemeral=True)
            return
        data=await database_health()
        state="Saudável" if data["healthy"] else "ATENÇÃO"
        await interaction.response.send_message(
            f"🩺 **Verificação de Gringotes — {state}**\n"
            f"SQLite: **{data['sqlite_check']}**\n"
            f"Contas: **{data['accounts']}** | Movimentações: **{data['transactions']}**\n"
            f"Divergências contábeis: **{data['ledger_issues']}**\n"
            f"Última movimentação: {data['last_transaction'] or 'Nenhuma'}",
            ephemeral=True,
        )

    @app_commands.command(name="prophet", description="Leia o boletim diário público de Gringotes.")
    async def prophet_command(self, interaction: discord.Interaction):
        data=await daily_bulletin()
        await interaction.response.send_message(
            "📰 **O Profeta Diário — Edição de Gringotes**\n"
            "Resumo estatístico das últimas 24 horas; nenhum dado bancário individual é publicado.\n\n"
            f"Movimentações registradas: **{data['transactions']}**\n"
            f"Clientes com atividade: **{data['active_customers']}**\n"
            f"Transferências realizadas: **{data['transfers']}**\n"
            f"Negócios concluídos no mercado: **{data['market_sales']}**\n"
            f"Leilões liquidados: **{data['auction_sales']}**",
            ephemeral=False,
        )

    @app_commands.command(name="createevent", description="Diretoria-Geral: abra um evento ou torneio mágico.")
    async def create_event_command(
        self, interaction: discord.Interaction, title: str, description: str,
        starttime: str, capacity: app_commands.Range[int,2,500] = 50,
    ):
        if not bank_admin(interaction):
            await interaction.response.send_message("A criação de eventos é exclusiva do Diretor-Geral.",ephemeral=True)
            return
        try:
            event_id=await create_event(interaction.user.id,title,description,starttime,capacity)
            await interaction.response.send_message(
                f"📅 Evento **#{event_id} — {title}** criado. Início (UTC): {starttime}; vagas: {capacity}.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="events", description="Consulte os próximos eventos e torneios de Gringotes.")
    async def events_command(self, interaction: discord.Interaction):
        rows=await list_events()
        if not rows:
            await interaction.response.send_message("Não há eventos com inscrições abertas no momento.",ephemeral=True)
            return
        lines=[
            f"**#{event_id} — {title}**\n{description}\nInício: {start} | Inscritos: {count}/{capacity}"
            for event_id,title,description,start,capacity,status,count in rows
        ]
        await interaction.response.send_message("🏆 **Calendário de Eventos e Torneios**\n\n"+"\n\n".join(lines)[:1900],ephemeral=False)

    @app_commands.command(name="joinevent", description="Inscreva-se em um evento com vagas disponíveis.")
    async def join_event_command(self, interaction: discord.Interaction, eventid: app_commands.Range[int,1,2147483647]):
        try:
            await join_event(interaction.user.id,eventid)
            await interaction.response.send_message(f"📜 Sua inscrição no evento **#{eventid}** foi confirmada.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="leaveevent", description="Cancele sua inscrição em um evento futuro.")
    async def leave_event_command(self, interaction: discord.Interaction, eventid: app_commands.Range[int,1,2147483647]):
        try:
            await leave_event(interaction.user.id,eventid)
            await interaction.response.send_message(f"Sua inscrição no evento **#{eventid}** foi cancelada.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="closeevent", description="Diretoria-Geral: encerre as inscrições de um evento.")
    async def close_event_command(self, interaction: discord.Interaction, eventid: app_commands.Range[int,1,2147483647]):
        if not bank_admin(interaction):
            await interaction.response.send_message("O encerramento administrativo é exclusivo do Diretor-Geral.",ephemeral=True)
            return
        try:
            await close_event(eventid,interaction.user.id)
            await interaction.response.send_message(f"As inscrições do evento **#{eventid}** foram encerradas.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="reviewtrade", description="Avalie uma negociação concluída no Mercado Bruxo.")
    async def review_trade_command(
        self, interaction: discord.Interaction, listingid: app_commands.Range[int,1,2147483647],
        score: app_commands.Range[int,1,5], comment: str,
    ):
        try:
            target=await review_trade(interaction.user.id,listingid,score,comment)
            await interaction.response.send_message(
                f"⭐ Sua avaliação foi registrada para <@{target}>. A reputação considera apenas negócios concluídos.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="reputation", description="Consulte a reputação comercial de um cliente.")
    async def reputation_command(self, interaction: discord.Interaction, member: discord.Member):
        data=await get_reputation(member.id)
        if not data["count"]:
            await interaction.response.send_message(f"<@{member.id}> ainda não possui avaliações de negócios concluídos.",ephemeral=True)
            return
        lines=[f"⭐ {score}/5 — {comment}" for score,comment,created in data["reviews"]]
        await interaction.response.send_message(
            f"🏅 **Reputação Comercial de {member.display_name}**\n"
            f"Média: **{data['average']:.2f}/5** | Avaliações: **{data['count']}**\n\n"
            +"\n".join(lines),
            ephemeral=True,
        )

    @app_commands.command(name="taxconfig", description="Diretoria-Geral: configure o imposto mágico em pontos-base.")
    @app_commands.choices(operation=[
        app_commands.Choice(name="Marketplace Sales",value="market"),
        app_commands.Choice(name="Auction Sales",value="auction"),
    ])
    async def tax_config_command(
        self, interaction: discord.Interaction, operation: app_commands.Choice[str],
        ratebasispoints: app_commands.Range[int,0,10000],
    ):
        if not bank_admin(interaction):
            await interaction.response.send_message("Configuração tributária exclusiva do Diretor-Geral.",ephemeral=True)
            return
        try:
            old,new=await configure_tax(interaction.user.id,operation.value,ratebasispoints)
            await interaction.response.send_message(
                f"Imposto de {OPERATIONS[operation.value]} atualizado de **{old/100:.2f}%** para **{new/100:.2f}%**. "
                "A nova taxa só vale para vendas futuras; nenhuma cobrança retroativa será feita.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="taxstatus", description="Diretoria-Geral: consulte as taxas mágicas vigentes.")
    async def tax_status_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Consulta tributária exclusiva do Diretor-Geral.",ephemeral=True)
            return
        rows=await tax_status()
        lines=[f"**{OPERATIONS[operation]}:** {rate/100:.2f}%" for operation,rate,admin,updated in rows]
        await interaction.response.send_message("📜 **Livro de Tributos Mágicos**\n"+"\n".join(lines)+"\nTaxas iniciais: 0%. Alterações não são retroativas.",ephemeral=True)

    @app_commands.command(name="issuecard", description="Emita seu cartão virtual interno de Gringotes.")
    async def issue_card_command(self, interaction: discord.Interaction):
        try:
            card=await issue_card(interaction.user.id)
            await interaction.response.send_message(
                f"💳 Cartão virtual emitido: **•••• {card['last4']}**. Limite diário inicial: **{fmt(card['daily_limit'])}**. "
                "Este cartão funciona apenas dentro da economia do servidor; não é um cartão de pagamento real.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="mycard", description="Consulte o estado e o limite do seu cartão virtual.")
    async def my_card_command(self, interaction: discord.Interaction):
        card=await card_details(interaction.user.id)
        if not card:
            await interaction.response.send_message("Você ainda não possui cartão. Use /issuecard.",ephemeral=True)
            return
        status="Ativo" if card["status"]=="active" else "Bloqueado"
        await interaction.response.send_message(
            f"💳 **Cartão de Gringotes •••• {card['last4']}**\n"
            f"Estado: **{status}**\nLimite diário: **{fmt(card['daily_limit'])}**\n"
            f"Utilizado hoje: **{fmt(card['spent_today'])}**\nDisponível hoje: **{fmt(card['available_today'])}**",
            ephemeral=True,
        )

    @app_commands.command(name="lockcard", description="Bloqueie imediatamente seu cartão virtual.")
    async def lock_card_command(self, interaction: discord.Interaction):
        try:
            await set_card_locked(interaction.user.id,True)
            await interaction.response.send_message("🔒 Seu cartão virtual foi bloqueado. Novas compras foram suspensas.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="unlockcard", description="Desbloqueie seu cartão virtual.")
    async def unlock_card_command(self, interaction: discord.Interaction):
        try:
            await set_card_locked(interaction.user.id,False)
            await interaction.response.send_message("🔓 Seu cartão virtual foi reativado.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="cardlimit", description="Defina seu limite diário do cartão em Galeões, Sicles ou Nuques.")
    async def card_limit_command(self, interaction: discord.Interaction, amount: str):
        try:
            value=parse_amount(amount)
            await set_card_limit(interaction.user.id,value)
            await interaction.response.send_message(f"Limite diário atualizado para **{fmt(value)}**.",ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="cardbuy", description="Compre artigos da loja usando seu cartão virtual.")
    @app_commands.choices(item=[
        app_commands.Choice(name="Permanent Ink",value="ink"),
        app_commands.Choice(name="Eagle Quill",value="quill"),
        app_commands.Choice(name="Potion Kit",value="potionkit"),
        app_commands.Choice(name="Protection Amulet",value="safeguard"),
        app_commands.Choice(name="Owl Post Stamps",value="owlpost"),
    ])
    async def card_buy_command(self, interaction: discord.Interaction, item: app_commands.Choice[str], quantity: app_commands.Range[int,1,10] = 1):
        try:
            result=await pay_with_card(interaction.user.id,item.value,quantity,guild_id=interaction.guild_id,idempotency_key=str(interaction.id))
            await interaction.response.send_message(
                f"🧾 Compra aprovada no cartão: **{result['quantity']}x {result['name']}**. "
                f"Total debitado da conta bancária: **{fmt(result['total'])}**.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="insuranceconfig", description="Diretoria-Geral: configure prêmio, cobertura e validade dos seguros.")
    async def insurance_config_command(
        self, interaction: discord.Interaction,
        premiumbps: app_commands.Range[int,1,10000],
        coveragebps: app_commands.Range[int,1,10000],
        durationdays: app_commands.Range[int,30,3650],
    ):
        if not bank_admin(interaction):
            await interaction.response.send_message("Configuração de seguros exclusiva do Diretor-Geral.",ephemeral=True)
            return
        try:
            data=await configure_insurance(interaction.user.id,premiumbps,coveragebps,durationdays)
            await interaction.response.send_message(
                f"Seguro configurado: prêmio **{data['premium_bps']/100:.2f}%**, "
                f"cobertura **{data['coverage_bps']/100:.2f}%** do valor de aquisição e validade de **{durationdays} dias**. "
                "A configuração vale apenas para novas apólices.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="insuranceinfo", description="Diretoria-Geral: consulte as condições atuais dos seguros.")
    async def insurance_info_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Consulta exclusiva do Diretor-Geral.",ephemeral=True)
            return
        premium,coverage,duration,admin,updated=await insurance_settings()
        state="Configurado" if premium>0 and coverage>0 else "Desativado até configuração"
        await interaction.response.send_message(
            f"🛡️ **Departamento de Seguros — {state}**\n"
            f"Prêmio: **{premium/100:.2f}%** | Cobertura: **{coverage/100:.2f}%**\n"
            f"Validade: **{duration} dias**\nAs indenizações dependem de análise e reserva suficiente na Tesouraria.",
            ephemeral=True,
        )

    @app_commands.command(name="insureproperty", description="Contrate uma apólice para uma propriedade que você possui.")
    @app_commands.choices(property=[
        app_commands.Choice(name="Country Cottage",value="cottage"),
        app_commands.Choice(name="Wizard Townhouse",value="townhouse"),
        app_commands.Choice(name="Enchanted Manor",value="manor"),
    ])
    async def insure_property_command(self, interaction: discord.Interaction, property: app_commands.Choice[str]):
        try:
            policy=await buy_policy(interaction.user.id,property.value)
            await interaction.response.send_message(
                f"🛡️ Apólice **#{policy['id']}** emitida para {property.name}. "
                f"Prêmio pago: **{fmt(policy['premium'])}**; cobertura máxima: **{fmt(policy['coverage'])}**; "
                f"validade até {policy['expires_at']}.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="mypolicies", description="Consulte suas apólices de seguro patrimonial.")
    async def my_policies_command(self, interaction: discord.Interaction):
        rows=await my_policies(interaction.user.id)
        if not rows:
            await interaction.response.send_message("Você ainda não possui apólices de seguro.",ephemeral=True)
            return
        lines=[f"**#{pid} — {code}** | valor protegido {fmt(value)} | prêmio {fmt(premium)} | cobertura {fmt(coverage)} | {status} | vence {expires}" for pid,code,value,premium,coverage,expires,status in rows]
        await interaction.response.send_message("🛡️ **Apólices de Gringotes**\n"+"\n".join(lines)[:1900],ephemeral=True)

    @app_commands.command(name="fileclaim", description="Registre um pedido de indenização para análise da Diretoria.")
    async def file_claim_command(self, interaction: discord.Interaction, policyid: app_commands.Range[int,1,2147483647], amount: str, description: str):
        try:
            claim_id=await file_claim(interaction.user.id,policyid,parse_amount(amount),description)
            await interaction.response.send_message(
                f"📜 Sinistro **#{claim_id}** registrado e encaminhado para análise. "
                "Nenhum pagamento será liberado antes da decisão da Diretoria.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="pendingclaims", description="Diretoria-Geral: consulte os sinistros pendentes.")
    async def pending_claims_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Consulta exclusiva do Diretor-Geral.",ephemeral=True)
            return
        rows=await pending_claims()
        if not rows:
            await interaction.response.send_message("Não há sinistros aguardando análise.",ephemeral=True)
            return
        lines=[f"**#{cid}** | apólice #{pid} | cliente <@{uid}> | pedido {fmt(amount)}\n{description[:180]}" for cid,pid,uid,amount,description,created in rows]
        await interaction.response.send_message("📋 **Sinistros Pendentes**\n\n"+"\n\n".join(lines)[:1900],ephemeral=True)

    @app_commands.command(name="decideclaim", description="Diretoria-Geral: aprove ou recuse um pedido de indenização.")
    @app_commands.choices(decision=[
        app_commands.Choice(name="Approve",value="approve"),
        app_commands.Choice(name="Reject",value="reject"),
    ])
    async def decide_claim_command(self, interaction: discord.Interaction, claimid: app_commands.Range[int,1,2147483647], decision: app_commands.Choice[str], reason: str):
        if not bank_admin(interaction):
            await interaction.response.send_message("Decisão de sinistros exclusiva do Diretor-Geral.",ephemeral=True)
            return
        try:
            result=await decide_claim(claimid,interaction.user.id,decision.value=="approve",reason)
            message=f"Sinistro **#{claimid}** {('aprovado' if result['status']=='approved' else 'recusado')}."
            if result["status"]=="approved": message+=f" Indenização de **{fmt(result['amount'])}** creditada à conta bancária."
            await interaction.response.send_message(message,ephemeral=True)
        except ValueError as error:
            await interaction.response.send_message(str(error),ephemeral=True)

    @app_commands.command(name="statement", description="Consulte suas últimas movimentações bancárias.")
    async def extrato(self, i: discord.Interaction):
        rows = await history(i.user.id)
        if not rows:
            await i.response.send_message("Ainda não há movimentações registradas.", ephemeral=True)
            return
        lines = [f"**{kind}**: {fmt(amount)} | tarifa {fmt(fee)} | {note} | {date}"
                 for kind, amount, fee, note, date in rows]
        await i.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="adjustbalance", description="Diretoria: registre um ajuste administrativo.")
    @app_commands.choices(operation=[
        app_commands.Choice(name="Add", value="add"),
        app_commands.Choice(name="Remove", value="remove"),
    ])
    async def ajustar_saldo(
        self, i: discord.Interaction, member: discord.Member,
        account: str, operation: app_commands.Choice[str], amount: str, reason: str
    ):
        if not bank_admin(i):
            await i.response.send_message("Esta operação é reservada à Diretoria autorizada.", ephemeral=True)
            return
        try:
            account = account.lower()
            operation = operation.value
            if account not in ("bank", "wallet") or operation not in ("add", "remove"):
                raise ValueError("Account: bank or wallet. Operation: add or remove.")
            amount = parse_amount(amount)
            await adjust(
                i.user.id, member.id, account,
                amount if operation == "add" else -amount, reason
            )
            await i.response.send_message(
                f"Ajuste registrado para {member.mention}. Consulte a auditoria para os detalhes.",
                ephemeral=True
            )
        except ValueError as e:
            await i.response.send_message(str(e), ephemeral=True)


    @app_commands.command(name="modulecontrol", description="Diretoria: ative ou coloque um departamento em manutenção.")
    @app_commands.choices(module=[
        app_commands.Choice(name="Banking", value="banking"),
        app_commands.Choice(name="Transfers", value="transfers"),
        app_commands.Choice(name="Savings", value="savings"),
        app_commands.Choice(name="Credit", value="credit"),
        app_commands.Choice(name="Rewards", value="rewards"),
        app_commands.Choice(name="Jobs", value="jobs"),
        app_commands.Choice(name="Vaults", value="vaults"),
        app_commands.Choice(name="Treasury", value="treasury"),
        app_commands.Choice(name="Administration", value="administration"),
        app_commands.Choice(name="Shop", value="shop"),
        app_commands.Choice(name="Market", value="market"),
        app_commands.Choice(name="Properties", value="properties"),
        app_commands.Choice(name="Auctions", value="auctions"),
        app_commands.Choice(name="Goblin Support", value="support"),
        app_commands.Choice(name="Events and Tournaments", value="events"),
        app_commands.Choice(name="Reputation", value="reputation"),
        app_commands.Choice(name="Magical Taxes", value="taxes"),
        app_commands.Choice(name="Virtual Cards", value="cards"),
        app_commands.Choice(name="Property Insurance", value="insurance"),
    ])
    async def module_control_command(
        self, interaction: discord.Interaction, module: app_commands.Choice[str],
        enabled: bool, reason: str
    ):
        if not bank_admin(interaction):
            await interaction.response.send_message("Controle exclusivo do Diretor-Geral.", ephemeral=True)
            return
        try:
            old, new = await set_module_enabled(interaction.user.id, module.value, enabled, reason)
            state = "reativado" if new else "colocado em manutenção"
            await interaction.response.send_message(
                f"🏦 Departamento **{module.name}** {state}. Alteração registrada na auditoria.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="emergencystop", description="Diretoria: ative ou desative a pausa geral de emergência.")
    async def emergency_stop_command(self, interaction: discord.Interaction, enabled: bool, reason: str):
        if not bank_admin(interaction):
            await interaction.response.send_message("Controle exclusivo do Diretor-Geral.", ephemeral=True)
            return
        try:
            old, new = await set_emergency_stop(interaction.user.id, enabled, reason)
            message = "🚨 Pausa geral de emergência ATIVADA." if new else "A pausa geral de emergência foi desativada."
            await interaction.response.send_message(
                f"{message} Alteração registrada na auditoria.",
                ephemeral=True,
            )
        except ValueError as error:
            await interaction.response.send_message(str(error), ephemeral=True)

    @app_commands.command(name="bankcontrols", description="Diretoria: consulte a manutenção e a pausa de emergência.")
    async def bank_controls_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Consulta exclusiva do Diretor-Geral.", ephemeral=True)
            return
        emergency, modules = await get_bank_controls()
        state = "ATIVADA" if emergency and emergency[0] else "desativada"
        lines = [f"**Pausa geral:** {state}"]
        for module, enabled, reason, updated_by, updated_at in modules:
            status = "Ativo" if enabled else "Em manutenção"
            suffix = f" — {reason}" if reason else ""
            lines.append(f"**{module}**: {status}{suffix}")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)


    @app_commands.command(name="ledgercheck", description="Diretoria: verifique se os lançamentos contábeis estão equilibrados.")
    async def ledger_check_command(self, interaction: discord.Interaction):
        if not bank_admin(interaction):
            await interaction.response.send_message("Verificação exclusiva do Diretor-Geral.", ephemeral=True)
            return
        issues = await ledger_integrity()
        if not issues:
            await interaction.response.send_message(
                "✅ Todos os eventos contábeis registrados estão equilibrados.",
                ephemeral=True,
            )
            return
        lines = [f"Evento {event}: débitos {debits} | créditos {credits}" for event, debits, credits in issues]
        await interaction.response.send_message(
            "⚠️ Foram encontrados eventos que precisam de auditoria:\n" + "\n".join(lines)[:1700],
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(Banco(bot))
