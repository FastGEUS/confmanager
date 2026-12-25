from unittest.mock import Mock, call

import pytest

from scripts import release


@pytest.mark.parametrize("both_ready", [True, False])
def test_wait_for_both_replicas_before_health_check(monkeypatch, both_ready):
    sha = "a" * 40
    digest = "sha256:" + "1" * 64
    monkeypatch.setenv("APP_IMAGE", "test")
    monkeypatch.setenv("HTTP_PORT", "0")
    monkeypatch.setenv("BIND_IP", "127.0.0.1")
    monkeypatch.setattr(release, "run", Mock(return_value="003"))
    probes = Mock()
    monkeypatch.setattr(release, "wait_ready", probes.ready)
    monkeypatch.setattr(release, "request", probes.http)
    probes.http.return_value = ("app1", {"status": "error"})
    if not both_ready:
        probes.ready.side_effect = RuntimeError("replica unavailable")
        with pytest.raises(RuntimeError, match="replica unavailable"):
            release.activate(sha, digest)
        probes.http.assert_not_called()
        return

    with pytest.raises(RuntimeError, match="Ошибка health"):
        release.activate(sha, digest)
    assert probes.mock_calls == [
        call.ready(release.BASE, {"app1", "app2"}),
        call.http(release.BASE, "/health"),
    ]
