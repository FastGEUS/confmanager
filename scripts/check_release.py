"""Exercise the SHA-tagged image without rebuilding it."""

import os
import secrets
import sys

from containers import Stack, credentials, run
from smoke import check_record, require, submit


def verify(image, revision):
    name = "cmrelease" + secrets.token_hex(6)
    env = dict(os.environ, **credentials(), HTTP_PORT="0", BIND_IP="127.0.0.1", APP_IMAGE=image)
    stack = Stack(name, env)
    stack.validate()
    label = '{{index .Config.Labels "org.opencontainers.image.revision"}}'
    actual = run("docker", "image", "inspect", "--format", label, image, capture=True)
    require(actual == revision, "Ревизия образа не совпала с коммитом")
    try:
        stack.start()
        check_record(stack.url, *submit(stack.url))
    finally:
        stack.compose("down", "-v")


if __name__ == "__main__":
    verify(*sys.argv[1:])
