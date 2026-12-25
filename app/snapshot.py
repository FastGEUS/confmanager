"""Копируем базу SQLite в новый файл. Существующую базу не перезаписываем."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def copy_database(source: Path, destination: Path):
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("Missing or empty database")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        if src.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Invalid database")
        os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        try:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Invalid copy")
        except Exception:
            destination.unlink()
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "restore"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    if args.operation == "backup":
        from app.database import engine

        if engine.dialect.name != "sqlite" or not engine.url.database:
            parser.error("Use pg-backup for PostgreSQL")
        copy_database(Path(engine.url.database), args.archive)
    else:
        if not args.target:
            parser.error("Specify a new file with --target")
        copy_database(args.archive, args.target)
