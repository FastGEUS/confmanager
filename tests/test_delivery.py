import json
from unittest.mock import Mock

import pytest


def test_release_version(client, monkeypatch):
    monkeypatch.setenv("BUILD_REVISION", "a" * 40)
    assert client.get("/version").json() == {"version": "0.1.0", "revision": "a" * 40}


@pytest.fixture
def delivery(tmp_path, monkeypatch):
    from scripts import release

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(release, "run", Mock())
    monkeypatch.setattr(release, "prepare", Mock())
    monkeypatch.setattr(release, "activate", Mock())
    with pytest.raises(RuntimeError):
        release.release(["rollback"])
    monkeypatch.setattr(release, "check_settings", Mock())
    return release


def test_delivery(delivery):
    a = ["a" * 40, "sha256:" + "1" * 64]
    b = ["b" * 40, "sha256:" + "2" * 64]
    with pytest.raises(RuntimeError):
        delivery.validate("latest", b[1])
    delivery.release(a)
    for reason in ("readiness", "scenario"):
        delivery.activate.side_effect = [RuntimeError(reason), None]
        with pytest.raises(RuntimeError, match=reason):
            delivery.release(b)
        delivery.activate.assert_called_with(*a)
        assert json.loads(delivery.CURRENT.read_text())["current"] == a
    delivery.prepare.side_effect = RuntimeError("registry")
    with pytest.raises(RuntimeError, match="registry"):
        delivery.release(b)
    delivery.prepare.side_effect = delivery.activate.side_effect = None
    delivery.release(b)
    delivery.release(["rollback"])
    delivery.activate.assert_called_with(*a)
