from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import aiosqlite
import discord
from discord import app_commands
from discord.ext import commands

from database import DB, MAX_MONEY, credit_account, ensure, parse_amount
from presentation import embed_color


def is_owner(interaction: discord.Interaction) -> bool:
    try:
        owner = int(os.getenv("BOT_OWNER_ID", "0") or 0)
    except ValueError:
        owner = 0
    return bool(owner and interaction.user.id == owner)


async def init_insurance_db() -> None:
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS insurance_fund(
            id INTEGER PRIMARY KEY CHECK(id=1),
            balance INTEGER NOT NULL DEFAULT 0 CHECK(balance>=0)
        );
        INSERT OR IGNORE INTO insurance_fund(id,balance) VALUES(1,0);
        CREATE TABLE IF NOT EXISTS insurance_plans(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            description TEXT NOT NULL, premium INTEGER NOT NULL CHECK(premium>0),
            coverage INTEGER NOT NULL CHECK(coverage>0), duration_days INTEGER NOT NULL CHECK(duration_days BETWEEN 1 AND 365),
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS insured_policies(
            id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            coverage INTEGER NOT NULL CHECK(coverage>0), paid_amount INTEGER NOT NULL DEFAULT 0 CHECK(paid_amount>=0),
            starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','expired')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_insured_user ON insured_policies(user_id,status);
        CREATE TABLE IF NOT EXISTS insurance_claims(
            id INTEGER PRIMARY KEY AUTOINCREMENT, policy_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL CHECK(amount>0), details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
            decision TEXT NOT NULL DEFAULT '', reviewed_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, decided_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_claim_status ON insurance_claims(status,id DESC);
        """)
        await db.commit()


async def create_plan(actor_id: int, name: str, description: str, premium: int, coverage: int, duration: int) -> int:
    name, description = name.strip(), description.strip()
    if not 4 <= len(name) <= 70 or not 20 <= len(description) <= 700:
        raise ValueError("Nome: 4–70 caracteres. Descrição: 20–700 caracteres.")
    if any(type(v) is not int or v <= 0 or v > MAX_MONEY for v in (premium, coverage)):
        raise ValueError("Prêmio e cobertura precisam ser valores positivos dentro do limite.")
    if type(duration) is not int or not 1 <= duration <= 365:
        raise ValueError("A duração precisa ficar entre 1 e 365 dias.")
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "INSERT INTO insurance_plans(name,description,premium,coverage,duration_days,created_by) VALUES(?,?,?,?,?,?)",
            (name, description, premium, coverage, duration, actor_id),
        )
        plan_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "insurance_plan_created", plan_id, f"{name}; premium={premium}; coverage={coverage}"),
        )
        await db.commit()
        return plan_id


async def insurance_plans():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,name,description,premium,coverage,duration_days FROM insurance_plans WHERE active=1 ORDER BY id DESC LIMIT 25"
        )
        return await cur.fetchall()


async def fund_insurance(actor_id: int, amount: int, operation_key: str) -> int:
    if type(amount) is not int or amount <= 0 or amount > MAX_MONEY or not operation_key:
        raise ValueError("Valor ou identificador da operação inválido.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT 1 FROM transactions WHERE operation_key=?", (operation_key,))
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        await ensure(db, actor_id)
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (actor_id,))
        if (await cur.fetchone())[0] < amount:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para financiar a seguradora.")
        cur = await db.execute("SELECT balance FROM insurance_fund WHERE id=1")
        if (await cur.fetchone())[0] + amount > MAX_MONEY:
            await db.rollback()
            raise ValueError("O aporte excederia o limite contábil da reserva.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (amount, actor_id))
        await db.execute("UPDATE insurance_fund SET balance=balance+? WHERE id=1", (amount,))
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (actor_id, "aporte_seguradora", amount, "Aporte ao fundo de seguros", operation_key),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "insurance_fund_deposit", 1, str(amount)),
        )
        await db.commit()
        cur = await db.execute("SELECT balance FROM insurance_fund WHERE id=1")
        return (await cur.fetchone())[0]


async def buy_policy(user_id: int, plan_id: int, operation_key: str) -> int:
    now = datetime.now(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT 1 FROM transactions WHERE operation_key=?", (operation_key,))
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta operação já foi processada.")
        cur = await db.execute(
            "SELECT name,premium,coverage,duration_days,active FROM insurance_plans WHERE id=?", (plan_id,)
        )
        plan = await cur.fetchone()
        if not plan or plan[4] != 1:
            await db.rollback()
            raise ValueError("Plano indisponível ou inexistente.")
        name, premium, coverage, duration, _ = plan
        await ensure(db, user_id)
        cur = await db.execute(
            "SELECT 1 FROM insured_policies WHERE user_id=? AND plan_id=? AND status='active' AND ends_at>?",
            (user_id, plan_id, now.isoformat()),
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Você já possui uma apólice ativa deste plano.")
        cur = await db.execute("SELECT bank FROM accounts WHERE user_id=?", (user_id,))
        if (await cur.fetchone())[0] < premium:
            await db.rollback()
            raise ValueError("Saldo bancário insuficiente para o prêmio do seguro.")
        cur = await db.execute("SELECT balance FROM insurance_fund WHERE id=1")
        if (await cur.fetchone())[0] + premium > MAX_MONEY:
            await db.rollback()
            raise ValueError("A reserva atingiria o limite contábil permitido.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?", (premium, user_id))
        await db.execute("UPDATE insurance_fund SET balance=balance+? WHERE id=1", (premium,))
        cur = await db.execute(
            "INSERT INTO insured_policies(plan_id,user_id,coverage,starts_at,ends_at) VALUES(?,?,?,?,?)",
            (plan_id, user_id, coverage, now.isoformat(), (now + timedelta(days=duration)).isoformat()),
        )
        policy_id = cur.lastrowid
        await db.execute(
            "INSERT INTO transactions(user_id,kind,amount,note,operation_key) VALUES(?,?,?,?,?)",
            (user_id, "contratacao_seguro", premium, f"Apólice #{policy_id}: {name}", operation_key),
        )
        await db.commit()
        return policy_id


async def open_claim(user_id: int, policy_id: int, amount: int, details: str) -> int:
    details = details.strip()
    if type(amount) is not int or amount <= 0 or amount > MAX_MONEY or not 30 <= len(details) <= 1000:
        raise ValueError("Valor inválido ou descrição entre 30 e 1.000 caracteres obrigatória.")
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT coverage,paid_amount,ends_at,status FROM insured_policies WHERE id=? AND user_id=?",
            (policy_id, user_id),
        )
        policy = await cur.fetchone()
        if not policy or policy[3] != "active" or policy[2] <= now:
            await db.rollback()
            raise ValueError("Apólice inexistente, expirada ou sem cobertura ativa.")
        if amount > policy[0] - policy[1]:
            await db.rollback()
            raise ValueError("O pedido excede o limite de cobertura ainda disponível.")
        cur = await db.execute(
            "SELECT 1 FROM insurance_claims WHERE policy_id=? AND status='pending'", (policy_id,)
        )
        if await cur.fetchone():
            await db.rollback()
            raise ValueError("Esta apólice já possui um sinistro aguardando análise.")
        cur = await db.execute(
            "INSERT INTO insurance_claims(policy_id,user_id,amount,details) VALUES(?,?,?,?)",
            (policy_id, user_id, amount, details),
        )
        claim_id = cur.lastrowid
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (user_id, "insurance_claim_opened", claim_id, details),
        )
        await db.commit()
        return claim_id


async def decide_claim(actor_id: int, claim_id: int, approve: bool, decision: str) -> None:
    decision = decision.strip()
    if not 20 <= len(decision) <= 700:
        raise ValueError("A decisão precisa ter entre 20 e 700 caracteres.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT policy_id,user_id,amount,status FROM insurance_claims WHERE id=?", (claim_id,)
        )
        claim = await cur.fetchone()
        if not claim or claim[3] != "pending":
            await db.rollback()
            raise ValueError("Sinistro inexistente ou já analisado.")
        policy_id, user_id, amount, _ = claim
        if approve:
            cur = await db.execute("SELECT balance FROM insurance_fund WHERE id=1")
            if (await cur.fetchone())[0] < amount:
                await db.rollback()
                raise ValueError("Reserva da seguradora insuficiente; faça um aporte antes de aprovar.")
            await credit_account(db, user_id, "bank", amount)
            await db.execute("UPDATE insurance_fund SET balance=balance-? WHERE id=1", (amount,))
            await db.execute(
                "UPDATE insured_policies SET paid_amount=paid_amount+? WHERE id=?", (amount, policy_id)
            )
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                (user_id, "indenizacao_seguro", amount, f"Sinistro #{claim_id} aprovado"),
            )
        await db.execute(
            "UPDATE insurance_claims SET status=?,decision=?,reviewed_by=?,decided_at=CURRENT_TIMESTAMP WHERE id=?",
            ("approved" if approve else "rejected", decision, actor_id, claim_id),
        )
        await db.execute(
            "INSERT INTO governance_audit(actor_id,action,subject_id,details) VALUES(?,?,?,?)",
            (actor_id, "insurance_claim_decided", claim_id, f"{'approved' if approve else 'rejected'}; {decision}"),
        )
        await db.commit()


async def user_policies(user_id: int):
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT p.id,i.id,i.coverage,i.paid_amount,i.ends_at,i.status "
            "FROM insured_policies i JOIN insurance_plans p ON p.id=i.plan_id "
            "WHERE i.user_id=? ORDER BY i.id DESC LIMIT 20", (user_id,),
        )
        return await cur.fetchall()


async def pending_claims():
    async with aiosqlite.connect(DB) as db:
        cur = await db.execute(
            "SELECT id,user_id,policy_id,amount,details,created_at FROM insurance_claims "
            "WHERE status='pending' ORDER BY id LIMIT 30"
        )
        return await cur.fetchall()


class Insurance(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="insuranceplans", description="Consulte os planos da Seguradora Mágica.")
    async def insuranceplans(self, interaction: discord.Interaction):
        rows = await insurance_plans()
        embed = discord.Embed(
            title="🛡️ Seguradora Mágica de Gringotes",
            description="Planos e condições definidos pela administração.",
            color=embed_color("INSURANCE_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for row in rows:
            embed.add_field(
                name=f"Plano #{row[0]} · {row[1]}",
                value=f"{row[2]}\n> Prêmio: **{row[3]:,} Nuques**\n> Cobertura: **{row[4]:,} Nuques**\n> Duração: **{row[5]} dias**",
                inline=False,
            )
        if not rows:
            embed.description += "\nNenhum plano disponível."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="insurancecreate", description="Proprietário: configure um plano de seguro.")
    async def insurancecreate(self, interaction: discord.Interaction, name: str, description: str, premium: str, coverage: str, duration: app_commands.Range[int, 1, 365]):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            plan_id = await create_plan(interaction.user.id, name, description, parse_amount(premium), parse_amount(coverage), duration)
        except (ValueError, aiosqlite.IntegrityError) as exc:
            message = "Já existe um plano com esse nome." if isinstance(exc, aiosqlite.IntegrityError) else str(exc)
            await interaction.response.send_message(message, ephemeral=True)
            return
        await interaction.response.send_message(f"Plano de seguro **#{plan_id}** cadastrado.", ephemeral=True)

    @app_commands.command(name="insurancefund", description="Proprietário: aporte recursos próprios ao fundo da seguradora.")
    async def insurancefund(self, interaction: discord.Interaction, amount: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            balance = await fund_insurance(interaction.user.id, parse_amount(amount), str(interaction.id))
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Aporte confirmado. Reserva disponível: **{balance:,} Nuques**.", ephemeral=True)

    @app_commands.command(name="policybuy", description="Contrate um plano de seguro disponível.")
    async def policybuy(self, interaction: discord.Interaction, policyid: app_commands.Range[int, 1]):
        try:
            policy_id = await buy_policy(interaction.user.id, policyid, str(interaction.id))
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Apólice **#{policy_id}** contratada e registrada.", ephemeral=True)

    @app_commands.command(name="mypolicies", description="Consulte suas apólices e coberturas.")
    async def mypolicies(self, interaction: discord.Interaction):
        rows = await user_policies(interaction.user.id)
        embed = discord.Embed(
            title="📜 Livro de Apólices do Titular",
            description="Apólices vinculadas à sua conta global.",
            color=embed_color("MYPOLICIES_PANEL_COLOR", discord.Color.dark_gold()),
        )
        for row in rows:
            embed.add_field(
                name=f"Plano #{row[0]} · Apólice #{row[1]}",
                value=f"> Cobertura: **{row[2]:,} Nuques**\n> Indenizações: **{row[3]:,} Nuques**\n> Validade: {row[4]}\n> Situação: {row[5]}",
                inline=False,
            )
        if not rows:
            embed.description += "\nNenhuma apólice registrada."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="claimopen", description="Abra um pedido de indenização para uma apólice.")
    async def claimopen(self, interaction: discord.Interaction, policyid: app_commands.Range[int, 1], amount: str, details: str):
        try:
            claim_id = await open_claim(interaction.user.id, policyid, parse_amount(amount), details)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Sinistro **SG-{claim_id:06d}** registrado e encaminhado à análise.", ephemeral=True)

    @app_commands.command(name="claimlist", description="Proprietário: consulte sinistros aguardando análise.")
    async def claimlist(self, interaction: discord.Interaction):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        rows = await pending_claims()
        lines = [f"**SG-{r[0]:06d}** · titular {r[1]} · apólice {r[2]} · **{r[3]:,} Nuques**" for r in rows]
        await interaction.response.send_message("\n".join(lines) if lines else "Nenhum sinistro pendente.", ephemeral=True)

    @app_commands.command(name="claimdecide", description="Proprietário: aprove ou recuse um sinistro com justificativa.")
    @app_commands.choices(outcome=[
        app_commands.Choice(name="Aprovar indenização", value="approved"),
        app_commands.Choice(name="Recusar", value="rejected"),
    ])
    async def claimdecide(self, interaction: discord.Interaction, claimid: app_commands.Range[int, 1], outcome: app_commands.Choice[str], decision: str):
        if not is_owner(interaction):
            await interaction.response.send_message("Acesso restrito ao proprietário global.", ephemeral=True)
            return
        try:
            await decide_claim(interaction.user.id, claimid, outcome.value == "approved", decision)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.send_message(f"Sinistro **SG-{claimid:06d}** decidido e auditado.", ephemeral=True)


async def setup(bot: commands.Bot):
    await init_insurance_db()
    await bot.add_cog(Insurance(bot))
