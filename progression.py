"""Progressão calculada a partir do histórico real de Gringotes, sem XP duplicável."""
import aiosqlite
from database import DB
from economy import init_economy
from shop import init_shop
from vaults import init_vaults
from properties import init_properties
from quests import init_quests

async def get_progress(uid):
    await init_economy()
    await init_shop()
    await init_vaults()
    await init_properties()
    await init_quests()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT
              SUM(CASE WHEN kind='daily_reward' THEN 20 ELSE 0 END)
              +SUM(CASE WHEN kind='job_salary' THEN 30 ELSE 0 END)
              +SUM(CASE WHEN kind='compra_loja' THEN 10 ELSE 0 END)
              +SUM(CASE WHEN kind='transferencia_enviada' THEN 10 ELSE 0 END)
              +SUM(CASE WHEN kind='compra_mercado' THEN 15 ELSE 0 END)
              +SUM(CASE WHEN kind='compra_propriedade' THEN 50 ELSE 0 END)
              FROM transactions WHERE user_id=?""",(uid,)
        )
        xp=(await cur.fetchone())[0] or 0
        cur=await db.execute("SELECT COALESCE(SUM(xp),0) FROM quest_claims WHERE user_id=?",(uid,))
        xp += (await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM transactions WHERE user_id=? AND kind='job_salary'",(uid,))
        shifts=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM personal_vaults WHERE user_id=?",(uid,))
        vaults=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM owned_properties WHERE user_id=?",(uid,))
        properties=(await cur.fetchone())[0]
        cur=await db.execute("SELECT COUNT(*) FROM credit_contracts WHERE user_id=? AND status IN ('active','paid')",(uid,))
        contracts=(await cur.fetchone())[0]
    achievements=[]
    if xp>=1: achievements.append(("firststeps","Primeiros Passos","Realizou sua primeira atividade registrada em Gringotes."))
    if shifts>=1: achievements.append(("firstshift","Expediente Inaugural","Concluiu seu primeiro expediente mágico."))
    if shifts>=10: achievements.append(("hardworker","Duende Incansável","Concluiu dez expedientes."))
    if vaults>=1: achievements.append(("vaultkeeper","Guardião do Cofre","Abriu seu primeiro cofre pessoal."))
    if properties>=1: achievements.append(("landowner","Proprietário Bruxo","Registrou sua primeira propriedade."))
    if contracts>=1: achievements.append(("creditworthy","Cliente de Confiança","Possui um contrato de crédito registrado."))
    level=xp//100+1
    return {"xp":xp,"level":level,"current_level_xp":xp%100,"next_level_xp":100-(xp%100),"achievements":achievements}

async def get_achievements(uid):
    return (await get_progress(uid))["achievements"]
