from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
import random

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands, tasks

from database import DB, ensure as ensure_account, credit_account, fmt
from presentation import embed_color
from config import env_int

DEPARTMENTS = {
    "banking": {
        "name": "Departamento Bancário", "emoji": "🏦",
        "titles": ["Aspirante de Gringotes", "Escrivão dos Galeões", "Guardião de Registros",
                   "Oficial dos Cofres", "Mestre de Operações Bancárias", "Supervisor da Tesouraria",
                   "Alto Administrador dos Cofres", "Grão-Mestre Bancário"],
        "salaries": [10, 16, 24, 34, 48, 65, 85, 110],
        "tasks": ["Conferir um livro-caixa encantado", "Organizar registros de depósitos",
                  "Auxiliar no atendimento de um titular", "Verificar a documentação de um cofre"],
    },
    "maintenance": {
        "name": "Departamento de Manutenção", "emoji": "🛠️",
        "titles": ["Aprendiz de Reparos Mágicos", "Auxiliar de Conservação", "Artífice de Gringotes",
                   "Restaurador de Cofres", "Mestre dos Encantamentos", "Supervisor de Conservação",
                   "Guardião das Estruturas", "Grão-Mestre da Manutenção"],
        "salaries": [10, 17, 25, 36, 50, 68, 88, 115],
        "tasks": ["Reparar uma fechadura encantada", "Inspecionar um corredor subterrâneo",
                  "Restaurar um mecanismo de cofre", "Reforçar um selo de proteção"],
    },
    "services": {
        "name": "Departamento de Serviços", "emoji": "📜",
        "titles": ["Aspirante de Serviços", "Mensageiro de Gringotes", "Agente de Atendimento",
                   "Oficial de Correspondências", "Especialista em Serviços Mágicos",
                   "Supervisor de Atendimento", "Alto Oficial de Serviços", "Grão-Mestre de Serviços"],
        "salaries": [9, 15, 23, 33, 47, 64, 84, 110],
        "tasks": ["Entregar uma correspondência selada", "Registrar uma solicitação de cliente",
                  "Transportar documentos entre departamentos", "Preparar um atendimento especial"],
    },
}

# Requisitos cumulativos por nível atual. A promoção é sempre individual por departamento.
REQUIREMENTS = {
    2: (250, 10), 3: (650, 25), 4: (1300, 45), 5: (2300, 75),
    6: (3700, 115), 7: (5600, 165), 8: (8000, 230),
}
COOLDOWN_HOURS = env_int("CAREER_COOLDOWN_HOURS", 4, 1, 168)
WARNING_DAYS = env_int("CAREER_WARNING_DAYS", 7, 1, 90)
SUSPENSION_DAYS = max(WARNING_DAYS + 1, env_int("CAREER_SUSPENSION_DAYS", 14, 2, 180))
JUSTIFICATION_MAX_DAYS = env_int("CAREER_JUSTIFICATION_MAX_DAYS", 14, 1, 30)
OWNER_ID = env_int("BOT_OWNER_ID", 0, 0, 9_223_372_036_854_775_807)


async def init_career_db():
    async with aiosqlite.connect(DB) as db:
        await db.execute("PRAGMA foreign_keys=ON")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS careers (
                user_id INTEGER NOT NULL,
                department TEXT NOT NULL,
                level INTEGER NOT NULL DEFAULT 1 CHECK(level BETWEEN 1 AND 8),
                xp INTEGER NOT NULL DEFAULT 0 CHECK(xp >= 0),
                completed INTEGER NOT NULL DEFAULT 0 CHECK(completed >= 0),
                performance INTEGER NOT NULL DEFAULT 100 CHECK(performance BETWEEN 0 AND 100),
                status TEXT NOT NULL DEFAULT 'active'
                    CHECK(status IN ('active','suspended','dismissed')),
                last_work_at TEXT,
                last_activity_at TEXT,
                absence_stage INTEGER NOT NULL DEFAULT 0 CHECK(absence_stage BETWEEN 0 AND 2),
                last_justification_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(user_id, department)
            )
        """)
        columns = {row[1] for row in await (await db.execute("PRAGMA table_info(careers)")).fetchall()}
        if "last_activity_at" not in columns:
            await db.execute("ALTER TABLE careers ADD COLUMN last_activity_at TEXT")
        if "absence_stage" not in columns:
            await db.execute("ALTER TABLE careers ADD COLUMN absence_stage INTEGER NOT NULL DEFAULT 0")
        if "last_justification_at" not in columns:
            await db.execute("ALTER TABLE careers ADD COLUMN last_justification_at TEXT")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS career_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                department TEXT NOT NULL,
                event TEXT NOT NULL,
                details TEXT NOT NULL,
                actor_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def ensure_career(db, user_id: int, department: str):
    await db.execute(
        "INSERT OR IGNORE INTO careers(user_id, department) VALUES(?, ?)",
        (user_id, department),
    )


async def fetch_career(user_id: int, department: str):
    async with aiosqlite.connect(DB) as db:
        await ensure_career(db, user_id, department)
        await db.commit()
        cur = await db.execute(
            "SELECT level,xp,completed,performance,status,last_work_at "
            "FROM careers WHERE user_id=? AND department=?",
            (user_id, department),
        )
        return await cur.fetchone()


def _parse_utc_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


async def do_work(user_id: int, department: str):
    if department not in DEPARTMENTS:
        raise ValueError('Departamento inválido.')
    now = datetime.now(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure_account(db, user_id)
        await ensure_career(db, user_id, department)
        cur = await db.execute(
            "SELECT level,status,last_work_at FROM careers WHERE user_id=? AND department=?",
            (user_id, department),
        )
        level, status, last_work = await cur.fetchone()
        if status != "active":
            await db.rollback()
            raise ValueError("Seu vínculo neste departamento não está ativo. Consulte seu registro profissional.")
        if last_work:
            previous = _parse_utc_timestamp(last_work)
            remaining = timedelta(hours=COOLDOWN_HOURS) - (now - previous)
            if remaining.total_seconds() > 0:
                await db.rollback()
                minutes = int(remaining.total_seconds() // 60) + 1
                raise ValueError(f"Novo expediente disponível em aproximadamente {minutes} minuto(s).")
        info = DEPARTMENTS[department]
        salary = info["salaries"][level - 1] * 493
        xp_gain = 60 + (level - 1) * 10
        task = random.choice(info["tasks"])
        stamp = now.isoformat(timespec="seconds")
        await credit_account(db, user_id, "bank", salary)
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
            (user_id, "career_salary", salary, f"{department}: {task}"),
        )
        await db.execute(
            "UPDATE careers SET xp=xp+?,completed=completed+1,performance=MIN(100,performance+1),"
            "last_work_at=?,last_activity_at=?,absence_stage=0,updated_at=CURRENT_TIMESTAMP "
            "WHERE user_id=? AND department=?",
            (xp_gain, stamp, stamp, user_id, department),
        )
        await db.execute(
            "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
            (user_id, department, "work", f"{task}; salário {salary} nuques; +{xp_gain} XP"),
        )
        await db.commit()
        return level, salary, xp_gain, task


async def promote_user(user_id: int, department: str):
    if department not in DEPARTMENTS:
        raise ValueError('Departamento inválido.')
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT level,xp,completed,performance,status FROM careers WHERE user_id=? AND department=?",
            (user_id, department),
        )
        row = await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("Você ainda não iniciou esta carreira. Consulte /careers e realize seu primeiro expediente.")
        level, xp, completed, performance, status = row
        if status != "active":
            await db.rollback()
            raise ValueError("A promoção exige vínculo profissional ativo.")
        if level >= 8:
            await db.rollback()
            raise ValueError("Você já alcançou o posto máximo deste departamento.")
        next_level = level + 1
        required_xp, required_shifts = REQUIREMENTS[next_level]
        if xp < required_xp or completed < required_shifts or performance < 85:
            await db.rollback()
            raise ValueError(
                f"Requisitos pendentes para o próximo cargo: {required_xp} XP, "
                f"{required_shifts} expedientes e desempenho mínimo de 85%. "
                f"Seu registro: {xp} XP, {completed} expedientes e {performance}% de desempenho."
            )
        await db.execute(
            "UPDATE careers SET level=?,updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND department=?",
            (next_level, user_id, department),
        )
        await db.execute(
            "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
            (user_id, department, "promotion", f"Promoção para {DEPARTMENTS[department]['titles'][next_level - 1]}"),
        )
        await db.commit()
        return next_level


async def change_status(actor_id: int, target_id: int, department: str, action: str, reason: str):
    if department not in DEPARTMENTS:
        raise ValueError('Departamento inválido.')
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 300:
        raise ValueError('Informe um motivo com até 300 caracteres.')
    allowed = {'suspend': 'suspended', 'reinstate': 'active', 'dismiss': 'dismissed', 'warn': None}
    if action not in allowed:
        raise ValueError('Ação inválida.')
    async with aiosqlite.connect(DB) as db:
        await db.execute('BEGIN IMMEDIATE')
        await ensure_career(db, target_id, department)
        if action == 'warn':
            await db.execute(
                'UPDATE careers SET performance=MAX(0,performance-10),updated_at=CURRENT_TIMESTAMP '
                'WHERE user_id=? AND department=?', (target_id, department)
            )
        elif action == "reinstate":
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            await db.execute(
                "UPDATE careers SET status='active',last_activity_at=?,absence_stage=0,"
                "updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND department=?",
                (stamp, target_id, department),
            )
        else:
            await db.execute(
                'UPDATE careers SET status=?,updated_at=CURRENT_TIMESTAMP WHERE user_id=? AND department=?',
                (allowed[action], target_id, department),
            )
        await db.execute(
            'INSERT INTO career_history(user_id,department,event,details,actor_id) VALUES(?,?,?,?,?)',
            (target_id, department, action, reason.strip(), actor_id),
        )
        await db.commit()


async def justify_absence(user_id: int, department: str, days: int, reason: str):
    if department not in DEPARTMENTS:
        raise ValueError("Departamento inválido.")
    if type(days) is not int or days < 1 or days > JUSTIFICATION_MAX_DAYS:
        raise ValueError(f"A justificativa deve cobrir de 1 a {JUSTIFICATION_MAX_DAYS} dias.")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 300:
        raise ValueError("Informe um motivo com até 300 caracteres.")
    now = datetime.now(timezone.utc)
    until = now + timedelta(days=days)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await ensure_career(db, user_id, department)
        cur = await db.execute(
            "SELECT status,last_justification_at FROM careers WHERE user_id=? AND department=?",
            (user_id, department),
        )
        status, last_justified = await cur.fetchone()
        if status != "active":
            await db.rollback()
            raise ValueError("A justificativa só pode ser registrada em um vínculo ativo.")
        if last_justified and now - _parse_utc_timestamp(last_justified) < timedelta(days=30):
            await db.rollback()
            raise ValueError("Você já utilizou uma justificativa nos últimos 30 dias.")
        stamp = now.isoformat(timespec="seconds")
        until_stamp = until.isoformat(timespec="seconds")
        await db.execute(
            "UPDATE careers SET last_activity_at=?,last_justification_at=?,updated_at=CURRENT_TIMESTAMP "
            "WHERE user_id=? AND department=?",
            (until_stamp, stamp, user_id, department),
        )
        await db.execute(
            "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
            (user_id, department, "justification", f"Ausência justificada por {days} dia(s), até {until_stamp}. Motivo: {reason.strip()}"),
        )
        await db.commit()
    return until


async def apply_absence_discipline(now: datetime | None = None):
    now = now or datetime.now(timezone.utc)
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("O horário de referência precisa conter fuso horário.")
    now = now.astimezone(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT user_id,department,last_activity_at,absence_stage FROM careers "
            "WHERE status='active' AND last_activity_at IS NOT NULL"
        )
        rows = await cur.fetchall()
        for user_id, department, last_activity, stage in rows:
            inactive_days = (now - _parse_utc_timestamp(last_activity)).total_seconds() / 86400
            if inactive_days >= SUSPENSION_DAYS and stage < 2:
                if stage < 1:
                    await db.execute(
                        "UPDATE careers SET performance=MAX(0,performance-10) WHERE user_id=? AND department=?",
                        (user_id, department),
                    )
                    await db.execute(
                        "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
                        (user_id, department, "absence_warning", f"Advertência automática após {WARNING_DAYS} dias sem expediente."),
                    )
                await db.execute(
                    "UPDATE careers SET status='suspended',absence_stage=2,updated_at=CURRENT_TIMESTAMP "
                    "WHERE user_id=? AND department=?",
                    (user_id, department),
                )
                await db.execute(
                    "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
                    (user_id, department, "absence_suspension", f"Suspensão automática após {SUSPENSION_DAYS} dias sem expediente e sem justificativa válida."),
                )
            elif inactive_days >= WARNING_DAYS and stage < 1:
                await db.execute(
                    "UPDATE careers SET performance=MAX(0,performance-10),absence_stage=1,updated_at=CURRENT_TIMESTAMP "
                    "WHERE user_id=? AND department=?",
                    (user_id, department),
                )
                await db.execute(
                    "INSERT INTO career_history(user_id,department,event,details) VALUES(?,?,?,?)",
                    (user_id, department, "absence_warning", f"Advertência automática após {WARNING_DAYS} dias sem expediente."),
                )
        await db.commit()



class Careers(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        if not self.absence_monitor.is_running():
            self.absence_monitor.start()

    def cog_unload(self):
        self.absence_monitor.cancel()

    @tasks.loop(hours=24)
    async def absence_monitor(self):
        await apply_absence_discipline()

    @app_commands.command(name="careers", description="Consulte os três departamentos e suas hierarquias.")
    async def careers(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🏛️ Quadro de Carreiras de Gringotes",
            description="Três departamentos, três trajetórias independentes. Você pode evoluir nos três.",
            color=embed_color("CAREERS_PANEL_COLOR", discord.Color.gold()),
        )
        for key, info in DEPARTMENTS.items():
            embed.add_field(
                name=f"{info['emoji']} {info['name']}",
                value=f"Entrada: **{info['titles'][0]}**\nTopo: **{info['titles'][-1]}**\n"
                      f"Faixa salarial: **{info['salaries'][0]}–{info['salaries'][-1]} Galeões** por expediente",
                inline=False,
            )
        embed.set_footer(text="Promoções exigem experiência, expedientes e mérito.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="career", description="Consulte seu cargo, experiência e situação profissional.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def career(self, interaction: discord.Interaction, department: app_commands.Choice[str]):
        level, xp, completed, performance, status, last_work = await fetch_career(interaction.user.id, department.value)
        info = DEPARTMENTS[department.value]
        next_level = min(level + 1, 8)
        if level < 8:
            req_xp, req_shifts = REQUIREMENTS[next_level]
            progress = f"Próxima promoção: {req_xp} XP e {req_shifts} expedientes."
        else:
            progress = "Você alcançou o posto máximo desta carreira."
        embed = discord.Embed(
            title=f"{info['emoji']} {info['name']}",
            description=f"**{info['titles'][level - 1]}**\nSituação: **{status.upper()}**",
            color=embed_color("CAREER_PANEL_COLOR", discord.Color.gold()),
        )
        embed.add_field(name="Experiência", value=f"{xp:,} XP", inline=True)
        embed.add_field(name="Expedientes", value=str(completed), inline=True)
        embed.add_field(name="Desempenho", value=f"{performance}%", inline=True)
        embed.add_field(name="Salário por expediente", value=f"{info['salaries'][level - 1]} Galeões", inline=True)
        embed.add_field(name="Progressão", value=progress, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="work", description="Cumpra um expediente em um dos três departamentos.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def work(self, interaction: discord.Interaction, department: app_commands.Choice[str]):
        try:
            level, salary, xp, task = await do_work(interaction.user.id, department.value)
            info = DEPARTMENTS[department.value]
            embed = discord.Embed(
                title="📜 Expediente concluído",
                description=f"{info['emoji']} **{info['name']}**\n{task}.",
                color=embed_color("WORK_PANEL_COLOR", discord.Color.green()),
            )
            embed.add_field(name="Cargo", value=info["titles"][level - 1], inline=True)
            embed.add_field(name="Pagamento", value=fmt(salary), inline=True)
            embed.add_field(name="Experiência", value=f"+{xp} XP", inline=True)
            embed.set_footer(text=f"Novo expediente neste departamento em {COOLDOWN_HOURS} horas.")
            await interaction.response.send_message(embed=embed, ephemeral=True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="promotion", description="Verifique os requisitos e solicite sua promoção.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def promotion(self, interaction: discord.Interaction, department: app_commands.Choice[str]):
        try:
            level = await promote_user(interaction.user.id, department.value)
            info = DEPARTMENTS[department.value]
            await interaction.response.send_message(
                f"🎖️ Promoção conquistada! Seu novo cargo é **{info['titles'][level - 1]}**.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="workhistory", description="Consulte seu histórico profissional.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def workhistory(self, interaction: discord.Interaction, department: app_commands.Choice[str]):
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT event,details,created_at FROM career_history "
                "WHERE user_id=? AND department=? ORDER BY id DESC LIMIT 10",
                (interaction.user.id, department.value),
            )
            rows = await cur.fetchall()
        if not rows:
            await interaction.response.send_message("Ainda não há registros nesta carreira.", ephemeral=True)
            return
        embed = discord.Embed(title="📚 Histórico profissional", color=embed_color("WORK_HISTORY_PANEL_COLOR", discord.Color.blurple()))
        for event, details, created in rows:
            embed.add_field(name=f"{event} · {created}", value=details, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="staffrecords", description="Proprietário: consulte o histórico profissional de um titular.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def staffrecords(
        self, interaction: discord.Interaction, member: discord.User,
        department: app_commands.Choice[str],
    ):
        if not OWNER_ID or interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "Apenas o proprietário global pode consultar registros de outros titulares.",
                ephemeral=True,
            )
            return
        level, xp, completed, performance, status, last_work = await fetch_career(member.id, department.value)
        async with aiosqlite.connect(DB) as db:
            cur = await db.execute(
                "SELECT event,details,created_at FROM career_history "
                "WHERE user_id=? AND department=? ORDER BY id DESC LIMIT 10",
                (member.id, department.value),
            )
            rows = await cur.fetchall()
        info = DEPARTMENTS[department.value]
        embed = discord.Embed(
            title=f"🔏 Registro funcional • {info['name']}",
            description=f"Titular: {member.mention}\nCargo: **{info['titles'][level - 1]}**\n"
                        f"Situação: **{status.upper()}**",
            color=embed_color("STAFF_RECORDS_PANEL_COLOR", discord.Color.dark_gold()),
        )
        embed.add_field(name="Experiência", value=f"{xp:,} XP", inline=True)
        embed.add_field(name="Expedientes", value=str(completed), inline=True)
        embed.add_field(name="Desempenho", value=f"{performance}%", inline=True)
        if rows:
            for event, details, created in rows:
                embed.add_field(name=f"{event} • {created}", value=details[:900], inline=False)
        else:
            embed.add_field(name="Histórico", value="Nenhum evento registrado.", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="justifyabsence", description="Registre uma justificativa temporária de ausência.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    async def justifyabsence(
        self, interaction: discord.Interaction, department: app_commands.Choice[str],
        days: app_commands.Range[int, 1, JUSTIFICATION_MAX_DAYS], reason: str,
    ):
        try:
            until = await justify_absence(interaction.user.id, department.value, days, reason)
            await interaction.response.send_message(
                f"📜 Justificativa registrada no histórico de {DEPARTMENTS[department.value]['name']}. "
                f"A proteção contra sanções por ausência ficará válida até {until:%d/%m/%Y}.",
                ephemeral=True,
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)

    @app_commands.command(name="staffdiscipline", description="Proprietário: advirta, suspenda, reintegre ou demita por departamento.")
    @app_commands.choices(department=[
        app_commands.Choice(name="Departamento Bancário", value="banking"),
        app_commands.Choice(name="Departamento de Manutenção", value="maintenance"),
        app_commands.Choice(name="Departamento de Serviços", value="services"),
    ])
    @app_commands.choices(action=[
        app_commands.Choice(name="Suspender", value="suspend"),
        app_commands.Choice(name="Reintegrar", value="reinstate"),
        app_commands.Choice(name="Demitir", value="dismiss"),
        app_commands.Choice(name="Advertir", value="warn"),
    ])
    async def staffdiscipline(
        self, interaction: discord.Interaction, member: discord.User,
        department: app_commands.Choice[str], action: app_commands.Choice[str], reason: str,
    ):
        if not OWNER_ID or interaction.user.id != OWNER_ID:
            await interaction.response.send_message("Apenas o proprietário configurado pode administrar vínculos profissionais.", ephemeral=True)
            return
        try:
            await change_status(interaction.user.id, member.id, department.value, action.value, reason)
            await interaction.response.send_message(
                f"Registro profissional de {member.mention} atualizado: **{action.name}**. Motivo: {reason}",
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)


async def setup(bot: commands.Bot):
    await init_career_db()
    await bot.add_cog(Careers(bot))
