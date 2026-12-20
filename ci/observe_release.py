"""Compare two revisions and exercise a database outage only in disposable CI."""

import base64
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from scripts.smoke import request, require, submit, wait_ready

BASE = "http://127.0.0.1:18080"
STATE = Path("/tmp/observation.json")
DC = [
    "docker",
    "compose",
    "--env-file",
    "container.env",
    "-p",
    "cmstage",
    "-f",
    "compose.yaml",
    "-f",
    "monitor/compose.yml",
]


def compose(*args):
    return subprocess.check_output([*DC, *args], text=True, timeout=100, stderr=subprocess.STDOUT)


def query(expr):
    url = "http://127.0.0.1:9090/api/v1/query?query=" + quote(expr, safe="")
    return json.loads(compose("exec", "-T", "prometheus", "wget", "-qO-", url))["data"]["result"]


def until(predicate, seconds=100):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if predicate():
                return
        except (OSError, subprocess.CalledProcessError):
            pass
        time.sleep(4)
    raise RuntimeError("Observation deadline exceeded")


def snapshot(token, expected):
    start = time.monotonic()
    rows = request(BASE, "/applications?status=accepted", token=token)[1]
    elapsed = round(1000 * (time.monotonic() - start), 2)
    require(sorted(r["status"] for r in rows) == expected, "Unexpected filter result")
    version = request(BASE, "/version")[1]["revision"]
    print(f"Snapshot {version} accepted_query_rows={len(rows)} latency_ms={elapsed}")


def before():
    token, item = submit(BASE)
    request(BASE, "/applications", {"topic": "Second session"}, token)
    # Prepare the second status without granting committee access to the participant.
    sql = f"UPDATE applications SET status='ACCEPTED' WHERE id={int(item['id'])}"
    compose(
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        "postgres",
        "-d",
        "conference",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        sql,
    )
    snapshot(token, ["accepted", "new"])
    with STATE.open("x") as stream:
        json.dump([token, item["id"]], stream)


def grafana():
    auth = base64.b64encode(("admin:" + os.environ["GRAFANA_PASSWORD"]).encode()).decode()
    url = "http://127.0.0.1:13000/api/dashboards/uid/confmanager"
    with urlopen(Request(url, headers={"Authorization": "Basic " + auth}), timeout=4) as resp:
        dashboard = json.load(resp)["dashboard"]
    return len(dashboard["panels"]) == 8


def incident():
    token, saved_id = json.loads(STATE.read_text())
    STATE.unlink()
    snapshot(token, ["accepted"])
    submit(BASE)
    try:
        request(BASE, "/metrics")
    except HTTPError as exc:
        require(exc.code == 404, "Unexpected metrics status")
    else:
        raise RuntimeError("Public metrics")
    compose("up", "-d", "--no-build", "--no-deps", "node", "prometheus", "grafana")
    until(grafana)
    compose(
        "exec", "-T", "prometheus", "promtool", "check", "config", "/etc/prometheus/prometheus.yml"
    )
    until(
        lambda: len(query("up == 1")) >= 3
        and len(query("cm_ready == 1")) == 2
        and query("node_memory_MemTotal_bytes")
        and query("cm_applications_total > 0")
    )
    print("Observe dashboard=8 targets=3 ready=2 public_metrics=404")
    alerts = 'ALERTS{alertname="ConfManagerUnavailable",alertstate="firing"}'
    try:
        compose("stop", "db")
        require(request(BASE, "/health")[1]["status"] == "ok", "Process failed")
        try:
            request(BASE, "/ready?probe=hidden-probe")
        except HTTPError as exc:
            require(exc.code == 503, "Unexpected readiness status")
            key = exc.headers["X-Request-ID"]
        else:
            raise RuntimeError("Database outage missed")
        logs = compose("logs", "--no-color", "app1", "app2")
        require(
            key
            and any(key in line and "database_unavailable" in line for line in logs.splitlines()),
            "Missing correlated event",
        )
        require(token not in logs and "hidden-probe" not in logs, "Sensitive log data")
        until(lambda: len(query("cm_ready == 0")) == 2 and len(query(alerts)) == 2)
        print(f"Observe health=200 ready=503 request_id={key} database_unavailable firing=2")
    finally:
        compose("start", "db")
    wait_ready(BASE, {"app1", "app2"})
    until(lambda: len(query("cm_ready == 1")) == 2 and not query(alerts))
    rows = request(BASE, "/applications?status=accepted", token=token)[1]
    require([row["id"] for row in rows] == [saved_id], "Lost application")
    print("Observe recovered ready=2 firing=0 application=preserved")


if __name__ == "__main__":
    require(
        Path.cwd() == Path("/opt/cmstage") and os.getenv("CM_LAB") == "observation-ci",
        "Disposable CI only",
    )
    os.umask(0o077)
    os.environ["GRAFANA_PASSWORD"] = secrets.token_hex(32)
    {"before": before, "after": incident}[sys.argv[1]]()
