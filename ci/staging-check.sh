#!/bin/bash
# Одноразовый стенд на GitHub-hosted runner. Нет доступа к постоянной среде.
set -euo pipefail
base=bd3f578848b0a558e86e098cbec72c20e25a69cf
observe=false
if [[ "$GITHUB_REF" == refs/heads/feature/lr8-observability ]]; then
    observe=true
    base=0ee2221472b78134de0a0034f5c48bc997e9cca0
fi
stage=cmstage6
net=cm6private
st() { docker exec -u cmdeploy -w /opt/cmstage -e CM_REGISTRY=cm-registry:5000/confmanager "$stage" "$@"; }
cleanup() {
    docker rm -fv "$stage" cm-registry >/dev/null 2>&1 || true
    docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
git merge-base --is-ancestor "$base" "$GITHUB_SHA"
docker network create --internal --subnet 10.77.6.0/24 "$net"
docker run -d --name cm-registry --network "$net" registry:2.8.3@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373
docker run -d --name "$stage" --privileged -w /opt/cmstage -e DOCKER_TLS_CERTDIR="" \
    -v "$RUNNER_TEMP/ci-daemon.json:/etc/docker/daemon.json:ro" \
    docker:28.3.3-dind@sha256:a56b3bdde89315ed2cc0e4906e582b5033d93bf20d9cb9510c2cdd4e7f7690b1 dockerd --host=unix:///var/run/docker.sock
timeout 90 bash -c 'until docker exec cmstage6 docker info >/dev/null 2>&1; do sleep 2; done'
docker exec "$stage" sh -ec 'apk add --no-cache python3; adduser -D cmdeploy; addgroup cmdeploy docker; chown cmdeploy /opt/cmstage'
st id
tar cf - compose.yaml scripts deploy/init-role.sh deploy/nginx.conf | docker exec -i -u cmdeploy "$stage" tar xf -
st python3 scripts/containers.py init
for service in postgres nginx; do
    ref=$(awk -v prefix="$service:" '$1=="image:" && index($2,prefix)==1 {print $2}' compose.yaml)
    st docker pull "$ref"
done
if $observe; then
    tar cf - monitor | docker exec -i -u cmdeploy "$stage" tar xf -
    docker cp ci/observe_release.py "$stage:/opt/cmstage/observe_release.py"
    while read -r ref; do st docker pull "$ref"; done < <(awk '$1=="image:" {print $2}' monitor/compose.yml)
    probe() { st env CM_LAB=observation-ci python3 -u observe_release.py "$1"; }
fi
docker network connect "$net" "$stage"
docker network disconnect bridge "$stage"
docker network connect "$net" lab-ci
docker exec lab-ci mkdir /baseline
git archive "$base" | docker exec -i lab-ci tar xf - -C /baseline
docker exec -w /baseline -e REVISION="$base" lab-ci sh ci/run.sh build
docker exec lab-ci mv /work/reports/image.json /work/reports/baseline.json
bash ci/deliver-local.sh lab-ci "$stage" "$base" "$base"
if $observe; then probe before; fi
docker exec -e REVISION="$GITHUB_SHA" lab-ci sh ci/run.sh build
bash ci/deliver-local.sh lab-ci "$stage" "$GITHUB_SHA" "$GITHUB_SHA"
st cat .release.json
echo
if $observe; then
    probe after
    exit 0
fi
docker cp ci/check_failures.py "$stage:/opt/cmstage/check_failures.py"
st python3 -u check_failures.py
docker stop cm-registry
st python3 -u check_failures.py offline
