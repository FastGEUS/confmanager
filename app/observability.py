import json
import logging
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from threading import Lock

from fastapi import Request
from fastapi.responses import PlainTextResponse

lock = Lock()
counts = Counter()
logger = logging.getLogger("confmanager.access")
logger.setLevel(logging.INFO)
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


async def observe(request: Request, call_next):
    started = time.monotonic()
    key = uuid.uuid4().hex
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = key
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "unknown")
        elapsed = time.monotonic() - started
        with lock:
            counts["requests_total"] += 1
            counts["errors_total"] += int(status >= 500)
            counts["duration_seconds_sum"] += elapsed
            if route == "/ready":
                counts["ready"] = int(status == 200)
            if route == "/applications" and status == 201:
                counts["applications_total"] += 1
        failed = status >= 500
        event = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": "ERROR" if failed else "INFO",
            "event": "database_unavailable" if route == "/ready" and status == 503 else "http",
            "route": route,
            "method": request.method,
            "status": status,
            "request_id": key,
            "duration_ms": round(elapsed * 1000, 2),
        }
        logger.log(logging.ERROR if failed else logging.INFO, json.dumps(event))


def metrics():
    names = (
        "requests_total",
        "errors_total",
        "duration_seconds_sum",
        "applications_total",
        "ready",
    )
    with lock:
        body = "".join(f"cm_{name} {counts[name]}\n" for name in names)
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4")
