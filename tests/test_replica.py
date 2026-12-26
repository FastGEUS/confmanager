def test_replica_identity(client, monkeypatch):
    for replica in ("app1", "app2"):
        monkeypatch.setenv("INSTANCE_ID", replica)
        response = client.get("/ready")
        assert response.status_code != 200
        assert response.headers["X-Instance"] == replica
