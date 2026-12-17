"""Calendário de eventos e torneios com inscrições transacionais."""
from datetime import datetime, timezone
import aiosqlite
from database import DB, assert_operation_allowed, require_director

def _parse_start(value):
    try: start=datetime.fromisoformat(value.replace("Z","+00:00"))
    except (TypeError,ValueError): raise ValueError("Informe a data em ISO 8601, incluindo o fuso horário, por exemplo 2027-01-20T19:00:00-03:00.")
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("A data precisa informar o fuso horário.")
    if start<=datetime.now(timezone.utc):
        raise ValueError("O evento precisa começar no futuro.")
    return start.astimezone(timezone.utc).isoformat()

async def init_events():
    async with aiosqlite.connect(DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS bank_events(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL CHECK(length(title) BETWEEN 5 AND 80),
            description TEXT NOT NULL CHECK(length(description) BETWEEN 10 AND 800),
            start_at TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK(capacity BETWEEN 2 AND 500),
            status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed','completed')),
            created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            closed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS event_registrations(
            event_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(event_id,user_id),
            FOREIGN KEY(event_id) REFERENCES bank_events(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_events_schedule ON bank_events(status,start_at);
        """)
        await db.commit()

async def create_event(owner_id,title,description,start_at,capacity=50):
    require_director(owner_id)
    title=title.strip(); description=description.strip()
    if not 5<=len(title)<=80: raise ValueError("O título deve ter entre 5 e 80 caracteres.")
    if not 10<=len(description)<=800: raise ValueError("A descrição deve ter entre 10 e 800 caracteres.")
    if not isinstance(capacity,int) or not 2<=capacity<=500: raise ValueError("A capacidade deve ficar entre 2 e 500 participantes.")
    start=_parse_start(start_at)
    await init_events()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"events")
        cur=await db.execute("INSERT INTO bank_events(title,description,start_at,capacity,created_by) VALUES(?,?,?,?,?)",(title,description,start,capacity,owner_id))
        event_id=cur.lastrowid
        await db.commit()
    return event_id

async def list_events(limit=20):
    await init_events()
    async with aiosqlite.connect(DB) as db:
        cur=await db.execute(
            """SELECT e.id,e.title,e.description,e.start_at,e.capacity,e.status,COUNT(r.user_id)
               FROM bank_events e LEFT JOIN event_registrations r ON r.event_id=e.id
               WHERE e.status='open' AND e.start_at>?
               GROUP BY e.id ORDER BY e.start_at LIMIT ?""",
            (datetime.now(timezone.utc).isoformat(),max(1,min(int(limit),30)))
        )
        return await cur.fetchall()

async def join_event(user_id,event_id):
    await init_events()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"events")
        cur=await db.execute("SELECT start_at,capacity,status FROM bank_events WHERE id=?",(event_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Evento não encontrado.")
        start,capacity,status=row
        if status!="open" or datetime.now(timezone.utc)>=datetime.fromisoformat(start):
            await db.rollback(); raise ValueError("As inscrições deste evento estão encerradas.")
        cur=await db.execute("SELECT COUNT(*) FROM event_registrations WHERE event_id=?",(event_id,))
        if (await cur.fetchone())[0]>=capacity:
            await db.rollback(); raise ValueError("As vagas deste evento já foram preenchidas.")
        try: await db.execute("INSERT INTO event_registrations(event_id,user_id) VALUES(?,?)",(event_id,user_id))
        except aiosqlite.IntegrityError:
            await db.rollback(); raise ValueError("Você já está inscrito neste evento.")
        await db.commit()
    return True

async def leave_event(user_id,event_id):
    await init_events()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"events")
        cur=await db.execute("SELECT start_at,status FROM bank_events WHERE id=?",(event_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Evento não encontrado.")
        if row[1]!="open" or datetime.now(timezone.utc)>=datetime.fromisoformat(row[0]):
            await db.rollback(); raise ValueError("As inscrições deste evento estão encerradas.")
        cur=await db.execute("DELETE FROM event_registrations WHERE event_id=? AND user_id=?",(event_id,user_id))
        if cur.rowcount==0: await db.rollback(); raise ValueError("Você não possui inscrição neste evento.")
        await db.commit()

async def close_event(event_id,director_id=None):
    require_director(director_id)
    await init_events()
    async with aiosqlite.connect(DB) as db:
        await db.execute("BEGIN IMMEDIATE")
        await assert_operation_allowed(db,"events")
        cur=await db.execute("SELECT status FROM bank_events WHERE id=?",(event_id,))
        row=await cur.fetchone()
        if not row: await db.rollback(); raise ValueError("Evento não encontrado.")
        if row[0]!="open": await db.rollback(); raise ValueError("Este evento já está encerrado.")
        await db.execute("UPDATE bank_events SET status='closed',closed_at=CURRENT_TIMESTAMP WHERE id=?",(event_id,))
        await db.commit()
