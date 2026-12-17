from __future__ import annotations

from datetime import datetime, timezone
import os

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, GALEAO, fmt

DAILY_REWARD = int(os.getenv("DAILY_REWARD_GALLEONS", "7"))
WEEKLY_REWARD = int(os.getenv("WEEKLY_REWARD_GALLEONS", "30"))
MONTHLY_REWARD = int(os.getenv("MONTHLY_REWARD_GALLEONS", "80"))
WEEKLY_ACTIVITY_DAYS = int(os.getenv("WEEKLY_ACTIVITY_DAYS", "3"))
MONTHLY_ACTIVITY_DAYS = int(os.getenv("MONTHLY_ACTIVITY_DAYS", "10"))
MAX_STREAK_BONUS = int(os.getenv("DAILY_STREAK_BONUS_MAX", "7"))


def periods(now: datetime | None = None) -> tuple[str, str, str, str]:
    """Return UTC day, ISO week, month and timestamp keys."""
    now = now or datetime.now(timezone.utc)
    iso = now.isocalendar()
    return (
        now.strftime("%Y-%m-%d"),
        f"{iso.year}-W{iso.week:02d}",
        now.strftime("%Y-%m"),
        now.isoformat(timespec="seconds"),
    )


async def init_rewards_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS reward_claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reward_type TEXT NOT NULL CHECK(reward_type IN ('daily','weekly','monthly')),
            period_key TEXT NOT NULL,
            amount INTEGER NOT NULL CHECK(amount > 0),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, reward_type, period_key)
        );
        CREATE TABLE IF NOT EXISTS reward_streaks (
            user_id INTEGER PRIMARY KEY,
            current_streak INTEGER NOT NULL DEFAULT 0 CHECK(current_streak >= 0),
            last_claim_day TEXT
        );
        """)
        await db.commit()


async def claim_reward(user_id: int, reward_type: str) -> dict:
    if reward_type not in {"daily", "weekly", "monthly"}:
        raise ValueError("Tipo de recompensa inválido.")

    day_key, week_key, month_key, stamp = periods()
    period_key = {"daily": day_key, "weekly": week_key, "monthly": month_key}[reward_type]
    base = {
        "daily": DAILY_REWARD,
        "weekly": WEEKLY_REWARD,
        "monthly": MONTHLY_REWARD,
    }[reward_type]
    if base <= 0:
        raise ValueError("Esta recompensa está temporariamente desativada.")

    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute(
            "INSERT OR IGNORE INTO accounts(user_id, bank) VALUES(?, ?)",
            (user_id, 100 * GALEAO),
        )

        cur = await db.execute(
            "SELECT 1 FROM reward_claims WHERE user_id=? AND reward_type=? AND period_key=?",
            (user_id, reward_type, period_key),
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta recompensa já foi resgatada no período atual.")

        if reward_type == "weekly":
            cur = await db.execute(
                "SELECT COUNT(*) FROM reward_claims WHERE user_id=? AND reward_type='daily' "
                "AND period_key BETWEEN ? AND ?",
                (user_id, f"{day_key[:4]}-01-01", day_key),
            )
            # Use the actual ISO week boundary rather than a rolling seven-day window.
            iso = datetime.now(timezone.utc).isocalendar()
            monday = datetime.fromisocalendar(iso.year, iso.week, 1).date().isoformat()
            cur = await db.execute(
                "SELECT COUNT(*) FROM reward_claims WHERE user_id=? AND reward_type='daily' "
                "AND period_key BETWEEN ? AND ?",
                (user_id, monday, day_key),
            )
            active_days = (await cur.fetchone())[0]
            if active_days < WEEKLY_ACTIVITY_DAYS:
                await db.rollback()
                raise ValueError(
                    f"A recompensa semanal exige {WEEKLY_ACTIVITY_DAYS} resgates diários "
                    f"nesta semana. Você tem {active_days}."
                )

        if reward_type == "monthly":
            month_start = f"{month_key}-01"
            cur = await db.execute(
                "SELECT COUNT(*) FROM reward_claims WHERE user_id=? AND reward_type='daily' "
                "AND period_key BETWEEN ? AND ?",
                (user_id, month_start, day_key),
            )
            active_days = (await cur.fetchone())[0]
            if active_days < MONTHLY_ACTIVITY_DAYS:
                await db.rollback()
                raise ValueError(
                    f"A recompensa mensal exige {MONTHLY_ACTIVITY_DAYS} resgates diários "
                    f"neste mês. Você tem {active_days}."
                )

        streak_bonus = 0
        if reward_type == "daily":
            cur = await db.execute(
                "SELECT current_streak,last_claim_day FROM reward_streaks WHERE user_id=?",
                (user_id,),
            )
            row = await cur.fetchone()
            previous_streak, last_day = row if row else (0, None)
            today = datetime.strptime(day_key, "%Y-%m-%d").date()
            if last_day:
                from datetime import date, timedelta
                previous_date = date.fromisoformat(last_day)
                if previous_date == today - timedelta(days=1):
                    streak = previous_streak + 1
                elif previous_date == today:
                    await db.rollback()
                    raise ValueError("A recompensa diária já foi resgatada hoje.")
                else:
                    streak = 1
            else:
                streak = 1
            # One extra Galeão for each consecutive day, capped by configuration.
            streak_bonus = min(max(streak - 1, 0), max(MAX_STREAK_BONUS, 0))
            await db.execute(
                "INSERT INTO reward_streaks(user_id,current_streak,last_claim_day) VALUES(?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET current_streak=excluded.current_streak,"
                "last_claim_day=excluded.last_claim_day",
                (user_id, streak, day_key),
            )
        else:
            streak = None

        total = (base + streak_bonus) * GALEAO
        await db.execute(
            "UPDATE accounts SET bank=bank+? WHERE user_id=?",
            (total, user_id),
        )
        await db.execute(
            "INSERT INTO reward_claims(user_id,reward_type,period_key,amount) VALUES(?,?,?,?)",
            (user_id, reward_type, period_key, total),
        )
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (user_id, f"reward_{reward_type}", total, f"Período {period_key}; sequência {streak or '-'}"),
        )
        await db.commit()

    return {
        "type": reward_type,
        "base": base * GALEAO,
        "bonus": streak_bonus * GALEAO,
        "total": total,
        "streak": streak,
        "period": period_key,
        "timestamp": stamp,
    }


class Rewards(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _claim(self, interaction: discord.Interaction, kind: str, title: str):
        try:
            result = await claim_reward(interaction.user.id, kind)
        except ValueError as exc:
            await interaction.response.send_message(
                f"🏦 **Gringotes — Câmara de Recompensas**\n{exc}",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"✨ {title} concedida",
            description=(
                "O registro foi validado pela contabilidade central de Gringotes. "
                "O crédito já foi lançado em sua conta bancária."
            ),
            color=discord.Color.gold(),
        )
        embed.add_field(name="Crédito-base", value=fmt(result["base"]), inline=True)
        if result["bonus"]:
            embed.add_field(name="Bônus de sequência", value=fmt(result["bonus"]), inline=True)
        embed.add_field(name="Total recebido", value=f"**{fmt(result['total'])}**", inline=False)
        if result["streak"] is not None:
            embed.add_field(name="Sequência diária", value=f"{result['streak']} dia(s)", inline=True)
        embed.add_field(name="Período", value=result["period"], inline=True)
        embed.set_footer(text="Uma concessão por período. Horário de referência: UTC.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="dailyreward", description="Resgate sua recompensa diária e mantenha sua sequência.")
    async def dailyreward(self, interaction: discord.Interaction):
        await self._claim(interaction, "daily", "Recompensa diária")

    @app_commands.command(name="weeklyreward", description="Resgate a recompensa semanal após cumprir a participação mínima.")
    async def weeklyreward(self, interaction: discord.Interaction):
        await self._claim(interaction, "weekly", "Recompensa semanal")

    @app_commands.command(name="monthlyreward", description="Resgate a recompensa mensal após cumprir a participação mínima.")
    async def monthlyreward(self, interaction: discord.Interaction):
        await self._claim(interaction, "monthly", "Recompensa mensal")

    @app_commands.command(name="rewards", description="Consulte as regras das recompensas de Gringotes.")
    async def rewards(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🏛️ Câmara de Recompensas de Gringotes",
            description="As recompensas são creditadas diretamente na conta bancária e registradas no extrato.",
            color=discord.Color.gold(),
        )
        embed.add_field(
            name="☀️ Diária",
            value=f"{DAILY_REWARD} Galeões de base, com bônus progressivo por sequência consecutiva.",
            inline=False,
        )
        embed.add_field(
            name="📜 Semanal",
            value=f"{WEEKLY_REWARD} Galeões após pelo menos {WEEKLY_ACTIVITY_DAYS} resgates diários na semana ISO atual.",
            inline=False,
        )
        embed.add_field(
            name="🌙 Mensal",
            value=f"{MONTHLY_REWARD} Galeões após pelo menos {MONTHLY_ACTIVITY_DAYS} resgates diários no mês UTC atual.",
            inline=False,
        )
        embed.set_footer(text="Períodos calculados em UTC para manter a mesma regra em todos os servidores.")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await init_rewards_db()
    await bot.add_cog(Rewards(bot))
