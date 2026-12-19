from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB
from presentation import embed_color


def is_owner(interaction: discord.Interaction) -> bool:
    try:
        owner = int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        owner = 0
    return bool(owner and interaction.user.id == owner)


async def init_contract_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS contracts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            creator_id INTEGER NOT NULL,
            counterparty_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            terms TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','active','disputed','completed','rejected','cancelled')),
            due_at TEXT NOT NULL,
            creator_completed INTEGER NOT NULL DEFAULT 0 CHECK(creator_completed IN (0,1)),
            counterparty_completed INTEGER NOT NULL DEFAULT 0 CHECK(counterparty_completed IN (0,1)),
            dispute_reason TEXT NOT NULL DEFAULT '',
            decision TEXT NOT NULL DEFAULT '',
            decided_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            accepted_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_contract_creator ON contracts(creator_id,status,id DESC);
        CREATE INDEX IF NOT EXISTS idx_contract_counterparty ON contracts(counterparty_id,status,id DESC);
        """)
        await db.commit()


async def create_contract(creator: int, counterparty: int, title: str, terms: str, duration: int) -> int:
    title, terms = title.strip(), terms.strip()
    if creator == counterparty or counterparty <= 0:
        raise ValueError("A outra parte precisa ser um titular diferente.")
    if not 8 <= len(title) <= 100 or not 30 <= len(terms) <= 1500:
        raise ValueError("Título: 8–100 caracteres. Termos: 30–1.500 caracteres.")
    if type(duration) is not int or not 1 <= duration <= 90:
        raise ValueError("O prazo precisa ficar entre 1 e 90 dias.")
    due = (datetime.now(timezone.utc) + timedelta(days=duration)).isoformat()
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "INSERT INTO contracts(creator_id,counterparty_id,title,terms,due_at) VALUES(?,?,?,?,?)",
            (creator, counterparty, title, terms, due),
        )
        contract_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (creator, "contract_created", contract_id, title),
        )
        await db.commit()
        return contract_id


async def decide_contract(user_id: int, contract_id: int, accept: bool) -> None:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT counterparty_id,status FROM contracts WHERE id=?", (contract_id,)
        )
        row = await cur.fetchone()
        if not row or row[0] != user_id or row[1] != "pending":
            await db.rollback()
            raise ValueError("Contrato inexistente, já analisado ou não destinado a você.")
        status = "active" if accept else "rejected"
        await db.execute(
            "UPDATE contracts SET status=?,accepted_at=CASE WHEN ?='active' THEN CURRENT_TIMESTAMP ELSE accepted_at END WHERE id=?",
            (status, status, contract_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (user_id, "contract_accepted" if accept else "contract_rejected", contract_id, status),
        )
        await db.commit()


async def complete_contract(user_id: int, contract_id: int) -> str:
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT creator_id,counterparty_id,status,creator_completed,counterparty_completed "
            "FROM contracts WHERE id=?", (contract_id,),
        )
        row = await cur.fetchone()
        if not row or user_id not in row[:2] or row[2] != "active":
            await db.rollback()
            raise ValueError("Contrato ativo não encontrado para este titular.")
        creator_done, counterparty_done = row[3], row[4]
        if user_id == row[0]:
            creator_done = 1
        else:
            counterparty_done = 1
        status = "completed" if creator_done and counterparty_done else "active"
        await db.execute(
            "UPDATE contracts SET creator_completed=?,counterparty_completed=?,status=? WHERE id=?",
            (creator_done, counterparty_done, status, contract_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (user_id, "contract_completion_confirmed", contract_id, status),
        )
        await db.commit()
        return status


async def dispute_contract(user_id: int, contract_id: int, reason: str) -> None:
    reason = reason.strip()
    if not 20 <= len(reason) <= 700:
        raise ValueError("A justificativa precisa ter entre 20 e 700 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT creator_id,counterparty_id,status FROM contracts WHERE id=?", (contract_id,)
        )
        row = await cur.fetchone()
        if not row or user_id not in row[:2] or row[2] != "active":
            await db.rollback()
            raise ValueError("Somente uma das partes de um contrato ativo pode abrir disputa.")
        await db.execute(
            "UPDATE contracts SET status='disputed',dispute_reason=? WHERE id=?",
            (reason, contract_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (user_id, "contract_disputed", contract_id, reason),
        )
        await db.commit()


async def resolve_contract(actor_id: int, contract_id: int, outcome: str, decision: str) -> None:
    decision = decision.strip()
    if outcome not in {"completed", "cancelled"} or not 20 <= len(decision) <= 700:
        raise ValueError("Informe um resultado válido e uma decisão de 20 a 700 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT status FROM contracts WHERE id=?", (contract_id,))
        row = await cur.fetchone()
        if not row or row[0] != "disputed":
            await db.rollback()
            raise ValueError("Apenas contratos em disputa podem receber decisão.")
        await db.execute(
            "UPDATE contracts SET status=?,decision=?,decided_by=? WHERE id=?",
            (outcome, decision, actor_id, contract_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "contract_dispute_resolved", contract_id, f"{outcome}; {decision}"),
        )
        await db.commit()


async def user_contracts(user_id: int, pending_only: bool = False):
    async with aiosqlite.connect(DB) as db:
        sql = (
            "SELECT id,creator_id,counterparty_id,title,status,due_at,creator_completed,"
            "counterparty_completed,dispute_reason,decision FROM contracts "
            "WHERE (creator_id=? OR counterparty_id=?)"
        )
        params: tuple = (user_id, user_id)
        if pending_only:
            sql += " AND status='pending' AND counterparty_id=?"
            params += (user_id,)
        sql += " ORDER BY id DESC LIMIT 20"
        cur = await db.execute(sql, params)
        return await cur.fetchall()


class Contracts(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="contractcreate", description="Registre uma proposta bilateral no Cartório de Gringotes.")
    async def contractcreate(self, interaction: discord.Interaction, member: discord.Member, title: str, terms: str, duration: app_commands.Range[int, 1, 90]):
        try:
            contract_id = await create_contract(interaction.user.id, member.id, title, terms, duration)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Proposta **CG-{contract_id:06d}** enviada para {member.mention}. Ela só passa a valer após o aceite da outra parte.", ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @app_commands.command(name="contractinbox", description="Consulte propostas de contrato recebidas.")
    async def contractinbox(self, interaction: discord.Interaction):
        rows = await user_contracts(interaction.user.id, True)
        lines = [f"**CG-{r[0]:06d}** · {r[3]} · prazo {r[5]}" for r in rows]
        await interaction.response.send_message("\n".join(lines) if lines else "Nenhuma proposta aguardando seu aceite.", ephemeral=True)

    @app_commands.command(name="contractaccept", description="Aceite uma proposta recebida no Cartório.")
    async def contractaccept(self, interaction: discord.Interaction, contractid: app_commands.Range[int, 1]):
        try:
            await decide_contract(interaction.user.id, contractid, True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Contrato **CG-{contractid:06d}** aceito e registrado como ativo.", ephemeral=True)

    @app_commands.command(name="contractreject", description="Recuse uma proposta recebida no Cartório.")
    async def contractreject(self, interaction: discord.Interaction, contractid: app_commands.Range[int, 1]):
        try:
            await decide_contract(interaction.user.id, contractid, False)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Proposta **CG-{contractid:06d}** recusada e arquivada.", ephemeral=True)

    @app_commands.command(name="contractcomplete", description="Confirme o cumprimento de sua parte em um contrato.")
    async def contractcomplete(self, interaction: discord.Interaction, contractid: app_commands.Range[int, 1]):
        try:
            status = await complete_contract(interaction.user.id, contractid)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        message = "As duas partes confirmaram. O contrato foi concluído." if status == "completed" else "Sua confirmação foi registrada; falta a confirmação da outra parte."
        await interaction.response.send_message(message, ephemeral=True)

    @app_commands.command(name="contractdispute", description="Abra uma disputa sobre um contrato ativo.")
    async def contractdispute(self, interaction: discord.Interaction, contractid: app_commands.Range[int, 1], reason: str):
        try:
            await dispute_contract(interaction.user.id, contractid, reason)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Contrato **CG-{contractid:06d}** encaminhado à análise administrativa.", ephemeral=True)

    @app_commands.command(name="contractresolve", description="Proprietário: decida uma disputa contratual fundamentadamente.")
    @app_commands.choices(outcome=[
        app_commands.Choice(name="Cumprido", value="completed"),
        app_commands.Choice(name="Cancelado", value="cancelled"),
    ])
    async def contractresolve(self, interaction: discord.Interaction, contractid: app_commands.Range[int, 1], outcome: app_commands.Choice[str], decision: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            await resolve_contract(interaction.user.id, contractid, outcome.value, decision)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Decisão registrada no contrato **CG-{contractid:06d}**.", ephemeral=True)

    @app_commands.command(name="contractlist", description="Consulte seus contratos e respectivas situações.")
    async def contractlist(self, interaction: discord.Interaction):
        rows = await user_contracts(interaction.user.id)
        embed = discord.Embed(
            title="📜 Livro de Contratos de Gringotes",
            description="Registros em que você figura como parte contratante.",
            color=embed_color("CONTRACT_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for row in rows:
            embed.add_field(
                name=f"CG-{row[0]:06d} · {row[3]} · {row[4]}",
                value=f"> Prazo: {row[5]}\n> Confirmações: {row[6]}/1 e {row[7]}/1\n> Disputa: {row[8] or 'Nenhuma'}\n> Decisão: {row[9] or 'Pendente'}",
                inline=False,
            )
        if not rows:
            embed.description += "\nNenhum contrato registrado."
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await init_contract_db()
    await bot.add_cog(Contracts(bot))
