import os
import re

import aiosqlite
import discord

from database import DB

_global_color: int | None = None


async def init_presentation() -> None:
    """Load the persisted global embed color before extensions are initialized."""
    global _global_color
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cur = await db.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key='global_embed_color'"
        )
        row = await cur.fetchone()
        await db.commit()
    _global_color = int(row[0], 16) if row and re.fullmatch(r"[0-9a-fA-F]{6}", row[0]) else None


async def set_global_color(actor_id: int, value: str) -> str:
    """Persist one consistent RGB color for every Gringotts embed."""
    global _global_color
    raw = value.strip().removeprefix("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", raw):
        raise ValueError("Informe uma cor hexadecimal RGB válida, por exemplo #DAA520.")
    color_value = int(raw, 16)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute(
            "INSERT INTO app_settings(setting_key,setting_value,updated_at) "
            "VALUES('global_embed_color',?,CURRENT_TIMESTAMP) "
            "ON CONFLICT(setting_key) DO UPDATE SET "
            "setting_value=excluded.setting_value,updated_at=CURRENT_TIMESTAMP",
            (raw.upper(),),
        )
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (actor_id, actor_id, "settings", color_value, f"Cor global dos painéis alterada para #{raw.upper()}"),
        )
        await db.commit()
    _global_color = color_value
    return f"#{raw.upper()}"


async def reset_global_color(actor_id: int) -> None:
    """Remove the global override and return to each panel's configured fallback."""
    global _global_color
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute(
            "DELETE FROM app_settings WHERE setting_key='global_embed_color'"
        )
        await db.execute(
            "INSERT INTO audit(admin_id,target_id,account,delta,reason) VALUES(?,?,?,?,?)",
            (actor_id, actor_id, "settings", 0, "Cor global dos painéis restaurada para os padrões individuais"),
        )
        await db.commit()
    _global_color = None


def embed_color(setting: str, fallback: discord.Color) -> discord.Color:
    """Use the owner-selected global color, otherwise the panel's configured fallback."""
    if _global_color is not None:
        return discord.Color(_global_color)
    raw = os.getenv(setting, "").strip().removeprefix("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", raw):
        return discord.Color(int(raw, 16))
    return fallback
