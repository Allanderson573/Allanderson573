"""Crédito de Gringotes: contratos, parcelas e cobrança automática."""
from datetime import datetime, timedelta, timezone
import uuid
import aiosqlite
from database import DB, ensure, GALEAO, assert_operation_allowed, require_director, idempotency_lookup, idempotency_store

AUTO_CAP=50*GALEAO
ABSOLUTE_CAP=200*GALEAO
INTEREST=10
FINE=5
MAX_PARTS=3

def split_parts(total,count):
    if total<=0 or not 1<=count<=MAX_PARTS: raise ValueError("Escolha de uma a três parcelas.")
    q,r=divmod(total,count)
    return [q+(i<r) for i in range(count)]

async def init_credit_schema():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS credit_contracts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL,
          user_id INTEGER NOT NULL, principal INTEGER NOT NULL, total_due INTEGER NOT NULL,
          remaining INTEGER NOT NULL, installment_count INTEGER NOT NULL,
          status TEXT NOT NULL, requested_at TEXT NOT NULL, approved_by INTEGER,
          approved_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS credit_installments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, contract_id INTEGER NOT NULL,
          installment_no INTEGER NOT NULL, amount INTEGER NOT NULL, paid INTEGER NOT NULL DEFAULT 0,
          due_at TEXT NOT NULL, late_fee INTEGER NOT NULL DEFAULT 0,
          penalty_applied INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'open',
          UNIQUE(contract_id,installment_no)
        );
        CREATE INDEX IF NOT EXISTS idx_credit_user ON credit_contracts(user_id,status);
        CREATE INDEX IF NOT EXISTS idx_credit_due ON credit_installments(status,due_at);
        """)
        await db.commit()

async def _parts(db,cid,total,count):
    now=datetime.now(timezone.utc)
    for n,amount in enumerate(split_parts(total,count),1):
        await db.execute("INSERT INTO credit_installments(contract_id,installment_no,amount,due_at) VALUES(?,?,?,?)",
                         (cid,n,amount,(now+timedelta(days=30*n)).isoformat()))

async def credit_limit(uid):
    await init_credit_schema()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT COUNT(*) FROM credit_contracts WHERE user_id=? AND status='paid'",(uid,))
        paid=(await cur.fetchone())[0]
        cur=await db.execute("""SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=?
          AND kind IN ('transferencia_recebida','job_salary','daily_reward','recompensa_missao')""",(uid,))
        income=(await cur.fetchone())[0]
    return min(ABSOLUTE_CAP,10*GALEAO+paid*15*GALEAO+income//20)

async def request_credit(uid,amount,count=3,guild_id=None):
    if amount<=0 or amount>ABSOLUTE_CAP: raise ValueError("Valor deve ser positivo e não superar 200 Galeões.")
    if not 1<=count<=MAX_PARTS: raise ValueError("Escolha de uma a três parcelas.")
    await init_credit_schema()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE"); await assert_operation_allowed(db,"credit"); await ensure(db,uid)
        cur=await db.execute("SELECT 1 FROM credit_contracts WHERE user_id=? AND status IN ('pending','active','overdue')",(uid,))
        if await cur.fetchone(): await db.rollback(); raise ValueError("Você já possui pedido pendente ou contrato em aberto.")
        cur=await db.execute("SELECT COUNT(*) FROM credit_contracts WHERE user_id=? AND status='paid'",(uid,))
        paid=(await cur.fetchone())[0]
        cur=await db.execute("""SELECT COALESCE(SUM(amount),0) FROM transactions WHERE user_id=?
          AND kind IN ('transferencia_recebida','job_salary','daily_reward','recompensa_missao')""",(uid,))
        income=(await cur.fetchone())[0]
        limit=min(ABSOLUTE_CAP,10*GALEAO+paid*15*GALEAO+income//20)
        auto=amount<=min(limit,AUTO_CAP)
        total=amount+(amount*INTEREST+99)//100
        rid=uuid.uuid4().hex
        cur=await db.execute("""INSERT INTO credit_contracts(request_id,user_id,principal,total_due,remaining,
          installment_count,status,requested_at) VALUES(?,?,?,?,?,?,?,?)""",
          (rid,uid,amount,total,total,count,'active' if auto else 'pending',datetime.now(timezone.utc).isoformat()))
        cid=cur.lastrowid
        if auto:
            cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
            if (await cur.fetchone())[0]<amount: await db.rollback(); raise ValueError("A Tesouraria não possui reserva suficiente para liberar o crédito.")
            await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1",(amount,))
            await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(amount,uid))
            await db.execute("UPDATE credit_contracts SET approved_at=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),cid))
            await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,'emprestimo_liberado',amount,f"Contrato #{cid}; total {total} Nuques"))
            await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
                (f"credit:{rid}","treasury.loan_reserve",amount,"debit","Liberação automática de crédito",guild_id),
                (f"credit:{rid}",f"customer.wallet.{uid}",amount,"credit","Crédito liberado ao cliente",guild_id),
            ])
            await _parts(db,cid,total,count)
        await db.commit()
    return {"id":cid,"status":"active" if auto else "pending","principal":amount,"total":total,"limit":limit,"parts":count}

async def pending_credit():
    await init_credit_schema()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,user_id,principal,total_due,installment_count,requested_at FROM credit_contracts WHERE status='pending' ORDER BY id")
        return await cur.fetchall()

async def decide_credit(cid,director,approve,guild_id=None):
    await init_credit_schema()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"credit")
        require_director(director)
        cur=await db.execute("SELECT request_id,user_id,principal,total_due,installment_count,status FROM credit_contracts WHERE id=?",(cid,))
        row=await cur.fetchone()
        if not row or row[5]!='pending': await db.rollback(); raise ValueError("Pedido inexistente ou já decidido.")
        rid,uid,principal,total,count,_=row
        if not approve:
            await db.execute("UPDATE credit_contracts SET status='rejected',approved_by=? WHERE id=?",(director,cid))
            await db.commit(); return {"approved":False,"user":uid}
        cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
        if (await cur.fetchone())[0]<principal: await db.rollback(); raise ValueError("Tesouraria sem reserva suficiente.")
        await db.execute("UPDATE treasury SET balance=balance-? WHERE id=1",(principal,))
        await db.execute("UPDATE accounts SET wallet=wallet+? WHERE user_id=?",(principal,uid))
        await db.execute("UPDATE credit_contracts SET status='active',approved_by=?,approved_at=? WHERE id=?",
                         (director,datetime.now(timezone.utc).isoformat(),cid))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,'emprestimo_liberado',principal,f"Contrato #{cid}; total {total} Nuques"))
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
            (f"credit:{rid}","treasury.loan_reserve",principal,"debit","Crédito aprovado pela Diretoria",guild_id),
            (f"credit:{rid}",f"customer.wallet.{uid}",principal,"credit","Crédito liberado ao cliente",guild_id),
        ])
        await _parts(db,cid,total,count); await db.commit()
        return {"approved":True,"user":uid,"principal":principal,"total":total}

async def credit_statement(uid):
    await init_credit_schema()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("""SELECT c.id,c.principal,c.total_due,c.remaining,c.status,
          i.installment_no,i.amount,i.paid,i.late_fee,i.due_at,i.status
          FROM credit_contracts c LEFT JOIN credit_installments i ON i.contract_id=c.id
          WHERE c.user_id=? ORDER BY c.id DESC,i.installment_no""",(uid,))
        return await cur.fetchall()

async def apply_overdue_fines():
    await init_credit_schema(); now=datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"credit")
        cur=await db.execute("""SELECT i.id,i.amount,c.user_id FROM credit_installments i JOIN credit_contracts c ON c.id=i.contract_id
          WHERE i.status!='paid' AND i.penalty_applied=0 AND i.due_at<? AND c.status IN ('active','overdue')""",(now,))
        rows=await cur.fetchall()
        for iid,amount,uid in rows:
            fine=(amount*FINE+99)//100
            await db.execute("UPDATE credit_installments SET late_fee=?,penalty_applied=1 WHERE id=? AND penalty_applied=0",(fine,iid))
            await db.execute("UPDATE credit_contracts SET remaining=remaining+? WHERE id=(SELECT contract_id FROM credit_installments WHERE id=?)",(fine,iid))
            await db.execute("UPDATE credit_contracts SET status='overdue' WHERE id=(SELECT contract_id FROM credit_installments WHERE id=?)",(iid,))
            await db.execute(
                "INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",
                (uid,"multa_credito",fine,f"Multa única de 5% aplicada à parcela #{iid}")
            )
            event_id=f"credit-fine:{iid}"
            await db.executemany(
                "INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",
                [
                    (event_id,f"credit.fines_receivable.{uid}",fine,"debit","Multa por parcela vencida"),
                    (event_id,"credit.fines_assessed",fine,"credit","Multa por parcela vencida"),
                ]
            )
        await db.commit()
    return len(rows)

async def pay_credit(uid,amount,guild_id=None,idempotency_key=None):
    if amount<=0: raise ValueError("Informe um valor positivo.")
    await apply_overdue_fines()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        replay=await idempotency_lookup(db,idempotency_key,"credit_payment",{"user_id":uid,"amount":amount})
        if replay is not None:
            await db.rollback()
            return int(replay["remaining"])
        await assert_operation_allowed(db,"credit"); await ensure(db,uid)
        cur=await db.execute("SELECT id,remaining FROM credit_contracts WHERE user_id=? AND status IN ('active','overdue') ORDER BY id LIMIT 1",(uid,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Não há contrato ativo.")
        cid,remaining=row
        if amount>remaining: await db.rollback(); raise ValueError("Pagamento maior que a dívida.")
        cur=await db.execute("SELECT wallet FROM accounts WHERE user_id=?",(uid,))
        if (await cur.fetchone())[0]<amount: await db.rollback(); raise ValueError("Saldo insuficiente na carteira.")
        left=amount
        cur=await db.execute("SELECT id,amount,paid,late_fee FROM credit_installments WHERE contract_id=? AND status!='paid' ORDER BY installment_no",(cid,))
        for iid,base,paid,fine in await cur.fetchall():
            due=base+fine-paid
            take=min(left,due)
            if take:
                newpaid=paid+take
                await db.execute("UPDATE credit_installments SET paid=?,status=? WHERE id=?",(newpaid,'paid' if newpaid>=base+fine else 'partial',iid))
                left-=take
            if not left: break
        rem=remaining-amount
        await db.execute("UPDATE accounts SET wallet=wallet-? WHERE user_id=?",(amount,uid))
        await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(amount,))
        status='paid' if rem==0 else 'active'
        cur=await db.execute("SELECT 1 FROM credit_installments WHERE contract_id=? AND status!='paid' AND due_at<?",(cid,datetime.now(timezone.utc).isoformat()))
        if rem and await cur.fetchone(): status='overdue'
        await db.execute("UPDATE credit_contracts SET remaining=?,status=? WHERE id=?",(rem,status,cid))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,'pagamento_credito',amount,f"Contrato #{cid}; restante {rem} Nuques"))
        event_id=f"credit-payment:{uuid.uuid4().hex}"
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description,guild_id) VALUES(?,?,?,?,?,?)",[
            (event_id,f"customer.wallet.{uid}",amount,"debit","Pagamento de contrato de crédito",guild_id),
            (event_id,"treasury.loan_repayments",amount,"credit","Pagamento de contrato de crédito",guild_id),
        ])
        await idempotency_store(db,idempotency_key,"credit_payment",{"user_id":uid,"amount":amount},{"remaining":rem})
        await db.commit()
    return rem

async def treasury_balance():
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT balance FROM treasury WHERE id=1")
        row=await cur.fetchone()
        return row[0] if row else 0

async def fund_treasury(uid,amount):
    if amount<=0: raise ValueError("Informe um valor positivo.")
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE"); await assert_operation_allowed(db,"treasury"); require_director(uid); await ensure(db,uid)
        cur=await db.execute("SELECT bank FROM accounts WHERE user_id=?",(uid,))
        if (await cur.fetchone())[0]<amount: await db.rollback(); raise ValueError("Saldo bancário insuficiente.")
        await db.execute("UPDATE accounts SET bank=bank-? WHERE user_id=?",(amount,uid))
        await db.execute("UPDATE treasury SET balance=balance+? WHERE id=1",(amount,))
        await db.execute("INSERT INTO transactions(user_id,kind,amount,note) VALUES(?,?,?,?)",(uid,'aporte_tesouraria',amount,'Aporte do Diretor-Geral'))
        event_id=f"treasury-fund:{uuid.uuid4().hex}"
        await db.executemany("INSERT INTO ledger_entries(event_id,account_code,amount,direction,description) VALUES(?,?,?,?,?)",[
            (event_id,f"customer.bank.{uid}",amount,"debit","Aporte à Tesouraria"),
            (event_id,"treasury.reserve",amount,"credit","Aporte à Tesouraria"),
        ])
        await db.commit()
