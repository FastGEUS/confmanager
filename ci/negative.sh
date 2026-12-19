#!/bin/sh
set -eu
# Контрольная ошибка существует только внутри временной копии.
docker exec lr-tests sh -ec '
    dir=$(mktemp -d)
    cp -R /work/app /work/tests "$dir/"
    cd "$dir"
    sed -i "s/if application.status != models.ApplicationStatus.ACCEPTED:/if application.status == models.ApplicationStatus.ACCEPTED:/" app/crud.py
    rc=0
    /tmp/venv/bin/python -m pytest -q --tb=no tests/test_api.py -k payment_rule_all_unaccepted_statuses > result || rc=$?
    test "$rc" = 1
    grep "3 failed" result
'
echo "Мутация условия оплаты обнаружена"
# Синтетическая строка не попадает в отчёты и не передаётся наружу.
sample=$(mktemp -d)
trap 'rm -f "$sample/probe.py"; rmdir "$sample"' EXIT
python3 -c 'import secrets; print("github_token = " + repr("ghp_" + secrets.token_hex(18)))' > "$sample/probe.py"
rc=0
docker run --rm --network none -v "$sample:/probe:ro" "$1" fs --scanners secret --exit-code 23 --quiet /probe >/dev/null || rc=$?
test "$rc" = 23
echo "Синтетический секрет обнаружен"
test ! -e reports/tags.json
if REVISION=invalid sh ci/run.sh publish; then
    echo "Публикация без проверки разрешена" >&2
    exit 1
fi
echo "Публикация до успешной проверки заблокирована"