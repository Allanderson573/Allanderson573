from __future__ import annotations

import os

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, ensure, fmt, GALEAO, MAX_MONEY
from presentation import embed_color


def owner_id() -> int:
    try:
        return int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        return 0


def is_owner(interaction: discord.Interaction) -> bool:
    configured = owner_id()
    return bool(configured and interaction.user.id == configured)


async def init_catalog_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS shop_catalog (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                price INTEGER NOT NULL CHECK(price > 0),
                stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
                active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_shop_catalog_active ON shop_catalog(active,id)")
        await db.commit()


async def catalog_items(limit: int = 25):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,name,description,price,stock FROM shop_catalog "
            "WHERE active=1 AND stock>0 ORDER BY id LIMIT ?",
            (max(1, min(limit, 50)),),
        )
        return await cur.fetchall()


async def add_catalog_item(actor_id: int, name: str, description: str, price_galleons: int, stock: int) -> int:
    name, description = name.strip(), description.strip()
    if not 2 <= len(name) <= 60:
        raise ValueError("O nome do produto deve ter entre 2 e 60 caracteres.")
    if not 5 <= len(description) <= 300:
        raise ValueError("A descrição deve ter entre 5 e 300 caracteres.")
    if type(price_galleons) is not int or not 1 <= price_galleons <= 1_000_000:
        raise ValueError("O preço deve ficar entre 1 e 1.000.000 Galeões.")
    if type(stock) is not int or not 0 <= stock <= 1_000_000:
        raise ValueError("O estoque deve ficar entre 0 e 1.000.000 unidades.")
    price = price_galleons * GALEAO
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        try:
            cur = await db.execute(
                "INSERT INTO shop_catalog(name,description,price,stock,created_by) VALUES(?,?,?,?,?)",
                (name, description, price, stock, actor_id),
            )
        except aiosqlite.IntegrityError:
            await db.rollback()
            raise ValueError("Já existe um produto com esse nome no catálogo.") from None
        item_id = cur.lastrowid
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (actor_id, item_id, "catalogo", stock, f"Produto criado: {name}; preço: {price} Nuques"),
        )
        await db.commit()
        return item_id


async def restock_catalog_item(actor_id: int, item_id: int, quantity: int) -> int:
    if type(quantity) is not int or not 1 <= quantity <= 1_000_000:
        raise ValueError("A reposição deve ser de 1 a 1.000.000 unidades.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT name,stock FROM shop_catalog WHERE id=? AND active=1", (item_id,)
        )
        row = await cur.fetchone()
        if row is None:
            await db.rollback()
            raise ValueError("Produto não encontrado ou desativado.")
        name, current = row
        if current + quantity > 1_000_000:
            await db.rollback()
            raise ValueError("A reposição ultrapassaria o limite de estoque.")
        await db.execute(
            "UPDATE shop_catalog SET stock=stock+?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (quantity, item_id),
        )
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (actor_id, item_id, "catalogo", quantity, f"Reposição de estoque: {name}"),
        )
        await db.commit()
        return current + quantity


async def deactivate_catalog_item(actor_id: int, item_id: int) -> None:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT name FROM shop_catalog WHERE id=? AND active=1", (item_id,)
        )
        row = await cur.fetchone()
        if row is None:
            await db.rollback()
            raise ValueError("Produto não encontrado ou já desativado.")
        await db.execute(
            "UPDATE shop_catalog SET active=0,updated_at=CURRENT_TIMESTAMP WHERE id=?", (item_id,)
        )
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (actor_id, item_id, "catalogo", 0, f"Produto desativado: {row[0]}"),
        )
        await db.commit()


async def buy_catalog_item(buyer_id: int, item_id: int, quantity: int, operation_key: str):
    if type(quantity) is not int or not 1 <= quantity <= 100:
        raise ValueError("A quantidade deve ficar entre 1 e 100 unidades por compra.")
    if not operation_key:
        raise ValueError("Não foi possível identificar esta operação. Tente novamente.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT 1 FROM transactions WHERE operation_key=?", (operation_key,)
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta compra já foi processada.")
        cur = await db.execute(
            "SELECT name,price,stock FROM shop_catalog WHERE id=? AND active=1", (item_id,)
        )
        row = await cur.fetchone()
        if row is None:
            await db.rollback()
            raise ValueError("Produto não encontrado ou indisponível.")
        name, unit_price, stock = row
        if stock < quantity:
            await db.rollback()
            raise ValueError(f"Estoque insuficiente. Disponível: {stock} unidade(s).")
        total = unit_price * quantity
        if total > MAX_MONEY:
            await db.rollback()
            raise ValueError("O valor total excede o limite permitido.")
        await ensure(db, buyer_id)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (buyer_id,))
        balance = (await cur.fetchone())[0]
        if balance < total:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para esta compra.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (total, buyer_id))
        cur = await db.execute(
            "UPDATE shop_catalog SET stock=stock-?,updated_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND active=1 AND stock>=?",
            (quantity, item_id, quantity),
        )
        if cur.rowcount != 1:
            await db.rollback()
            raise ValueError("O estoque mudou durante a compra. Atualize a loja.")
        await db.execute(
            "INSERT INTO market_inventory(user_id,item_name,quantity) VALUES(?,?,?) "
            "ON CONFLICT(user_id,item_name) DO UPDATE SET quantity=quantity+excluded.quantity",
            (buyer_id, name, quantity),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (buyer_id, "compra_loja", total, f"Produto #{item_id}: {name}; quantidade: {quantity}", operation_key),
        )
        await db.commit()
        return name, quantity, total, stock - quantity


class Catalog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="catalogadd", description="Proprietário: cadastre um produto oficial na loja.")
    async def catalogadd(
        self, interaction: discord.Interaction, name: str,
        price: app_commands.Range[int, 1, 1000000],
        stock: app_commands.Range[int, 0, 1000000], description: str,
    ):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode administrar o catálogo.", ephemeral=True)
            return
        try:
            item_id = await add_catalog_item(interaction.user.id, name, description, price, stock)
            await interaction.response.send_message(
                f"Produto cadastrado na loja oficial.\n> Código: **#{item_id}**\n"
                f"> Preço: **{fmt(price * GALEAO)}**\n> Estoque inicial: **{stock}**",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="catalogstock", description="Proprietário: reponha o estoque de um produto oficial.")
    async def catalogstock(
        self, interaction: discord.Interaction, itemid: app_commands.Range[int, 1],
        quantity: app_commands.Range[int, 1, 1000000],
    ):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode administrar o estoque.", ephemeral=True)
            return
        try:
            stock = await restock_catalog_item(interaction.user.id, itemid, quantity)
            await interaction.response.send_message(
                f"Estoque atualizado.\n> Produto: **#{itemid}**\n> Estoque disponível: **{stock}**",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="catalogremove", description="Proprietário: retire um produto da loja oficial.")
    async def catalogremove(self, interaction: discord.Interaction, itemid: app_commands.Range[int, 1]):
        if not is_owner(interaction):
            await interaction.response.send_message("Apenas o proprietário global pode administrar o catálogo.", ephemeral=True)
            return
        try:
            await deactivate_catalog_item(interaction.user.id, itemid)
            await interaction.response.send_message(
                f"Produto **#{itemid}** desativado. O histórico de compras foi preservado.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="buyshopitem", description="Compre um produto oficial da loja de Gringotes.")
    async def buyshopitem(
        self, interaction: discord.Interaction, itemid: app_commands.Range[int, 1],
        quantity: app_commands.Range[int, 1, 100] = 1,
    ):
        try:
            name, bought, total, remaining = await buy_catalog_item(
                interaction.user.id, itemid, quantity, str(interaction.id)
            )
            await interaction.response.send_message(
                f"Compra oficial concluída!\n> Produto: **{discord.utils.escape_markdown(name)}**\n"
                f"> Quantidade: **{bought}**\n> Total: **{fmt(total)}**\n"
                f"> Estoque restante: **{remaining}**\n"
                "Os itens foram adicionados ao seu inventário e a operação consta no extrato.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)


async def setup(bot: commands.Bot):
    await init_catalog_db()
    await bot.add_cog(Catalog(bot))
