"""Seguro patrimonial configurável, com análise humana de sinistros."""
from datetime import datetime,timedelta,timezone
import uuid
import aiosqlite
from database import DB, ensure, assert_operation_allowed, require_director
from properties import init_properties

async def init_insurance():
    await init_properties()
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS insurance_settings(
            id INTEGER PRIMARY KEY CHECK(id=1),
            premium_bps INTEGER NOT NULL DEFAULT 0 CHECK(premium_bps BETWEEN 0 AND 10000),
            coverage_bps INTEGER NOT NULL DEFAULT 0 CHECK(coverage_bps BETWEEN 0 AND 10000),
            duration_days INTEGER NOT NULL DEFAULT 365 CHECK(duration_days BETWEEN 30 AND 3650),
            updated_by INTEGER,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT OR IGNORE INTO insurance_settings(id,premium_bps,coverage_bps,duration_days) VALUES(1,0,0,365);
        CREATE TABLE IF NOT EXISTS property_policies(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            property_code TEXT NOT NULL,
            insured_value INTEGER NOT NULL CHECK(insured_value>0),
            premium_paid INTEGER NOT NULL CHECK(premium_paid>0),
            coverage_limit INTEGER NOT NULL CHECK(coverage_limit>0),
            expires_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','expired','claimed')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_policies_owner ON property_policies(user_id,status);
        CREATE TABLE IF NOT EXISTS insurance_claims(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            policy_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL CHECK(amount>0),
            description TEXT NOT NULL CHECK(length(description) BETWEEN 20 AND 1000),
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
            decision_reason TEXT,
            decided_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            decided_at TEXT,
            FOREIGN KEY(policy_id) REFERENCES property_policies(id)
        );
        CREATE INDEX IF NOT EXISTS idx_claims_status ON insurance_claims(status,created_at);
        """)
        await db.commit()

async def configure_insurance(admin_id,premium_bps,coverage_bps,duration_days):
    require_director(admin_id)
    if not isinstance(premium_bps,int) or not 1<=premium_bps<=10000:
        raise ValueError("O prêmio deve ficar entre 1 e 10.000 pontos-base.")
    if not isinstance(coverage_bps,int) or not 1<=coverage_bps<=10000:
        raise ValueError("A cobertura deve ficar entre 1 e 10.000 pontos-base.")
    if not isinstance(duration_days,int) or not 30<=duration_days<=3650:
        raise ValueError("A validade deve ficar entre 30 e 3.650 dias.")
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"insurance")
        cur=await db.execute("UPDATE insurance_settings SET premium_bps=?,coverage_bps=?,duration_days=?,updated_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=1",(premium_bps,coverage_bps,duration_days,admin_id))
        await db.commit()
    return {"premium_bps":premium_bps,"coverage_bps":coverage_bps,"duration_days":duration_days}

async def insurance_settings():
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT premium_bps,coverage_bps,duration_days,updated_by,updated_at FROM insurance_settings WHERE id=1")
        return await cur.fetchone()

async def buy_policy(user_id,property_code):
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"insurance")
        cur=await db.execute("SELECT purchase_price FROM owned_properties WHERE user_id=? AND property_code=?",(user_id,property_code))
        prop=await cur.fetchone()
        if not prop: await db.rollback(); raise ValueError("Você precisa possuir esta propriedade para segurá-la.")
        insured_value=prop[0]
        cur=await db.execute("SELECT premium_bps,coverage_bps,duration_days FROM insurance_settings WHERE id=1")
        premium_bps,coverage_bps,duration=await cur.fetchone()
        if premium_bps<=0 or coverage_bps<=0:
            await db.rollback(); raise ValueError("O Departamento de Seguros ainda não foi configurado pela Diretoria.")
        premium=max(1,(insured_value*premium_bps)//10000)
        coverage=max(1,(insured_value*coverage_bps)//10000)
        cur=await db.execute("SELECT 1 FROM property_policies WHERE user_id=? AND property_code=? AND status='active' AND expires_at>?",(user_id,property_code,datetime.now(timezone.utc).isoformat()))
        if await cur.fetchone(): await db.rollback(); raise ValueError("Esta propriedade já possui uma apólice ativa.")
        await ensure(db,user_id)
        cur=await db.execute("SELECT bank FROM accounts WHERE user_id=?",(user_id,))
        if (await cur.fetchone())[0]<premium: await db.rollback(); raise ValueError("Saldo bancário insuficiente para pagar o prêmio.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?",(premium,user_id))
        await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(premium,))
        expires=(datetime.now(timezone.utc)+timedelta(days=duration)).isoformat()
        cur=await db.execute("INSERT INTO property_policies(user_id,property_code,insured_value,premium_paid,coverage_limit,expires_at) VALUES(?,?,?,?,?,?)",(user_id,property_code,insured_value,premium,coverage,expires))
        policy_id=cur.lastrowid
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(user_id,"premio_seguro",premium,f"Apólice #{policy_id}"))
        event=f"insurance-premium:{uuid.uuid4().hex}"
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",[
            (event,f"customer.bank.{user_id}",premium,"debit",f"Prêmio da apólice #{policy_id}"),
            (event,"treasury.reserve",premium,"credit",f"Prêmio da apólice #{policy_id}"),
        ])
        await db.commit()
    return {"id":policy_id,"premium":premium,"coverage":coverage,"expires_at":expires}

async def my_policies(user_id):
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,property_code,insured_value,premium_paid,coverage_limit,expires_at,status FROM property_policies WHERE user_id=? ORDER BY id DESC",(user_id,))
        return await cur.fetchall()

async def file_claim(user_id,policy_id,amount,description):
    description=description.strip()
    if not isinstance(amount,int) or amount<=0: raise ValueError("Informe um valor positivo para o sinistro.")
    if not 20<=len(description)<=1000: raise ValueError("A descrição deve ter entre 20 e 1.000 caracteres.")
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"insurance")
        cur=await db.execute("SELECT coverage_limit,expires_at,status FROM property_policies WHERE id=? AND user_id=?",(policy_id,user_id))
        policy=await cur.fetchone()
        if not policy: await db.rollback(); raise ValueError("Apólice não encontrada.")
        coverage,expires,status=policy
        if status!="active" or datetime.now(timezone.utc)>=datetime.fromisoformat(expires):
            await db.rollback(); raise ValueError("A apólice não está vigente.")
        if amount>coverage: await db.rollback(); raise ValueError("O valor solicitado ultrapassa a cobertura contratada.")
        cur=await db.execute("SELECT COUNT(*) FROM insurance_claims WHERE policy_id=? AND status IN ('pending','approved')",(policy_id,))
        if (await cur.fetchone())[0]: await db.rollback(); raise ValueError("Esta apólice já possui um sinistro pendente ou aprovado.")
        cur=await db.execute("INSERT INTO insurance_claims(policy_id,user_id,amount,description) VALUES(?,?,?,?)",(policy_id,user_id,amount,description))
        claim_id=cur.lastrowid
        await db.commit()
    return claim_id

async def pending_claims(limit=20):
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,policy_id,user_id,amount,description,created_at FROM insurance_claims WHERE status='pending' ORDER BY id LIMIT ?",(max(1,min(int(limit),30)),))
        return await cur.fetchall()

async def decide_claim(claim_id,admin_id,approve,reason):
    require_director(admin_id)
    reason=reason.strip()
    if not reason: raise ValueError("Informe a justificativa da decisão.")
    await init_insurance()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"insurance")
        cur=await db.execute("SELECT policy_id,user_id,amount,status FROM insurance_claims WHERE id=?",(claim_id,))
        claim=await cur.fetchone()
        if not claim: await db.rollback(); raise ValueError("Sinistro não encontrado.")
        policy_id,user_id,amount,status=claim
        if status!="pending": await db.rollback(); raise ValueError("Este sinistro já recebeu uma decisão.")
        if approve:
            cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
            if (await cur.fetchone())[0]<amount: await db.rollback(); raise ValueError("A Tesouraria não possui reserva suficiente para indenizar este sinistro.")
            await ensure(db,user_id)
            await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1",(amount,))
            await db.execute("UPDATE accounts SET bank=bank+? WHERE user_id=?",(amount,user_id))
            await db.execute("UPDATE property_policies SET status='claimed' WHERE id=?",(policy_id,))
            await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(user_id,"indenizacao_seguro",amount,f"Sinistro #{claim_id}"))
            event=f"insurance-claim:{uuid.uuid4().hex}"
            await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",[
                (event,"treasury.reserve",amount,"debit",f"Indenização do sinistro #{claim_id}"),
                (event,f"customer.bank.{user_id}",amount,"credit",f"Indenização do sinistro #{claim_id}"),
            ])
        status="approved" if approve else "rejected"
        await db.execute("UPDATE insurance_claims SET status=?,decision_reason=?,decided_by=?,decided_at=CURRENT_TIMESTAMP WHERE id=?",(status,reason,admin_id,claim_id))
        await db.commit()
    return {"status":status,"user_id":user_id,"amount":amount}
