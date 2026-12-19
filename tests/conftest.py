import os
import secrets
import tempfile
from pathlib import Path

import pytest

sandbox = tempfile.TemporaryDirectory()
os.environ.update(
    CONFMANAGER_ENV_FILE="",
    SECRET_KEY=secrets.token_hex(32),
    DATABASE_URL="sqlite:///" + str(Path(sandbox.name) / "tests.db"),
    APP_PORT="8000",
    ACCESS_TOKEN_EXPIRE_MINUTES="60",
)


@pytest.fixture
def database():
    from app.database import SessionLocal, engine, init_db

    assert Path(engine.url.database).parent == Path(sandbox.name)
    init_db()
    try:
        yield SessionLocal
    finally:
        engine.dispose()
        Path(engine.url.database).unlink(missing_ok=True)


@pytest.fixture
def db(database):
    with database() as session:
        yield session


@pytest.fixture
def client(database):
    from fastapi.testclient import TestClient

    from app.main import app

    try:
        with TestClient(app) as session:
            yield session
    finally:
        app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def password_digest():
    from app.auth import hash_password

    return hash_password("test-account-password")


@pytest.fixture
def users(db, password_digest):
    from app.models import Participant

    first = Participant(
        full_name="First participant",
        email="first@example.com",
        hashed_password=password_digest,
    )
    second = Participant(
        full_name="Second participant",
        email="second@example.com",
        hashed_password=password_digest,
    )
    committee = Participant(
        full_name="Committee",
        email="committee@example.com",
        hashed_password=password_digest,
        is_committee=True,
        role="committee",
    )
    db.add_all([first, second, committee])
    db.commit()
    return first, second, committee


@pytest.fixture
def headers(users):
    from app.auth import create_access_token

    return [{"Authorization": "Bearer " + create_access_token(user.email)} for user in users]
