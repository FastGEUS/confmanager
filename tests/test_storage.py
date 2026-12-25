import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import create_engine, inspect

from app.database import migrate
from app.snapshot import copy_database


@pytest.mark.parametrize("legacy", [False, True])
def test_upgrade_and_recovery(tmp_path, legacy):
    source = tmp_path / "source.db"
    engine = create_engine("sqlite:///" + str(source))
    migrate(engine, "001")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO participants(id, full_name,email,hashed_password) "
            "VALUES(1,'A','a@example.org','test')"
        )
        conn.exec_driver_sql(
            "INSERT INTO applications(id,participant_id,topic,status) VALUES(1,1,'Talk','NEW')"
        )
        if legacy:
            conn.exec_driver_sql("DROP TABLE alembic_version")
    migrate(engine)
    migrate(engine)
    assert "ix_applications_participant_id" in {
        i["name"] for i in inspect(engine).get_indexes("applications")
    }
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT topic, abstract FROM applications").one() == (
            "Talk",
            None,
        )
        assert conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == "003"
    engine.dispose()
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    copy_database(source, backup)
    with closing(sqlite3.connect(source)) as db:
        db.execute("DELETE FROM applications")
        db.commit()
        assert db.execute("SELECT COUNT(*) FROM applications").fetchone() == (0,)
    with pytest.raises(FileExistsError):
        copy_database(backup, source)
    copy_database(backup, restored)
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT topic FROM applications").fetchall() == [("Talk",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("empty", [False, True], ids=["missing", "empty"])
def test_restore_rejects_unusable_backup(tmp_path, empty):
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    if empty:
        backup.touch()

    with pytest.raises(ValueError, match="Missing or empty database"):
        copy_database(backup, restored)

    assert not restored.exists()
    assert backup.exists() == empty
