import os
import re

import discord


def embed_color(setting: str, fallback: discord.Color) -> discord.Color:
    """Read a per-panel RGB hex color; invalid values safely use the fallback."""
    raw = os.getenv(setting, "").strip().removeprefix("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", raw):
        return discord.Color(int(raw, 16))
    return fallback
