from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from backup import restore_backup
from database import DB


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Restaura um backup verificado do Banco de Gringotes. Execute somente com o bot desligado."
    )
    parser.add_argument("backup", type=Path, help="Caminho do arquivo SQLite de backup.")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirma a substituição do banco configurado em database.DB.",
    )
    args = parser.parse_args()
    if not args.confirm:
        parser.error("A restauração é destrutiva. Pare o bot e repita com --confirm.")
    restored = asyncio.run(restore_backup(args.backup, DB))
    print(f"Backup restaurado e verificado em: {restored}")


if __name__ == "__main__":
    main()
