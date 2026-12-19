import json

from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


def test_observation(client, caplog):
    class Broken:
        def execute(self, _statement):
            raise OperationalError("private", {}, RuntimeError("sensitive"))

    app.dependency_overrides[get_db] = Broken
    response = client.get("/ready?token=hidden-value")
    assert response.status_code == 503
    key = response.headers["X-Request-ID"]
    event = next(json.loads(r.message) for r in caplog.records if key in r.message)
    assert event["event"] == "database_unavailable"
    assert event["route"] == "/ready"
    assert "sensitive" not in caplog.text
    assert "hidden-value" not in caplog.text
    assert "cm_ready 0" in client.get("/metrics").text
    del app.dependency_overrides[get_db]
    assert client.get("/ready").status_code == 200
    assert "cm_ready 1" in client.get("/metrics").text


def test_filter_and_counter(client, headers):
    def total():
        return int(
            next(
                line.split()[1]
                for line in client.get("/metrics").text.splitlines()
                if line.startswith("cm_applications_total ")
            )
        )

    before = total()
    r = client.post("/applications", json={"topic": "Conference"}, headers=headers[0])
    assert r.status_code == 201
    assert total() == before + 1
    assert client.get("/applications?status=new", headers=headers[0]).json() == [r.json()]
    assert client.get("/applications?status=accepted", headers=headers[0]).json() == []
    assert client.get("/applications?status=new", headers=headers[1]).json() == []
    assert client.get("/applications?status=invalid", headers=headers[0]).status_code == 422
