from __future__ import annotations

import asyncio
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import env_int
from database import DB

_backup_dir = Path(os.getenv("BACKUP_DIR", str(Path(__file__).with_name("backups")))).expanduser()
BACKUP_DIR = _backup_dir if _backup_dir.is_absolute() else Path(__file__).resolve().parent / _backup_dir
RETENTION_DAYS = env_int("BACKUP_RETENTION_DAYS", 14, 1, 365)


def _create_backup() -> Path:
    if not DB.exists():
        raise FileNotFoundError("O banco de dados ainda não foi inicializado.")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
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


def _verify_database(path: Path) -> None:
    connection = sqlite3.connect(path, timeout=10)
    try:
        result = connection.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise sqlite3.DatabaseError("A verificação de integridade do banco falhou.")
        quick = connection.execute("PRAGMA foreign_key_check").fetchall()
        if quick:
            raise sqlite3.DatabaseError("O banco contém referências inconsistentes.")
    finally:
        connection.close()


def _restore_backup(source: Path, target: Path) -> Path:
    source = source.expanduser().resolve()
    target = target.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("Arquivo de backup não encontrado.")
    if source == target:
        raise ValueError("O backup e o banco de destino precisam ser arquivos diferentes.")
    target.parent.mkdir(parents=True, exist_ok=True)
    _verify_database(source)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.restore-", suffix=".sqlite3", dir=target.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        source_db = sqlite3.connect(source, timeout=10)
        target_db = sqlite3.connect(temporary, timeout=10)
        try:
            source_db.backup(target_db)
            target_db.commit()
        finally:
            target_db.close()
            source_db.close()
        _verify_database(temporary)
        # The caller must stop the bot so no process holds these SQLite sidecars open.
        Path(f"{target}-wal").unlink(missing_ok=True)
        Path(f"{target}-shm").unlink(missing_ok=True)
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


async def restore_backup(source: Path, target: Path = DB) -> Path:
    """Restore a verified backup atomically. The bot must be stopped first."""
    return await asyncio.to_thread(_restore_backup, Path(source), Path(target))
