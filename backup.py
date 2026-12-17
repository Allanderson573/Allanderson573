"""Backups consistentes do SQLite, com retenção local limitada."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import aiosqlite
from database import DB

PROJECT_DIR=Path(__file__).resolve().parent

async def create_backup(backup_dir=None,retention_days=None):
    if retention_days is None:
        retention_days=int(os.getenv("BACKUP_RETENTION_DAYS","14"))
    if not isinstance(retention_days,int) or retention_days<1:
        raise ValueError("A retenção deve ser de pelo menos um dia.")
    source_path=Path(DB)
    if not source_path.exists():
        raise FileNotFoundError("O banco de dados ainda não foi criado.")
    destination=Path(backup_dir) if backup_dir else Path(os.getenv("BACKUP_DIR",str(PROJECT_DIR/"backups")))
    destination.mkdir(parents=True,exist_ok=True)
    now=datetime.now(timezone.utc)
    target=destination/f"gringotes-{now.strftime('%Y%m%dT%H%M%S%fZ')}.sqlite3"
    async with aiosqlite.connect(source_path) as source:
        async with aiosqlite.connect(target) as replica:
            await source.backup(replica)
            cur=await replica.execute("PRAGMA integrity_check")
            if (await cur.fetchone())[0]!="ok":
                await replica.close()
                target.unlink(missing_ok=True)
                raise RuntimeError("A cópia de segurança não passou na verificação de integridade.")
    try: os.chmod(target,0o600)
    except OSError: pass
    cutoff=now-timedelta(days=retention_days); removed=0
    for old in destination.glob("gringotes-*.sqlite3"):
        if old==target: continue
        try:
            modified=datetime.fromtimestamp(old.stat().st_mtime,tz=timezone.utc)
            if modified<cutoff: old.unlink(); removed+=1
        except FileNotFoundError: continue
    return {"path":str(target),"size_bytes":target.stat().st_size,"removed":removed,"created_at":now.isoformat()}
