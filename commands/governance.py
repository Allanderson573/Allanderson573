from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, economy_report
from presentation import embed_color


def is_owner(interaction: discord.Interaction) -> bool:
    try:
        owner = int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        owner = 0
    return bool(owner and interaction.user.id == owner)


async def init_governance_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS reputation(
            user_id INTEGER PRIMARY KEY, score INTEGER NOT NULL DEFAULT 50 CHECK(score BETWEEN 0 AND 100),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS financial_cases(
            id INTEGER PRIMARY KEY AUTOINCREMENT, reporter_id INTEGER NOT NULL, target_id INTEGER,
            category TEXT NOT NULL, details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','investigating','resolved','dismissed')),
            decision TEXT NOT NULL DEFAULT '', reviewed_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_financial_cases_status ON financial_cases(status,id DESC);
        CREATE INDEX IF NOT EXISTS idx_financial_cases_reporter ON financial_cases(reporter_id,id DESC);
        CREATE TABLE IF NOT EXISTS case_appeals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER NOT NULL UNIQUE,
            appellant_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','accepted','rejected')),
            decision TEXT NOT NULL DEFAULT '',
            decided_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_case_appeals_status ON case_appeals(status,id DESC);
        CREATE TABLE IF NOT EXISTS governance_audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER NOT NULL, action TEXT NOT NULL,
            subject_id INTEGER, details TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS prophet_articles(
            id INTEGER PRIMARY KEY AUTOINCREMENT, author_id INTEGER NOT NULL,
            title TEXT NOT NULL, body TEXT NOT NULL, published_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS seasons(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','closed')),
            starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_season ON seasons(status) WHERE status='active';
        CREATE TABLE IF NOT EXISTS season_entries(
            season_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            points INTEGER NOT NULL DEFAULT 0 CHECK(points>=0),
            PRIMARY KEY(season_id,user_id)
        );
        """)
        entry_columns = {row[1] for row in await (await db.execute("PRAGMA table_info(season_entries)")).fetchall()}
        if "points" not in entry_columns:
            await db.execute("ALTER TABLE season_entries ADD COLUMN points INTEGER NOT NULL DEFAULT 0")
        await db.commit()


async def get_reputation(user_id: int) -> int:
    async with aiosqlite.connect(DB) as db:
        await db.execute("INSERT OR IGNORE INTO reputation(user_id,score) VALUES(?,50)", (user_id,))
        await db.commit()
        cur = await db.execute("SELECT score FROM reputation WHERE user_id=?", (user_id,))
        return (await cur.fetchone())[0]


async def adjust_reputation(actor_id: int, target_id: int, delta: int, reason: str) -> int:
    if type(delta) is not int or not -10 <= delta <= 10 or delta == 0:
        raise ValueError("A alteração precisa ficar entre -10 e +10 pontos, sem ser zero.")
    if not isinstance(reason, str) or not 10 <= len(reason.strip()) <= 300:
        raise ValueError("Informe uma justificativa entre 10 e 300 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute("INSERT OR IGNORE INTO reputation(user_id,score) VALUES(?,50)", (target_id,))
        await db.execute(
            "UPDATE reputation SET score=MIN(100,MAX(0,score+?)),updated_at=CURRENT_TIMESTAMP WHERE user_id=?",
            (delta, target_id),
        )
        cur = await db.execute("SELECT score FROM reputation WHERE user_id=?", (target_id,))
        score = (await cur.fetchone())[0]
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "reputation_adjustment", target_id, f"{delta:+d}; {reason.strip()}; resultado={score}"),
        )
        await db.commit()
        return score


async def create_case(reporter_id: int, target_id: int | None, category: str, details: str) -> int:
    category, details = category.strip(), details.strip()
    if not 4 <= len(category) <= 60 or not 30 <= len(details) <= 1500:
        raise ValueError("Categoria: 4–60 caracteres. Relato: 30–1.500 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT COUNT(*) FROM financial_cases WHERE reporter_id=? AND status IN ('open','investigating')",
            (reporter_id,),
        )
        if (await cur.fetchone())[0] >= 5:
            await db.rollback()
            raise ValueError("Você já possui cinco denúncias em análise.")
        cur = await db.execute(
            "INSERT INTO financial_cases(reporter_id,target_id,category,details) VALUES(?,?,?,?)",
            (reporter_id, target_id, category, details),
        )
        case_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (reporter_id, "case_reported", case_id, category),
        )
        await db.commit()
        return case_id


async def list_cases(status: str = "all", limit: int = 20):
    limit = max(1, min(int(limit), 50))
    async with aiosqlite.connect(DB) as db:
        if status == "all":
            cur = await db.execute(
                "SELECT id,reporter_id,target_id,category,status,created_at FROM financial_cases ORDER BY id DESC LIMIT ?",
                (limit,),
            )
        else:
            cur = await db.execute(
                "SELECT id,reporter_id,target_id,category,status,created_at FROM financial_cases WHERE status=? ORDER BY id DESC LIMIT ?",
                (status, limit),
            )
        return await cur.fetchall()


async def case_detail(case_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,reporter_id,target_id,category,details,status,decision,reviewed_by,created_at,updated_at "
            "FROM financial_cases WHERE id=?", (case_id,),
        )
        return await cur.fetchone()


async def update_case(actor_id: int, case_id: int, status: str, decision: str) -> None:
    if status not in {"investigating", "resolved", "dismissed"}:
        raise ValueError("Situação inválida.")
    decision = decision.strip()
    if not 10 <= len(decision) <= 500:
        raise ValueError("A decisão precisa ter entre 10 e 500 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT status FROM financial_cases WHERE id=?", (case_id,))
        row = await cur.fetchone()
        if row is None or row[0] in {"resolved", "dismissed"}:
            await db.rollback()
            raise ValueError("Caso inexistente ou já encerrado.")
        await db.execute(
            "UPDATE financial_cases SET status=?,decision=?,reviewed_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (status, decision, actor_id, case_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "case_status_changed", case_id, f"{status}; {decision}"),
        )
        await db.commit()


async def create_appeal(user_id: int, case_id: int, reason: str) -> int:
    reason = reason.strip()
    if not 30 <= len(reason) <= 1000:
        raise ValueError("A justificativa do recurso precisa ter entre 30 e 1.000 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT reporter_id,status FROM financial_cases WHERE id=?", (case_id,)
        )
        case = await cur.fetchone()
        if not case or case[0] != user_id or case[1] not in {"resolved", "dismissed"}:
            await db.rollback()
            raise ValueError("Somente o denunciante de um caso encerrado pode apresentar recurso.")
        cur = await db.execute("SELECT 1 FROM case_appeals WHERE case_id=?", (case_id,))
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Este protocolo já possui um recurso registrado.")
        cur = await db.execute(
            "INSERT INTO case_appeals(case_id,appellant_id,reason) VALUES(?,?,?)",
            (case_id, user_id, reason),
        )
        appeal_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (user_id, "case_appeal_submitted", case_id, reason),
        )
        await db.commit()
        return appeal_id


async def list_appeals():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,case_id,appellant_id,reason,status,decision FROM case_appeals "
            "ORDER BY id DESC LIMIT 30"
        )
        return await cur.fetchall()


async def decide_appeal(actor_id: int, case_id: int, accepted: bool, decision: str) -> None:
    decision = decision.strip()
    if not 20 <= len(decision) <= 700:
        raise ValueError("A decisão precisa ter entre 20 e 700 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT id,status FROM case_appeals WHERE case_id=?", (case_id,)
        )
        appeal = await cur.fetchone()
        if not appeal or appeal[1] != "pending":
            await db.rollback()
            raise ValueError("Recurso inexistente ou já analisado.")
        status = "accepted" if accepted else "rejected"
        await db.execute(
            "UPDATE case_appeals SET status=?,decision=?,decided_by=? WHERE id=?",
            (status, decision, actor_id, appeal[0]),
        )
        if accepted:
            await db.execute(
                "UPDATE financial_cases SET status='investigating',decision=?,reviewed_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (f"Reaberto após recurso: {decision}", actor_id, case_id),
            )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "case_appeal_decided", case_id, f"{status}; {decision}"),
        )
        await db.commit()


async def publish_article(author_id: int, title: str, body: str) -> int:
    title, body = title.strip(), body.strip()
    if not 8 <= len(title) <= 100 or not 30 <= len(body) <= 1800:
        raise ValueError("Título: 8–100 caracteres. Matéria: 30–1.800 caracteres.")
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute("INSERT INTO prophet_articles(author_id,title,body) VALUES(?,?,?)", (author_id, title, body))
        article_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (author_id, "prophet_article_published", article_id, title),
        )
        await db.commit()
        return article_id


async def latest_articles(limit: int = 5):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,title,body,published_at FROM prophet_articles ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 10)),),
        )
        return await cur.fetchall()


async def create_season(actor_id: int, name: str, description: str, duration: int) -> int:
    name, description = name.strip(), description.strip()
    if not 4 <= len(name) <= 70 or not 20 <= len(description) <= 700:
        raise ValueError("Nome: 4–70 caracteres. Descrição: 20–700 caracteres.")
    if type(duration) is not int or not 1 <= duration <= 90:
        raise ValueError("A duração precisa ficar entre 1 e 90 dias.")
    now = datetime.now(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute(
            "UPDATE seasons SET status='closed' WHERE status='active' AND ends_at<=?",
            (now.isoformat(),),
        )
        cur = await db.execute("SELECT id FROM seasons WHERE status='active' LIMIT 1")
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Já existe uma temporada ativa.")
        cur = await db.execute(
            "INSERT INTO seasons(name,description,starts_at,ends_at,created_by) VALUES(?,?,?,?,?)",
            (name, description, now.isoformat(), (now + timedelta(days=duration)).isoformat(), actor_id),
        )
        season_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "season_created", season_id, name),
        )
        await db.commit()
        return season_id


async def join_season(user_id: int) -> int:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        now = datetime.now(timezone.utc).isoformat()
        await db.execute(
            "UPDATE seasons SET status='closed' WHERE status='active' AND ends_at<=?",
            (now,),
        )
        cur = await db.execute("SELECT id FROM seasons WHERE status='active' ORDER BY id DESC LIMIT 1")
        row = await cur.fetchone()
        if not row:
            await db.rollback()
            raise ValueError("Não há temporada ativa.")
        season_id = row[0]
        await db.execute("INSERT OR IGNORE INTO season_entries(season_id,user_id) VALUES(?,?)", (season_id, user_id))
        await db.commit()
        return season_id


async def award_season_points(actor_id: int, season_id: int, user_id: int, points: int, reason: str) -> int:
    reason = reason.strip()
    if type(points) is not int or not 1 <= points <= 1000:
        raise ValueError("A pontuação precisa ficar entre 1 e 1.000 pontos por lançamento.")
    if not 10 <= len(reason) <= 300:
        raise ValueError("Informe uma justificativa entre 10 e 300 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT status FROM seasons WHERE id=?", (season_id,))
        season = await cur.fetchone()
        if not season or season[0] != "active":
            await db.rollback()
            raise ValueError("A pontuação só pode ser atribuída em temporada ativa.")
        cur = await db.execute(
            "SELECT points FROM season_entries WHERE season_id=? AND user_id=?",
            (season_id, user_id),
        )
        entry = await cur.fetchone()
        if not entry:
            await db.rollback()
            raise ValueError("O titular ainda não está inscrito nesta temporada.")
        total = entry[0] + points
        await db.execute(
            "UPDATE season_entries SET points=? WHERE season_id=? AND user_id=?",
            (total, season_id, user_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "season_points_awarded", season_id, f"user={user_id}; +{points}; {reason}"),
        )
        await db.commit()
        return total


async def season_leaderboard(season_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT user_id,points,joined_at FROM season_entries WHERE season_id=? "
            "ORDER BY points DESC,joined_at ASC,user_id ASC LIMIT 10",
            (season_id,),
        )
        return await cur.fetchall()


async def active_season():
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await db.execute(
            "UPDATE seasons SET status='closed' WHERE status='active' AND ends_at<=?",
            (datetime.now(timezone.utc).isoformat(),),
        )
        cur = await db.execute(
            "SELECT s.id,s.name,s.description,s.starts_at,s.ends_at,COUNT(e.user_id) "
            "FROM seasons s LEFT JOIN season_entries e ON e.season_id=s.id "
            "WHERE s.status='active' GROUP BY s.id ORDER BY s.id DESC LIMIT 1"
        )
        row = await cur.fetchone()
        await db.commit()
        return row


class Governance(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="centralbank", description="Consulte os indicadores do Banco Central de Gringotes.")
    async def centralbank(self, interaction: discord.Interaction):
        report = await economy_report()
        embed = discord.Embed(
            title="🏛️ Banco Central de Gringotes",
            description="Indicadores contabilizados. Esta consulta não emite nem retira moeda.",
            color=embed_color("CENTRAL_BANK_COLOR", discord.Color.dark_gold()),
        )
        embed.add_field(name="Oferta monetária", value=f"**{report['money_supply']:,} Nuques**", inline=True)
        embed.add_field(name="Titulares", value=f"**{report['accounts']:,}**", inline=True)
        embed.add_field(name="Dívida ativa", value=f"**{report['outstanding_debt']:,} Nuques**", inline=True)
        embed.add_field(name="Taxas acumuladas", value=f"**{report['transfer_fees']:,} Nuques**", inline=True)
        embed.set_footer(text="Políticas monetárias exigem aprovação e regras documentadas.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="councilreport", description="Proprietário: consulte o Conselho Econômico.")
    async def councilreport(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        report, cases, season = await economy_report(), await list_cases("all", 50), await active_season()
        pending = sum(1 for case in cases if case[4] in {"open", "investigating"})
        embed = discord.Embed(
            title="⚖️ Conselho Econômico de Gringotes",
            description="Relatório de acompanhamento, sem alteração de saldos ou parâmetros.",
            color=embed_color("COUNCIL_PANEL_COLOR", discord.Color.dark_gold()),
        )
        embed.add_field(
            name="Indicadores financeiros",
            value=f"> Oferta monetária: **{report['money_supply']:,} Nuques**\n> Titulares: **{report['accounts']:,}**\n> Dívida ativa: **{report['outstanding_debt']:,} Nuques**",
            inline=False,
        )
        embed.add_field(name="Casos recentes em aberto/análise", value=f"**{pending}**", inline=True)
        embed.add_field(name="Temporada ativa", value=f"**{season[1] if season else 'Nenhuma'}**", inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="reputation", description="Consulte a reputação bancária de um titular.")
    async def reputation(self, interaction: discord.Interaction, member: discord.Member | None = None):
        target = member or interaction.user
        score = await get_reputation(target.id)
        label = "Confiabilidade elevada" if score >= 80 else "Histórico regular" if score >= 50 else "Atenção necessária"
        embed = discord.Embed(
            title="📜 Registro de Reputação Bancária",
            description=f"Titular: {target.mention}\nPontuação: **{score}/100**\nClassificação: **{label}**",
            color=embed_color("REPUTATION_PANEL_COLOR", discord.Color.gold()),
        )
        embed.set_footer(text="A pontuação não é prova de irregularidade nem decisão automática de crédito.")
        await interaction.response.send_message(embed=embed, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="reputationadjust", description="Proprietário: registre ajuste justificado de reputação.")
    async def reputationadjust(self, interaction: discord.Interaction, member: discord.Member, delta: app_commands.Range[int, -10, 10], reason: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            score = await adjust_reputation(interaction.user.id, member.id, delta, reason)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Reputação atualizada: **{score}/100**. Alteração auditada.", ephemeral=True)

    @app_commands.command(name="reportcase", description="Registre uma denúncia privada para análise.")
    async def reportcase(self, interaction: discord.Interaction, category: str, details: str, member: discord.Member | None = None):
        try:
            case_id = await create_case(interaction.user.id, member.id if member else None, category, details)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(
            f"Denúncia recebida sob o protocolo **GF-{case_id:06d}**. O envio não representa conclusão ou culpa.",
            ephemeral=True,
        )

    @app_commands.command(name="casefile", description="Consulte um protocolo de denúncia.")
    async def casefile(self, interaction: discord.Interaction, caseid: app_commands.Range[int, 1]):
        case = await case_detail(caseid)
        if not case or (not is_owner(interaction) and case[1] != interaction.user.id):
            await interaction.response.send_message("Protocolo inexistente ou sem permissão.", ephemeral=True)
            return
        embed = discord.Embed(
            title=f"📁 Protocolo GF-{case[0]:06d}",
            description=f"**Categoria:** {case[3]}\n**Situação:** {case[5]}\n**Relato:** {case[4]}\n**Decisão:** {case[6] or 'Ainda não registrada'}",
            color=embed_color("CASE_PANEL_COLOR", discord.Color.dark_gold()),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="investigationlist", description="Proprietário: consulte casos financeiros.")
    async def investigationlist(self, interaction: discord.Interaction, status: str = "all"):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        if status not in {"all", "open", "investigating", "resolved", "dismissed"}:
            await interaction.response.send_message("Filtro inválido.", ephemeral=True)
            return
        cases = await list_cases(status, 20)
        lines = [f"**GF-{c[0]:06d}** · {c[3]} · {c[4]} · denunciante {c[1]}" for c in cases]
        embed = discord.Embed(
            title="🔎 Departamento de Investigação",
            description="\n".join(lines) if lines else "Nenhum protocolo encontrado.",
            color=embed_color("INVESTIGATION_PANEL_COLOR", discord.Color.dark_gold()),
        )
        embed.set_footer(text="Relatos são alegações até conclusão documentada.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="investigationupdate", description="Proprietário: atualize um caso com decisão fundamentada.")
    @app_commands.choices(status=[
        app_commands.Choice(name="Em investigação", value="investigating"),
        app_commands.Choice(name="Resolvido", value="resolved"),
        app_commands.Choice(name="Arquivado", value="dismissed"),
    ])
    async def investigationupdate(self, interaction: discord.Interaction, caseid: app_commands.Range[int, 1], status: app_commands.Choice[str], decision: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            await update_case(interaction.user.id, caseid, status.value, decision)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Protocolo **GF-{caseid:06d}** atualizado e auditado.", ephemeral=True)

    @app_commands.command(name="caseappeal", description="Apresente recurso contra a decisão de um protocolo encerrado.")
    async def caseappeal(self, interaction: discord.Interaction, caseid: app_commands.Range[int, 1], reason: str):
        try:
            appeal_id = await create_appeal(interaction.user.id, caseid, reason)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Recurso **RA-{appeal_id:06d}** registrado. A decisão original permanece até a análise.", ephemeral=True)

    @app_commands.command(name="appeals", description="Proprietário: consulte recursos pendentes e decisões.")
    async def appeals(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        rows = await list_appeals()
        lines = [f"**RA-{r[0]:06d}** · caso GF-{r[1]:06d} · {r[4]} · titular {r[2]}" for r in rows]
        embed = discord.Embed(
            title="⚖️ Recursos do Tribunal Financeiro",
            description="\\n".join(lines) if lines else "Nenhum recurso registrado.",
            color=embed_color("APPEALS_PANEL_COLOR", discord.Color.dark_gold()),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="appealdecide", description="Proprietário: decida um recurso com fundamentação.")
    @app_commands.choices(outcome=[
        app_commands.Choice(name="Aceitar e reabrir investigação", value="accepted"),
        app_commands.Choice(name="Manter decisão original", value="rejected"),
    ])
    async def appealdecide(self, interaction: discord.Interaction, caseid: app_commands.Range[int, 1], outcome: app_commands.Choice[str], decision: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            await decide_appeal(interaction.user.id, caseid, outcome.value == "accepted", decision)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Recurso do protocolo **GF-{caseid:06d}** decidido e auditado.", ephemeral=True)

    @app_commands.command(name="prophet", description="Leia as últimas publicações do Profeta Diário.")
    async def prophet(self, interaction: discord.Interaction):
        articles = await latest_articles()
        embed = discord.Embed(
            title="📰 O Profeta Diário",
            description="Boletim oficial de notícias de Gringotes.",
            color=embed_color("PROPHET_PANEL_COLOR", discord.Color.dark_red()),
        )
        for article_id, title, body, published_at in articles:
            embed.add_field(name=f"#{article_id} · {title}", value=f"{body[:1000]}\n*{published_at} UTC*", inline=False)
        if not articles:
            embed.description += "\nNenhuma edição foi publicada ainda."
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="publishnews", description="Proprietário: publique uma edição no Profeta Diário.")
    async def publishnews(self, interaction: discord.Interaction, title: str, body: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            article_id = await publish_article(interaction.user.id, title, body)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Edição **#{article_id}** publicada e auditada.", ephemeral=True)

    @app_commands.command(name="seasonstatus", description="Consulte a temporada mágica ativa.")
    async def seasonstatus(self, interaction: discord.Interaction):
        season = await active_season()
        if not season:
            await interaction.response.send_message("Não há temporada ativa.", ephemeral=True)
            return
        embed = discord.Embed(
            title=f"🏆 Temporada: {season[1]}",
            description=f"{season[2]}\n\n> Participantes: **{season[5]}**\n> Encerramento: **{season[4]}**",
            color=embed_color("SEASON_PANEL_COLOR", discord.Color.gold()),
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="seasonjoin", description="Inscreva-se na temporada mágica ativa.")
    async def seasonjoin(self, interaction: discord.Interaction):
        try:
            season_id = await join_season(interaction.user.id)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Inscrição confirmada na temporada **#{season_id}**.", ephemeral=True)

    @app_commands.command(name="tournamentrank", description="Consulte a classificação da temporada mágica ativa.")
    async def tournamentrank(self, interaction: discord.Interaction):
        season = await active_season()
        if not season:
            await interaction.response.send_message("Não há temporada ativa.", ephemeral=True)
            return
        rows = await season_leaderboard(season[0])
        lines = [f"**{i}.** <@{row[0]}> · **{row[1]} pontos**" for i, row in enumerate(rows, 1)]
        embed = discord.Embed(
            title=f"🏆 Torneio · {season[1]}",
            description="\\n".join(lines) if lines else "Ainda não há pontuação registrada.",
            color=embed_color("TOURNAMENT_PANEL_COLOR", discord.Color.gold()),
        )
        embed.set_footer(text="Pontuação lançada e auditada pela administração; não há premiação automática.")
        await interaction.response.send_message(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="seasonpoints", description="Proprietário: registre pontos de torneio com justificativa.")
    async def seasonpoints(self, interaction: discord.Interaction, member: discord.Member, points: app_commands.Range[int, 1, 1000], reason: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        season = await active_season()
        if not season:
            await interaction.response.send_message("Não há temporada ativa.", ephemeral=True)
            return
        try:
            total = await award_season_points(interaction.user.id, season[0], member.id, points, reason)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Pontuação de {member.mention} atualizada para **{total} pontos**. Lançamento auditado.", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="seasoncreate", description="Proprietário: crie uma temporada global.")
    async def seasoncreate(self, interaction: discord.Interaction, name: str, description: str, duration: app_commands.Range[int, 1, 90]):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            season_id = await create_season(interaction.user.id, name, description, duration)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Temporada **#{season_id}** criada por {duration} dias. Recompensas não são automáticas.", ephemeral=True)


async def setup(bot: commands.Bot):
    await init_governance_db()
    await bot.add_cog(Governance(bot))
