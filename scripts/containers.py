import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from smoke import check_record, require, submit, wait_ready

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)


def run(*args, capture=False, **kwargs):
    if capture:
        kwargs["stdout"] = subprocess.PIPE
    result = subprocess.run(args, check=True, timeout=600, **kwargs)
    if capture:
        return result.stdout.decode().strip()


def credentials():
    return {
        name: secrets.token_hex(32) for name in ("APP_PASSWORD", "DB_ADMIN_PASSWORD", "JWT_SECRET")
    }


def configure():
    path = Path("container.env")
    if path.exists():
        print("Используется существующий container.env")
        return
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
        for name, value in credentials().items():
            print(f"{name}={value}", file=stream)


class Stack:
    def __init__(self, name, env):
        self.name = name
        self.env = env

    def compose(self, *args, **kwargs):
        return run(
            "docker",
            "compose",
            "--env-file",
            "/dev/null",
            "-p",
            self.name,
            "-f",
            "compose.yaml",
            *args,
            env=self.env,
            **kwargs,
        )

    def validate(self):
        config = json.loads(self.compose("config", "--format", "json", capture=True))
        services = config["services"]
        require(set(services) == {"db", "migrate", "app1", "app2", "nginx"}, "Состав сервисов")
        for name, spec in services.items():
            image = spec["image"].split("@")[0].split("/")[-1]
            require(":" in image and not image.endswith(":latest"), f"Тег {name}")
            require(spec.get("user", "").split(":")[0] not in ("", "0", "root"), f"Права {name}")
            require(float(spec["cpus"]) > 0 and int(spec["mem_limit"]) > 0, f"Лимиты {name}")
            if name != "migrate":
                hc = spec.get("healthcheck", {})
                require(
                    not hc.get("disable") and hc.get("test") and hc["test"][0] != "NONE",
                    f"Проверка {name}",
                )
            ports = spec.get("ports", [])
            if name == "nginx":
                require(
                    len(ports) == 1
                    and ports[0]["target"] == 8080
                    and ports[0]["host_ip"] == "127.0.0.1",
                    "Порт Nginx",
                )
            else:
                require(not ports, f"Лишний порт {name}")
        require(config["networks"]["backend"].get("internal"), "Сеть БД")
        require(config["volumes"]["data"]["name"] == self.name + "_data", "Чужой том")
        require(not config["volumes"]["data"].get("external"), "Внешний том")

    def container(self, name):
        return self.compose("ps", "-aq", name, capture=True)

    def start(self):
        self.compose("up", "-d", "--no-build", "--wait", "--wait-timeout", "120")
        jobs = self.container("migrate").splitlines()
        require(len(jobs) == 1, "Ожидается один контейнер миграций")
        state = json.loads(run("docker", "inspect", jobs[0], capture=True))[0]["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0, "Ошибка миграций")
        revision = self.compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "confapp",
            "-d",
            "conference",
            "-Atc",
            "SELECT version_num FROM alembic_version",
            capture=True,
        )
        require(revision == "003", "Неверная версия схемы")
        print(self.name, "миграции", revision, "том", self.name + "_data")
        addr = self.compose("port", "nginx", "8080", capture=True)
        self.url = "http://" + addr
        wait_ready(self.url, {"app1", "app2"})
        for name in ("db", "nginx", "app1", "app2"):
            uid = self.compose("exec", "-T", name, "id", "-u", capture=True)
            require(int(uid) > 0, f"UID {name}")
            info = json.loads(run("docker", "inspect", self.container(name), capture=True))[0]
            require(info["State"]["Health"]["Status"] == "healthy", f"Состояние {name}")
            require(
                info["HostConfig"]["Memory"] > 0 and info["HostConfig"]["NanoCpus"] > 0,
                f"Ресурсы {name}",
            )
            if name != "nginx":
                require(not info["HostConfig"]["PortBindings"], f"Публикация {name}")
            print(name, "UID", uid, "healthy")

    def build(self, revision):
        self.env.update(REVISION=revision, APP_IMAGE=f"{self.name}:{revision}")
        self.compose("build", "migrate")
        return run(
            "docker", "image", "inspect", "--format", "{{.Id}}", self.env["APP_IMAGE"], capture=True
        )


def check():
    name = "cmtest" + secrets.token_hex(6)
    env = dict(
        os.environ, **credentials(), HTTP_PORT="0", BIND_IP="127.0.0.1", APP_IMAGE=name + ":a"
    )
    source = Stack(name, env)
    target = Stack(name + "restore", env)
    dockerfile = Path("Dockerfile").read_text().splitlines()
    require(
        [line for line in dockerfile if line.startswith("USER ")] == ["USER 10001:10001"],
        "Пользователь образа",
    )
    require(
        all(
            "@sha256:" in line and ":latest" not in line
            for line in dockerfile
            if line.startswith("FROM ")
        ),
        "Базовый образ",
    )
    source.validate()
    target.validate()
    if sys.argv[1] == "config":
        print("Конфигурация проверена")
        return
    run("docker", "info", "--format", "{{.ServerVersion}}")
    try:
        first = source.build("a")
        source.start()
        record = submit(source.url)
        source.compose("stop", "app1")
        cid = source.container("app1")
        state = json.loads(run("docker", "inspect", cid, capture=True))[0]["State"]
        require(state["ExitCode"] in (0, 143) and not state["OOMKilled"], "Нештатная остановка")
        logs = run("docker", "logs", cid, capture=True, stderr=subprocess.STDOUT)
        require("Application shutdown complete" in logs, "Нет подтверждения остановки")
        print("app1 shutdown complete, exit", state["ExitCode"])
        wait_ready(source.url, {"app2"})
        check_record(source.url, *record)
        source.compose("down")
        source.start()
        check_record(source.url, *record)
        second = source.build("b")
        print("Image IDs", first, second)
        require(first != second, "Образ не изменился")
        source.start()
        for app in ("app1", "app2"):
            require(
                run(
                    "docker",
                    "inspect",
                    "--format",
                    "{{.Image}}",
                    source.container(app),
                    capture=True,
                )
                == second,
                "Остался старый образ",
            )
        check_record(source.url, *record)
        with tempfile.TemporaryFile() as dump:
            source.compose(
                "exec", "-T", "db", "pg_dump", "-U", "confapp", "-Fc", "conference", stdout=dump
            )
            require(dump.tell() > 0, "Пустая копия")
            dump.seek(0)
            target.compose("up", "-d", "--wait", "--wait-timeout", "90", "db")
            target.compose(
                "exec",
                "-T",
                "db",
                "pg_restore",
                "-U",
                "confapp",
                "--no-owner",
                "--no-acl",
                "--single-transaction",
                "--exit-on-error",
                "-d",
                "conference",
                stdin=dump,
            )
        target.start()
        check_record(target.url, *record)
        print("Восстановление в новый том подтверждено")
    finally:
        for stack in (target, source):
            try:
                stack.compose("down", "-v", "--remove-orphans")
            except subprocess.SubprocessError:
                print("Проверьте очистку проекта", stack.name, file=sys.stderr)
        subprocess.run(["docker", "image", "rm", name + ":a", name + ":b"], check=False, timeout=60)


if __name__ == "__main__":
    {"init": configure, "config": check, "check": check}[sys.argv[1]]()
