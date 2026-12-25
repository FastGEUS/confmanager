import fcntl
import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError

from scripts import release as r

if (
    __name__ != "__main__"
    or Path.cwd() != Path("/opt/cmstage")
    or r.REGISTRY != "cm-registry:5000/confmanager"
):
    raise SystemExit("Только для изолированного стенда")
state = r.CURRENT.read_text()
a = json.loads(state)["previous"]
b = json.loads(state)["current"]


def reject(name, cmd, expected):
    p = subprocess.run(
        ["python3", "-m", "scripts.release", *cmd], capture_output=True, text=True, timeout=140
    )
    assert p.returncode and expected in p.stderr and r.CURRENT.read_text() == state, (
        name,
        p.returncode,
        p.stderr[-450:],
    )
    print("Delivery rejected", name, flush=True)


if len(sys.argv) > 1:
    reject("registry", a, "docker', 'pull")
    subprocess.run(["python3", "-m", "scripts.release", "rollback"], check=True)
    assert json.loads(r.CURRENT.read_text())["current"] == a
    print("Delivery offline rollback OK", a[0])
    sys.exit()
reject("invalid tag", ["latest", a[1]], "Некорректный SHA")
reject("unknown tag", ["f" * 40, a[1]], "docker', 'pull")
reject("mismatch", [a[0], b[1]], "digest")
env = Path("container.env")
old = env.read_text()
try:
    env.write_text("\n".join(x for x in old.splitlines() if not x.startswith("JWT_SECRET=")))
    reject("missing JWT_SECRET", a, "Отсутствует JWT_SECRET")
finally:
    env.write_text(old)
with open(".delivery.lock", "a") as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    reject("concurrency", a, "BlockingIOError")
activate = r.activate
dc = ["docker", "compose", "-p", "cmstage", "--env-file", "container.env", "-f", "compose.yaml"]
for mode in ["healthcheck", "scenario"]:

    def inject(sha, digest):
        if sha != a[0]:
            return activate(sha, digest)
        if mode == "healthcheck":
            file = Path("compose.yaml")
            original = file.read_text()
            try:
                file.write_text(
                    "\n".join(
                        '    test: ["CMD", "false"]' if "urllib.request" in line else line
                        for line in original.splitlines()
                    )
                    .replace("start_period: 10s", "start_period: 1s")
                    .replace("retries: 12", "retries: 2")
                )
                activate(sha, digest)
            finally:
                file.write_text(original)
        else:
            file = Path("deploy/nginx.conf")
            original = file.read_text()

            def reload():
                r.run(*dc, "exec", "-T", "nginx", "nginx", "-s", "reload")

            try:
                file.write_text(
                    original.replace(
                        "location / {",
                        "location = /applications { return 503; }\n        location / {",
                    )
                )
                reload()
                activate(sha, digest)
            finally:
                file.write_text(original)
                reload()

    r.activate = inject
    try:
        r.release(a)
    except (subprocess.CalledProcessError, HTTPError) as e:
        if mode == "scenario":
            assert isinstance(e, HTTPError) and e.code == 503 and e.url.endswith("/applications")
        else:
            assert isinstance(e, subprocess.CalledProcessError) and "up" in e.cmd
        assert (
            r.CURRENT.read_text() == state and r.request(r.BASE, "/version")[1]["revision"] == b[0]
        )
        print("Delivery rejected", mode, "automatic recovery OK")
    else:
        raise AssertionError(mode)
