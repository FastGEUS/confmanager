#!/usr/bin/env bash
set -euo pipefail
test -s "$1" || { echo "Не найден файл копии" >&2; exit 1; }
project="cmrestore$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
export HTTP_PORT=0 BIND_IP=127.0.0.1
compose=(docker compose --env-file container.env -p "$project" -f compose.yaml)
echo "Новый проект $project"
"${compose[@]}" up -d --wait --wait-timeout 90 db
"${compose[@]}" exec -T db pg_restore -U confapp --single-transaction --exit-on-error --no-owner --no-acl -d conference < "$1"
"${compose[@]}" up -d --no-build --wait --wait-timeout 120
"${compose[@]}" exec -T db psql -U confapp -d conference -c 'SELECT count(*) FROM applications'
"${compose[@]}" port nginx 8080
