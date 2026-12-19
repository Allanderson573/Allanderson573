from __future__ import annotations

import os

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, MAX_MONEY, ensure, parse_amount
from presentation import embed_color


def is_owner(interaction: discord.Interaction) -> bool:
    try:
        owner = int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        owner = 0
    return bool(owner and interaction.user.id == owner)


async def init_estate_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS property_catalog(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            description TEXT NOT NULL,
            price INTEGER NOT NULL CHECK(price>0),
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
            created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS property_ownership(
            property_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            purchase_price INTEGER NOT NULL CHECK(purchase_price>0),
            purchased_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(property_id) REFERENCES property_catalog(id)
        );
        CREATE INDEX IF NOT EXISTS idx_property_owner ON property_ownership(user_id);
        """)
        await db.commit()


async def add_property(actor_id: int, name: str, description: str, price: int) -> int:
    name, description = name.strip(), description.strip()
    if not 4 <= len(name) <= 80 or not 20 <= len(description) <= 700:
        raise ValueError("Nome: 4–80 caracteres. Descrição: 20–700 caracteres.")
    if type(price) is not int or price <= 0 or price > MAX_MONEY:
        raise ValueError("O preço precisa ser um valor positivo em Nuques.")
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "INSERT INTO property_catalog(name,description,price,created_by) VALUES(?,?,?,?)",
            (name, description, price, actor_id),
        )
        property_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "property_created", property_id, f"{name}; preço={price}"),
        )
        await db.commit()
        return property_id


async def deactivate_property(actor_id: int, property_id: int) -> None:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT active FROM property_catalog WHERE id=?", (property_id,))
        row = await cur.fetchone()
        if row is None or row[0] == 0:
            await db.rollback()
            raise ValueError("Imóvel inexistente ou já desativado.")
        await db.execute("UPDATE property_catalog SET active=0 WHERE id=?", (property_id,))
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "property_deactivated", property_id, "Imóvel retirado do catálogo; escritura preservada."),
        )
        await db.commit()


async def list_properties():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT p.id,p.name,p.description,p.price,o.user_id FROM property_catalog p "
            "LEFT JOIN property_ownership o ON o.property_id=p.id "
            "WHERE p.active=1 ORDER BY p.id DESC LIMIT 25"
        )
        return await cur.fetchall()


async def buy_property(user_id: int, property_id: int, operation_key: str) -> int:
    if not operation_key:
        raise ValueError("A operação não possui identificador de segurança.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT 1 FROM transactions WHERE operation_key=? LIMIT 1", (operation_key,)
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        cur = await db.execute(
            "SELECT price,name,active FROM property_catalog WHERE id=?", (property_id,)
        )
        item = await cur.fetchone()
        if not item or item[2] != 1:
            await db.rollback()
            raise ValueError("Imóvel indisponível ou inexistente.")
        price, name, _ = item
        cur = await db.execute("SELECT 1 FROM property_ownership WHERE property_id=?", (property_id,))
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Este imóvel já possui titular.")
        await ensure(db, user_id)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (user_id,))
        if (await cur.fetchone())[0] < price:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para adquirir o imóvel.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (price, user_id))
        await db.execute(
            "INSERT INTO property_ownership(property_id,user_id,purchase_price) VALUES(?,?,?)",
            (property_id, user_id, price),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (user_id, "compra_imovel", price, f"Imóvel #{property_id}: {name}", operation_key),
        )
        await db.commit()
        return price


async def owned_properties(user_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT p.id,p.name,p.description,o.purchase_price,o.purchased_at "
            "FROM property_ownership o JOIN property_catalog p ON p.id=o.property_id "
            "WHERE o.user_id=? ORDER BY o.purchased_at DESC LIMIT 25", (user_id,),
        )
        return await cur.fetchall()


class Estate(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="properties", description="Consulte o catálogo global de propriedades mágicas.")
    async def properties(self, interaction: discord.Interaction):
        rows = await list_properties()
        embed = discord.Embed(
            title="🏰 Registro Imobiliário de Gringotes",
            description="Propriedades disponíveis na economia global. Preços definidos pela administração.",
            color=embed_color("PROPERTY_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for property_id, name, description, price, owner in rows:
            state = f"Titular: <@{owner}>" if owner else "Disponível para aquisição"
            embed.add_field(
                name=f"#{property_id} · {name}",
                value=f"{description[:500]}\n> Preço: **{price:,} Nuques**\n> {state}",
                inline=False,
            )
        if not rows:
            embed.description += "\nNenhum imóvel foi cadastrado."
        await interaction.response.send_message(embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="myproperties", description="Consulte suas escrituras e propriedades.")
    async def myproperties(self, interaction: discord.Interaction):
        rows = await owned_properties(interaction.user.id)
        embed = discord.Embed(
            title="📜 Escrituras do Titular",
            description="Registro de propriedades vinculadas à sua conta global.",
            color=embed_color("MYPROPERTY_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for property_id, name, description, price, purchased_at in rows:
            embed.add_field(
                name=f"Imóvel #{property_id} · {name}",
                value=f"{description[:400]}\n> Aquisição: **{price:,} Nuques**\n> Registro: {purchased_at}",
                inline=False,
            )
        if not rows:
            embed.description += "\nVocê ainda não possui propriedades registradas."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="propertyadd", description="Proprietário: cadastre um imóvel no mercado mágico.")
    async def propertyadd(self, interaction: discord.Interaction, name: str, description: str, price: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            amount = parse_amount(price)
            property_id = await add_property(interaction.user.id, name, description, amount)
        except (ValueError, aiosqlite.IntegrityError) as exc:
            message = "Já existe um imóvel com esse nome." if isinstance(exc, aiosqlite.IntegrityError) else str(exc)
            await interaction.response.send_message(message, ephemeral=True)
            return
        await interaction.response.send_message(f"Imóvel **#{property_id}** cadastrado por **{amount:,} Nuques**.", ephemeral=True)

    @app_commands.command(name="propertyremove", description="Proprietário: retire um imóvel do catálogo sem apagar escrituras.")
    async def propertyremove(self, interaction: discord.Interaction, propertyid: app_commands.Range[int, 1]):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            await deactivate_property(interaction.user.id, propertyid)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Imóvel **#{propertyid}** desativado. O histórico de titularidade foi preservado.", ephemeral=True)

    @app_commands.command(name="buyproperty", description="Adquira uma propriedade disponível em Gringotes.")
    async def buyproperty(self, interaction: discord.Interaction, propertyid: app_commands.Range[int, 1]):
        try:
            price = await buy_property(interaction.user.id, propertyid, str(interaction.id))
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(
            f"Escritura registrada. O imóvel **#{propertyid}** agora pertence a você.\n> Valor debitado: **{price:,} Nuques**",
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await init_estate_db()
    await bot.add_cog(Estate(bot))
