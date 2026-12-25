#!/bin/bash
# Запуск только доверенным оператором на отдельной учебной ВМ.
set -euo pipefail
builder=${1:?builder}
stage=${2:?stage}
revision=${3:?revision}
approved=${4:?approved revision}
[[ "$revision" =~ ^[0-9a-f]{40}$ && "$revision" == "$approved" ]]
registry=cm-registry:5000/confmanager
src=127.0.0.1:5000/confmanager:$revision
build() { docker exec "$builder" docker "$@"; }
id=$(build image inspect --format '{{.Id}}' "$src")
test "$(docker exec "$builder" cat /tmp/verified-image)" = "$revision $id"
build tag "$id" "$registry:$revision"
log=$(build push "$registry:$revision")
digest=$(awk '/digest: sha256:/{print $3}' <<< "$log")
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
echo "Delivery published $revision $digest"
docker exec -u cmdeploy -w /opt/cmstage -e CM_REGISTRY="$registry" "$stage" python3 -m scripts.release "$revision" "$digest"
