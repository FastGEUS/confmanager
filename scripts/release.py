"""Run from the trusted deployment directory under the delivery account."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from scripts.smoke import check_record, request, require, submit, wait_ready

REGISTRY = os.environ.get("CM_REGISTRY", "ghcr.io/fastgeus/confmanager")
BASE = "http://127.0.0.1:18080"
CURRENT = Path(".release.json")


def run(*args):
    return subprocess.check_output(args, timeout=360, text=True).strip()


def validate(sha, digest):
    require(re.fullmatch("[a-f0-9]{40}", sha), "Некорректный SHA")
    require(re.fullmatch("sha256:[a-f0-9]{64}", digest), "Некорректный digest")
    require(
        REGISTRY
        in {
            "ghcr.io/fastgeus/confmanager",
            "cm-registry:5000/confmanager",
            "127.0.0.1:5000/confmanager",
        },
        "Неизвестный registry",
    )
    return f"{REGISTRY}@{digest}"


def prepare(sha, digest):
    image = validate(sha, digest)
    tag = f"{REGISTRY}:{sha}"
    run("docker", "pull", tag)
    run("docker", "pull", image)
    verify_local(sha, digest, tag)


def verify_local(sha, digest, *aliases):
    image = validate(sha, digest)
    for ref in (*aliases, image):
        info = json.loads(run("docker", "image", "inspect", ref))[0]
        require(image in info["RepoDigests"], "Тег и digest расходятся")
        labels = info["Config"]["Labels"]
        require(labels["org.opencontainers.image.revision"] == sha, "Неверная ревизия")
        require(labels["org.confmanager.schema"] == "003", "Несовместимая миграция")


def activate(sha, digest):
    os.environ.update(APP_IMAGE=validate(sha, digest), HTTP_PORT="18080", BIND_IP="127.0.0.1")
    dc = ["docker", "compose", "-p", "cmstage", "--env-file", "container.env", "-f", "compose.yaml"]
    run(*dc, "config", "-q")
    run(*dc, "up", "-d", "--no-build", "--wait", "--wait-timeout", "120")
    schema = run(
        *dc,
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        "postgres",
        "-d",
        "conference",
        "-Atc",
        "SELECT version_num FROM alembic_version",
    )
    require(schema == "003", "Неверная схема БД")
    wait_ready(BASE, {"app1", "app2"})
    require(request(BASE, "/health")[1]["status"] == "ok", "Ошибка health")
    versions = [request(BASE, "/version") for _ in range(8)]
    require({name for name, _ in versions} == {"app1", "app2"}, "Нет второй реплики")
    require(all(v.get("revision") == sha for _, v in versions), "Другая версия")
    print("Release health=ok ready=2 schema=003 revision=" + sha, flush=True)
    check_record(BASE, *submit(BASE))
    print("Release scenario=ok", flush=True)


def check_settings():
    env = Path("container.env")
    require(
        env.is_file() and not env.is_symlink() and env.stat().st_mode & 0o777 == 0o600,
        "Требуется container.env 0600",
    )
    values = dict(line.split("=", 1) for line in env.read_text().splitlines() if "=" in line)
    for name in ("APP_PASSWORD", "DB_ADMIN_PASSWORD", "JWT_SECRET"):
        require(values.get(name, "").strip(), f"Отсутствует {name}")


def release(args):
    check_settings()
    state = json.loads(CURRENT.read_text()) if CURRENT.exists() else {}
    target = state.get("previous") if args == ["rollback"] else args
    require(target and len(target) == 2, "Укажите SHA и digest или rollback")
    previous = state.get("current")
    validate(*target)
    if args == ["rollback"]:
        verify_local(*target)
    else:
        prepare(*target)
    if previous:
        verify_local(*previous)
    try:
        activate(*target)
        if previous != target:
            tmp = CURRENT.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(current=target, previous=previous)))
            tmp.replace(CURRENT)
    except Exception:
        if previous:
            activate(*previous)
            print("Восстановлен", previous[0])
        else:
            run(
                "docker",
                "compose",
                "-p",
                "cmstage",
                "--env-file",
                "container.env",
                "-f",
                "compose.yaml",
                "stop",
                "nginx",
                "app1",
                "app2",
            )
        raise
    print("Проверен", target[0])


if __name__ == "__main__":
    import fcntl

    os.chdir(Path(__file__).resolve().parents[1])
    with open(".delivery.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        release(sys.argv[1:])
