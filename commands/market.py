from __future__ import annotations

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, ensure, fmt, GALEAO, MAX_MONEY
from commands.catalog import catalog_items
from presentation import embed_color


async def init_market_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS market_listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                seller_id INTEGER NOT NULL,
                buyer_id INTEGER,
                item_name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                price INTEGER NOT NULL CHECK(price > 0),
                status TEXT NOT NULL DEFAULT 'active'
                    CHECK(status IN ('active','sold','cancelled')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                closed_at TEXT
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_market_active ON market_listings(status,id DESC)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_market_owner ON market_listings(seller_id,status)")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS market_inventory (
                user_id INTEGER NOT NULL,
                item_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                PRIMARY KEY(user_id,item_name)
            )
        """)
        await db.commit()


async def create_listing(seller_id: int, item_name: str, description: str, price: int) -> int:
    item_name = item_name.strip()
    description = description.strip()
    if not 2 <= len(item_name) <= 60:
        raise ValueError("O nome do item deve ter entre 2 e 60 caracteres.")
    if len(description) > 250:
        raise ValueError("A descrição pode ter no máximo 250 caracteres.")
    if type(price) is not int or not 1 <= price <= MAX_MONEY:
        raise ValueError("Informe um preço positivo dentro do limite permitido.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure(db, seller_id)
        cur = await db.execute(
            "INSERT INTO market_listings(seller_id,item_name,description,price) VALUES(?,?,?,?)",
            (seller_id, item_name, description, price),
        )
        listing_id = cur.lastrowid
        await db.commit()
        return listing_id


async def active_listings(limit: int = 20):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,seller_id,item_name,description,price,created_at "
            "FROM market_listings WHERE status='active' ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 50)),),
        )
        return await cur.fetchall()


async def buy_listing(buyer_id: int, listing_id: int, operation_key: str):
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT seller_id,item_name,price,status FROM market_listings WHERE id=?",
            (listing_id,),
        )
        listing = await cur.fetchone()
        if not listing or listing[3] != "active":
            await db.rollback()
            raise ValueError("Este anúncio não existe ou já foi encerrado.")
        seller_id, item_name, price, _ = listing
        if seller_id == buyer_id:
            await db.rollback()
            raise ValueError("Você não pode comprar seu próprio anúncio.")
        await ensure(db, buyer_id)
        await ensure(db, seller_id)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (buyer_id,))
        if (await cur.fetchone())[0] < price:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para esta compra.")
        cur = await db.execute(
            "UPDATE market_listings SET status='sold',buyer_id=?,closed_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND status='active'",
            (buyer_id, listing_id),
        )
        if cur.rowcount != 1:
            await db.rollback()
            raise ValueError("O anúncio foi comprado por outra pessoa. Atualize o mercado.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (price, buyer_id))
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (seller_id,))
        if (await cur.fetchone())[0] + price > MAX_MONEY:
            await db.rollback()
            raise ValueError("O vendedor atingiria o limite máximo de saldo; compra cancelada.")
        await db.execute("UPDATE accounts SET bank=bank+? WHERE user_id=?", (price, seller_id))
        await db.execute(
            "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,1) "
            "ON CONFLICT(user_id,item_name) DO UPDATE SET quantity=quantity+1",
            (buyer_id, item_name),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (buyer_id, "compra_mercado", price, f"Anúncio #{listing_id}: {item_name}", operation_key),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (seller_id, "venda_mercado", price, f"Anúncio #{listing_id}: {item_name}"),
        )
        await db.commit()
        return seller_id, item_name, price


async def cancel_listing(seller_id: int, listing_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "UPDATE market_listings SET status='cancelled',closed_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND seller_id=? AND status='active'",
            (listing_id, seller_id),
        )
        await db.commit()
        if cur.rowcount != 1:
            raise ValueError("Anúncio não encontrado, já encerrado ou não pertence a você.")


async def inventory(user_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT item_name,quantity FROM market_inventory WHERE user_id=? AND quantity>0 ORDER BY item_name",
            (user_id,),
        )
        return await cur.fetchall()


class Market(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="shop", description="Consulte os serviços e o funcionamento do mercado mágico.")
    async def shop(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="Comércio Mágico de Gringotes",
            description=(
                "O mercado entre jogadores está disponível para anúncios e negociações. "
                "Cada vendedor define o nome, a descrição e o preço do próprio item. "
                "A compra transfere o pagamento diretamente ao vendedor e registra ambos os lados no livro-caixa."
            ),
            color=embed_color("MARKET_PANEL_COLOR", discord.Color.gold()),
        )
        official = await catalog_items()
        if official:
            embed.add_field(
                name="🏛️ Catálogo oficial de Gringotes",
                value="Produtos controlados pelo banco, com preço e estoque oficiais.",
                inline=False,
            )
            for item_id, name, details, price, stock in official[:10]:
                value = f"> Código: **#{item_id}**\\n> Preço: **{fmt(price)}**\\n> Estoque: **{stock}**\\n> Comprar: /buyshopitem itemid:{item_id}"
                if details:
                    value += f"\\n{discord.utils.escape_markdown(details[:180])}"
                embed.add_field(name=discord.utils.escape_markdown(name), value=value, inline=False)
        else:
            embed.add_field(
                name="🏛️ Catálogo oficial",
                value="Nenhum produto oficial disponível no momento. O proprietário pode cadastrar produtos e estoque.",
                inline=False,
            )
        embed.add_field(name="Mercado entre jogadores", value="/marketplace • /sellitem", inline=True)
        embed.add_field(name="Seus itens", value="/inventory", inline=True)
        embed.set_footer(text="Produtos oficiais e anúncios de jogadores são sistemas separados. Todas as compras são registradas.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="sellitem", description="Anuncie um item no mercado mágico.")
    async def sellitem(
        self, interaction: discord.Interaction,
        item: str,
        price: app_commands.Range[int, 1, 1000000],
        description: str = "",
    ):
        try:
            listing_id = await create_listing(interaction.user.id, item, description, price * GALEAO)
            await interaction.response.send_message(
                f"Anúncio registrado!\n> Protocolo: **#{listing_id}**\n"
                f"> Item: **{discord.utils.escape_markdown(item)}**\n> Preço: **{fmt(price * GALEAO)}**\n"
                "O anúncio já pode ser consultado no mercado.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="marketplace", description="Consulte os anúncios ativos do mercado mágico.")
    async def marketplace(self, interaction: discord.Interaction):
        rows = await active_listings()
        embed = discord.Embed(
            title="Mercado Mágico",
            description="Anúncios ativos de jogadores de toda a economia global.",
            color=discord.Color.gold(),
        )
        if not rows:
            embed.description = "Ainda não há anúncios ativos. Utilize /sellitem para publicar o primeiro."
        for listing_id, seller_id, item, description, price, created in rows:
            detail = f"> Preço: **{fmt(price)}**\n> Vendedor: <@{seller_id}>\n> Comprar: /buylisting listingid:{listing_id}"
            if description:
                detail += f"\n{discord.utils.escape_markdown(description)}"
            embed.add_field(name=f"#{listing_id} • {discord.utils.escape_markdown(item)}", value=detail, inline=False)
        embed.set_footer(text="Os anúncios são globais e as compras são pagas com o saldo bancário.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="buylisting", description="Compre um anúncio ativo do mercado mágico.")
    async def buylisting(self, interaction: discord.Interaction, listingid: app_commands.Range[int, 1]):
        try:
            seller_id, item, price = await buy_listing(interaction.user.id, listingid, str(interaction.id))
            await interaction.response.send_message(
                f"Compra concluída!\n> Item: **{discord.utils.escape_markdown(item)}**\n"
                f"> Valor: **{fmt(price)}**\n> Vendedor: <@{seller_id}>\n"
                "O item foi adicionado ao seu inventário e a negociação registrada no extrato.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="cancellisting", description="Retire um anúncio seu do mercado.")
    async def cancellisting(self, interaction: discord.Interaction, listingid: app_commands.Range[int, 1]):
        try:
            await cancel_listing(interaction.user.id, listingid)
            await interaction.response.send_message(
                f"O anúncio **#{listingid}** foi retirado do mercado.", ephemeral=True
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="inventory", description="Consulte os itens que pertencem a você.")
    async def inventory(self, interaction: discord.Interaction):
        rows = await inventory(interaction.user.id)
        embed = discord.Embed(title="Inventário Mágico", color=embed_color("INVENTORY_PANEL_COLOR", discord.Color.blurple()))
        if rows:
            for item, quantity in rows:
                embed.add_field(name=discord.utils.escape_markdown(item), value=f"> Quantidade: **{quantity}**", inline=False)
        else:
            embed.description = "Seu inventário ainda está vazio. Visite o /marketplace."
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await init_market_db()
    await bot.add_cog(Market(bot))
