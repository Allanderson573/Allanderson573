"""Restauração segura de backup SQLite; execute com o bot parado."""
import argparse
import os
from datetime import datetime,timezone
from pathlib import Path
import sqlite3
import tempfile

def _integrity(path):
    try:
        with sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro",uri=True) as db:
            return db.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.DatabaseError:
        return "corrupt"

def restore_backup(backup_path,database_path):
    source=Path(backup_path).resolve()
    target=Path(database_path).resolve()
    if not source.is_file(): raise FileNotFoundError("Arquivo de backup não encontrado.")
    if source==target: raise ValueError("O arquivo de backup não pode ser o próprio banco de destino.")
    if _integrity(source)!="ok": raise ValueError("O backup está corrompido e não será restaurado.")
    target.parent.mkdir(parents=True,exist_ok=True)
    safety=None
    if target.exists():
        stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        safety=target.with_name(f"{target.name}.pre-restore-{stamp}.sqlite3")
        with sqlite3.connect(target) as current,sqlite3.connect(safety) as snapshot:
            current.backup(snapshot)
        if _integrity(safety)!="ok":
            safety.unlink(missing_ok=True)
            raise RuntimeError("Não foi possível validar a cópia de segurança anterior.")
    fd,temp_name=tempfile.mkstemp(prefix=target.name+".",suffix=".restore",dir=target.parent)
    os.close(fd)
    temp=Path(temp_name)
    try:
        with sqlite3.connect(source) as old,sqlite3.connect(temp) as new:
            old.backup(new)
        if _integrity(temp)!="ok": raise RuntimeError("A cópia restaurada falhou na verificação de integridade.")
        os.chmod(temp,0o600)
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)
    return {"database":str(target),"safety_copy":str(safety) if safety else None}

def main():
    parser=argparse.ArgumentParser(description="Restaure um backup do Banco de Gringotes.")
    parser.add_argument("backup",help="Caminho do arquivo gringotes-*.sqlite3")
    parser.add_argument("--database",default=os.getenv("DATABASE_PATH","gringotes.db"),help="Banco de destino (padrão: DATABASE_PATH ou gringotes.db)")
    parser.add_argument("--yes",action="store_true",help="Confirma a restauração sem pergunta interativa.")
    args=parser.parse_args()
    print("ATENÇÃO: pare o bot antes de restaurar para evitar gravações concorrentes.")
    if not args.yes:
        confirmation=input("Digite RESTORE para continuar: ").strip()
        if confirmation!="RESTORE":
            print("Restauração cancelada.");return
    result=restore_backup(args.backup,args.database)
    print(f"Banco restaurado: {result['database']}")
    if result["safety_copy"]: print(f"Cópia anterior preservada: {result['safety_copy']}")

if __name__=="__main__":
    main()
