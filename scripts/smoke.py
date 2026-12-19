import json
import secrets
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def request(base, path, data=None, token=None):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    if isinstance(data, dict):
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    with urlopen(Request(base + path, data=data, headers=headers), timeout=5) as response:
        return response.headers.get("X-Instance"), json.load(response)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait_ready(base, expected):
    end = time.monotonic() + 70
    while time.monotonic() < end:
        try:
            replies = [request(base, "/ready") for _ in range(6)]
            if {r[0] for r in replies} == expected and all(
                r[1]["status"] == "ready" for r in replies
            ):
                print("Доступны", sorted(expected), flush=True)
                return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("Не все ожидаемые экземпляры готовы")


def submit(base):
    password = secrets.token_hex(18)
    email = secrets.token_hex(8) + "@example.org"
    request(base, "/participants", {"email": email, "full_name": "Докладчик", "password": password})
    form = urlencode({"username": email, "password": password}).encode()
    token = request(base, "/auth/login", form)[1]["access_token"]
    topic = "ЛР4 " + secrets.token_hex(8)
    item = request(base, "/applications", {"topic": topic, "abstract": "Тезисы"}, token)[1]
    require(item["topic"] == topic, "Тема не сохранилась")
    return token, item


def check_record(base, token, item):
    records = request(base, "/applications", token=token)[1]
    require(records == [item], "Заявка не совпадает с исходной")
    print("Заявка доступна без повторного входа", flush=True)


if __name__ == "__main__":
    wait_ready(sys.argv[1], {"app1", "app2"})
    check_record(sys.argv[1], *submit(sys.argv[1]))
