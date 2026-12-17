"""Recompensas diárias e empregos mágicos financiados pela Tesouraria."""
from datetime import datetime, timedelta, timezone
from secrets import randbelow
import aiosqlite
from database import DB, ensure, GALEAO, assert_operation_allowed

JOBS = {
    "wandmaker": {"title":"Fabricante de Varinhas","salary":3*GALEAO},
    "healer": {"title":"Curandeiro de São Mungus","salary":4*GALEAO},
    "auror": {"title":"Auror","salary":5*GALEAO},
    "herbologist": {"title":"Herbologista","salary":3*GALEAO},
    "magizoologist": {"title":"Magizoologista","salary":4*GALEAO},
    "shopkeeper": {"title":"Comerciante do Beco Diagonal","salary":2*GALEAO},
}
DAILY_MIN, DAILY_MAX = GALEAO, 3*GALEAO
DAILY_COOLDOWN = timedelta(hours=24)
WORK_COOLDOWN = timedelta(hours=20)

async def init_economy():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS daily_claims(
          user_id INTEGER PRIMARY KEY, claimed_at TEXT NOT NULL, amount INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS employment(
          user_id INTEGER PRIMARY KEY, job_code TEXT NOT NULL, hired_at TEXT NOT NULL,
          last_work_at TEXT
        );
        """)
        await db.commit()

async def available_jobs():
    return [(code, data["title"], data["salary"]) for code,data in JOBS.items()]

async def choose_job(uid, code):
    if code not in JOBS: raise ValueError("Profissão inexistente no registro do Ministério.")
    await init_economy()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE"); await assert_operation_allowed(db,"jobs"); await ensure(db,uid)
        cur=await db.execute("SELECT job_code FROM employment WHERE user_id=?",(uid,))
        current=await cur.fetchone()
        if current:
            await db.rollback(); raise ValueError("Você já possui um emprego. A troca de profissão deverá ser autorizada pelo Departamento de Pessoal.")
        await db.execute("INSERT INTO employment(user_id,job_code,hired_at) VALUES(?,?,?)",
                         (uid,code,datetime.now(timezone.utc).isoformat()))
        await db.commit()
    return JOBS[code]

async def daily_reward(uid, guild_id=None):
    await init_economy()
    now=datetime.now(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE"); await assert_operation_allowed(db,"rewards"); await ensure(db,uid)
        cur=await db.execute("SELECT claimed_at FROM daily_claims WHERE user_id=?",(uid,))
        row=await cur.fetchone()
        if row:
            next_at=datetime.fromisoformat(row[0])+DAILY_COOLDOWN
            if now<next_at:
                await db.rollback()
                raise ValueError(f"Seu próximo prêmio estará disponível em {next_at.strftime('%d/%m/%Y às %H:%M UTC')}.")
        amount=DAILY_MIN+randbelow(DAILY_MAX-DAILY_MIN+1)
        cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
        if (await cur.fetchone())[0]<amount:
            await db.rollback(); raise ValueError("A Tesouraria está sem reserva suficiente para emitir o prêmio diário.")
        await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1",(amount,))
        await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(amount,uid))
        await db.execute("""INSERT INTO daily_claims(user_id,claimed_at,amount) VALUES(?,?,?)
          ON CONFLICT(user_id) DO UPDATE SET claimed_at=excluded.claimed_at,amount=excluded.amount""",
          (uid,now.isoformat(),amount))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                         (uid,"daily_reward",amount,"Recompensa diária"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
            (f"daily:{uid}:{now.date().isoformat()}","treasury.daily_rewards",amount,"debit","Recompensa diária",guild_id),
            (f"daily:{uid}:{now.date().isoformat()}",f"customer.wallet.{uid}",amount,"credit","Recompensa diária",guild_id),
        ])
        await db.commit()
    return amount

async def work_shift(uid, guild_id=None):
    await init_economy()
    now=datetime.now(timezone.utc)
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE"); await assert_operation_allowed(db,"jobs"); await ensure(db,uid)
        cur=await db.execute("SELECT job_code,last_work_at FROM employment WHERE user_id=?",(uid,))
        row=await cur.fetchone()
        if not row:
            await db.rollback(); raise ValueError("Você ainda não possui profissão. Consulte /jobs e use /choosejob.")
        code,last=row
        if code not in JOBS:
            await db.rollback(); raise ValueError("Seu registro profissional está inválido. Procure o atendimento dos duendes.")
        if last:
            next_at=datetime.fromisoformat(last)+WORK_COOLDOWN
            if now<next_at:
                await db.rollback(); raise ValueError(f"Seu próximo expediente começa após {next_at.strftime('%d/%m/%Y às %H:%M UTC')}.")
        salary=JOBS[code]["salary"]
        cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
        if (await cur.fetchone())[0]<salary:
            await db.rollback(); raise ValueError("A Tesouraria não dispõe de fundos para pagar este expediente.")
        await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1",(salary,))
        await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(salary,uid))
        await db.execute("UPDATE employment SET last_work_at=? WHERE user_id=?",(now.isoformat(),uid))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                         (uid,"job_salary",salary,f"Expediente: {JOBS[code]['title']}"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
            (f"work:{uid}:{now.isoformat()}","treasury.payroll",salary,"debit",f"Salário: {JOBS[code]['title']}",guild_id),
            (f"work:{uid}:{now.isoformat()}",f"customer.wallet.{uid}",salary,"credit",f"Salário: {JOBS[code]['title']}",guild_id),
        ])
        await db.commit()
    return JOBS[code],salary
