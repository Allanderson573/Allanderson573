import os
from dotenv import load_dotenv

load_dotenv()

import discord
from discord.ext import commands, tasks

from database import init_db, record_command_audit
from savings import accrue_monthly_interest, DEFAULT_RATE_BPS
from credit import apply_overdue_fines
from economy import init_economy
from vaults import init_vaults
from shop import init_shop
from market import init_market
from properties import init_properties
from auctions import init_auctions, settle_expired_auctions
from quests import init_quests
from helpdesk import init_helpdesk
from backup import create_backup
from monitoring import database_health
from events import init_events
from reputation import init_reputation
from taxes import init_taxes
from cards import init_cards
from insurance import init_insurance

TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")
ENABLE_BOT = os.getenv("ENABLE_BOT", "false")


def startup_enabled(value=None):
    """Fail-closed startup switch; connecting and syncing commands require explicit opt-in."""
    configured = ENABLE_BOT if value is None else value
    return str(configured).strip().lower() in {"1", "true", "yes", "on"}


class GringotesBot(commands.Bot):
    async def setup_hook(self):
        await init_db()
        await init_economy()
        await init_vaults()
        await init_shop()
        await init_market()
        await init_properties()
        await init_auctions()
        await init_quests()
        await init_helpdesk()
        await init_events()
        await init_reputation()
        await init_taxes()
        await init_cards()
        await init_insurance()
        try:
            result = await create_backup()
            print(f"[Gringotes] Backup inicial criado: {result['size_bytes']} bytes.")
        except Exception as exc:
            print(f"[Gringotes] Falha no backup inicial: {exc}")
        await self.load_extension("commands.banco")
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


bot = GringotesBot(command_prefix="!", intents=discord.Intents.default())

async def _record_interaction(interaction, outcome, error_type=None):
    command = getattr(interaction, "command", None)
    command_name = getattr(command, "qualified_name", None) or "unknown"
    try:
        await record_command_audit(
            user_id=interaction.user.id,
            guild_id=interaction.guild_id,
            command_name=command_name,
            outcome=outcome,
            error_type=error_type,
        )
    except Exception as exc:
        # Auditoria não deve ocultar o resultado original do comando.
        print(f"[Gringotes] Falha ao registrar auditoria de comando: {type(exc).__name__}")


@bot.event
async def on_app_command_completion(interaction, command):
    await _record_interaction(interaction, "success")


@bot.event
async def on_app_command_error(interaction, error):
    await _record_interaction(interaction, "error", type(error).__name__)



@tasks.loop(hours=24)
async def savings_interest_scheduler():
    try:
        result = await accrue_monthly_interest(DEFAULT_RATE_BPS)
        if result["status"] == "paid":
            print(
                f"[Gringotes] Rendimento da poupança processado: "
                f"{result['period']} — {result['paid']} Nuques para "
                f"{result['customers']} clientes."
            )
        elif result["status"] == "insufficient_treasury":
            print(
                f"[Gringotes] Rendimento {result['period']} adiado: "
                f"tesouraria insuficiente (necessário {result['required']}, "
                f"disponível {result['available']} Nuques)."
            )
    except Exception as exc:
        print(f"[Gringotes] Falha no processamento da poupança: {exc}")


@tasks.loop(hours=24)
async def credit_collection_scheduler():
    try:
        n=await apply_overdue_fines()
        if n: print(f"[Gringotes] Multas aplicadas em {n} parcela(s).")
    except Exception as exc:
        print(f"[Gringotes] Falha na verificação de crédito: {exc}")


@credit_collection_scheduler.before_loop
async def before_credit_collection_scheduler():
    await bot.wait_until_ready()


@savings_interest_scheduler.before_loop
async def before_savings_interest_scheduler():
    await bot.wait_until_ready()



@tasks.loop(minutes=5)
async def auction_settlement_scheduler():
    try:
        results = await settle_expired_auctions()
        if results:
            print(f"[Gringotes] Leilões liquidados automaticamente: {len(results)}.")
    except Exception as exc:
        print(f"[Gringotes] Falha na liquidação de leilões: {exc}")


@auction_settlement_scheduler.before_loop
async def before_auction_settlement_scheduler():
    await bot.wait_until_ready()


@tasks.loop(hours=24)
async def backup_scheduler():
    try:
        result = await create_backup()
        print(f"[Gringotes] Backup automático concluído: {result['size_bytes']} bytes; backups antigos removidos: {result['removed']}.")
    except Exception as exc:
        print(f"[Gringotes] Falha no backup automático: {exc}")

@backup_scheduler.before_loop
async def before_backup_scheduler():
    await bot.wait_until_ready()

@tasks.loop(minutes=15)
async def health_monitor_scheduler():
    try:
        status = await database_health()
        if not status['healthy']:
            print(f"[Gringotes] ALERTA DE INTEGRIDADE: SQLite={status['sqlite_check']}; divergências contábeis={status['ledger_issues']}.")
    except Exception as exc:
        print(f"[Gringotes] Falha no monitoramento de integridade: {exc}")

@health_monitor_scheduler.before_loop
async def before_health_monitor_scheduler():
    await bot.wait_until_ready()

@bot.event
async def on_ready():
    if not backup_scheduler.is_running():
        backup_scheduler.start()
    if not health_monitor_scheduler.is_running():
        health_monitor_scheduler.start()
    if not savings_interest_scheduler.is_running():
        savings_interest_scheduler.start()
    if not auction_settlement_scheduler.is_running():
        auction_settlement_scheduler.start()
    if not credit_collection_scheduler.is_running():
        credit_collection_scheduler.start()
    print(f"Gringotes conectado como {bot.user}.")


if __name__ == "__main__":
    if not startup_enabled():
        raise SystemExit("Inicialização bloqueada. Defina ENABLE_BOT=true somente após autorização expressa do Diretor-Geral.")
    if not TOKEN or TOKEN == "COLOQUE_SEU_TOKEN_AQUI":
        raise SystemExit("Configure DISCORD_TOKEN no arquivo .env.")
    bot.run(TOKEN)
