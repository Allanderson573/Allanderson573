"""Atendimento privado dos duendes, com histórico e acesso administrativo restrito."""
import aiosqlite
from database import DB, assert_operation_allowed, require_director

CATEGORIES={"account":"Conta bancária","credit":"Crédito","vault":"Cofres","commerce":"Comércio","other":"Outros assuntos"}
STATUSES={"open":"Aberto","answered":"Respondido","closed":"Encerrado"}

async def init_helpdesk():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS support_tickets(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            subject TEXT NOT NULL CHECK(length(subject) BETWEEN 5 AND 100),
            message TEXT NOT NULL CHECK(length(message) BETWEEN 10 AND 1500),
            status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','answered','closed')),
            response TEXT,
            responder_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_support_user ON support_tickets(user_id,created_at);
        CREATE INDEX IF NOT EXISTS idx_support_status ON support_tickets(status,created_at);
        """)
        await db.commit()

async def open_ticket(user_id,category,subject,message):
    if category not in CATEGORIES: raise ValueError("Categoria de atendimento inválida.")
    subject=subject.strip(); message=message.strip()
    if not 5<=len(subject)<=100: raise ValueError("O assunto deve ter entre 5 e 100 caracteres.")
    if not 10<=len(message)<=1500: raise ValueError("A mensagem deve ter entre 10 e 1.500 caracteres.")
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"support")
        cur=await db.execute("SELECT COUNT(*) FROM support_tickets WHERE user_id=? AND status IN ('open','answered')",(user_id,))
        if (await cur.fetchone())[0]>=3:
            await db.rollback(); raise ValueError("Você já possui três solicitações em andamento. Aguarde o atendimento dos duendes.")
        cur=await db.execute("INSERT INTO support_tickets(user_id,category,subject,message) VALUES(?,?,?,?)",(user_id,category,subject,message))
        ticket_id=cur.lastrowid
        await db.commit()
    return ticket_id

async def my_tickets(user_id,limit=10):
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,category,subject,status,response,created_at,updated_at FROM support_tickets WHERE user_id=? ORDER BY id DESC LIMIT ?",(user_id,max(1,min(limit,20))))
        return await cur.fetchall()

async def pending_tickets(limit=15):
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,user_id,category,subject,message,status,created_at FROM support_tickets WHERE status IN ('open','answered') ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END,id LIMIT ?",(max(1,min(limit,25)),))
        return await cur.fetchall()

async def get_ticket(ticket_id):
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute("SELECT id,user_id,category,subject,message,status,response,responder_id,created_at,updated_at FROM support_tickets WHERE id=?",(ticket_id,))
        return await cur.fetchone()

async def answer_ticket(ticket_id,responder_id,response):
    require_director(responder_id)
    response=response.strip()
    if not 10<=len(response)<=1500: raise ValueError("A resposta deve ter entre 10 e 1.500 caracteres.")
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"support")
        cur=await db.execute("SELECT status FROM support_tickets WHERE id=?",(ticket_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Solicitação não encontrada.")
        if row[0]=="closed": await db.rollback(); raise ValueError("Esta solicitação já foi encerrada.")
        await db.execute("UPDATE support_tickets SET response=?,responder_id=?,status='answered',updated_at=CURRENT_TIMESTAMP WHERE id=?",(response,responder_id,ticket_id))
        await db.commit()

async def close_ticket(ticket_id,actor_id,owner_only=False):
    if owner_only:
        require_director(actor_id)
    await init_helpdesk()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"support")
        cur=await db.execute("SELECT user_id,status FROM support_tickets WHERE id=?",(ticket_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Solicitação não encontrada.")
        if row[0]!=actor_id and not owner_only: await db.rollback(); raise ValueError("Você só pode encerrar suas próprias solicitações.")
        if row[1]=="closed": await db.rollback(); raise ValueError("Esta solicitação já está encerrada.")
        await db.execute("UPDATE support_tickets SET status='closed',updated_at=CURRENT_TIMESTAMP WHERE id=?",(ticket_id,))
        await db.commit()
