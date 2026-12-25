import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def dump(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("Повреждённая база")
        if not db.execute("SELECT version_num FROM alembic_version").fetchone():
            raise SystemExit("База без миграций")
        return list(db.iterdump())


if dump(sys.argv[1]) != dump(sys.argv[2]):
    raise SystemExit("Содержимое копии отличается")
