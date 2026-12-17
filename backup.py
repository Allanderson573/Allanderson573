from __future__ import annotations

import asyncio
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import env_int
from database import DB

BACKUP_DIR = Path(os.getenv("BACKUP_DIR", str(Path(__file__).with_name("backups"))))
RETENTION_DAYS = env_int("BACKUP_RETENTION_DAYS", 14, 1, 365)


def _create_backup() -> Path:
    if not DB.exists():
        raise FileNotFoundError("O banco de dados ainda não foi inicializado.")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = BACKUP_DIR / f"gringotes-{stamp}.sqlite3"
    source_db = sqlite3.connect(DB, timeout=10)
    target_db = sqlite3.connect(destination)
    try:
        source_db.backup(target_db)
        result = target_db.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise sqlite3.DatabaseError("A verificação de integridade do backup falhou.")
        target_db.commit()
    except Exception:
        target_db.close()
        source_db.close()
        destination.unlink(missing_ok=True)
        raise
    else:
        target_db.close()
        source_db.close()

    cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
    for old_backup in BACKUP_DIR.glob("gringotes-*.sqlite3"):
        if old_backup == destination:
            continue
        modified = datetime.fromtimestamp(old_backup.stat().st_mtime, timezone.utc)
        if modified < cutoff:
            old_backup.unlink(missing_ok=True)
    return destination


async def create_backup() -> Path:
    return await asyncio.to_thread(_create_backup)
