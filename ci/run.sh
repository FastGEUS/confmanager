#!/bin/sh
set -eu
python_image=python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
scanner=aquasec/trivy:0.65.0@sha256:a22415a38938a56c379387a8163fcb0ce38b10ace73e593475d3658d578b2436
in_python() {
    docker exec -w /work lr-tests sh -ec "$1"
}
scan() {
    docker run --rm -v /work:/work:ro -v /work/reports:/reports -v scan-cache:/root/.cache/ \
        -w /work "$scanner" "$@"
}
case "$1" in
    setup)
        docker run -d --name lr-tests -w /work -v /work:/work -e PIP_CACHE_DIR=/work/.cache/pip "$python_image" sleep infinity
        in_python 'apt-get update -qq && apt-get install -y --no-install-recommends make && python -m venv /tmp/venv && /tmp/venv/bin/python -m pip install -c constraints.txt -r requirements-dev.txt'
        in_python '/tmp/venv/bin/python -m pip check && /tmp/venv/bin/python -m compileall -q app'
        ;;
    quality|test)
        in_python "make PYTHON=/tmp/venv/bin/python $1"
        ;;
    migrate)
        in_python 'export DATABASE_URL=sqlite:////tmp/ci.db CONFMANAGER_ENV_FILE=/tmp/ci.env
            /tmp/venv/bin/python -m app.manage setup
            make PYTHON=/tmp/venv/bin/python migrate
            /tmp/venv/bin/python -m pytest -q tests/test_storage.py --junitxml=reports/storage.xml'
        ;;
    backup)
        in_python 'export DATABASE_URL=sqlite:////tmp/ci.db CONFMANAGER_ENV_FILE=/tmp/ci.env
            make PYTHON=/tmp/venv/bin/python backup ARCHIVE=/tmp/ci-copy.db
            make PYTHON=/tmp/venv/bin/python restore ARCHIVE=/tmp/ci-copy.db TARGET=/tmp/recovered.db
            python ci/compare.py /tmp/ci.db /tmp/recovered.db'
        ;;
    security)
        scan fs --scanners secret,vuln --skip-dirs .cache --skip-dirs reports --exit-code 1 --format json --output /reports/source.json .
        ;;
    negative)
        sh ci/negative.sh "$scanner"
        ;;
    build)
        image="127.0.0.1:5000/confmanager:${REVISION:?}"
        : > /tmp/verified-image
        docker build --build-arg REVISION="$REVISION" -t "$image" .
        id=$(docker image inspect --format "{{.Id}}" "$image")
        python3 scripts/check_release.py "$image" "$REVISION"
        docker save "$image" -o /tmp/image.tar
        docker run --rm -v /tmp/image.tar:/image.tar:ro -v /work/reports:/reports -v scan-cache:/root/.cache/ \
            "$scanner" image --input /image.tar --severity HIGH,CRITICAL --exit-code 1 --format json --output /reports/image.json
        test "$id" = "$(docker image inspect --format "{{.Id}}" "$image")"
        echo "$REVISION $id" > /tmp/verified-image
        ;;
    publish)
        image="127.0.0.1:5000/confmanager:${REVISION:?}"
        test -s /tmp/verified-image
        id=$(docker image inspect --format "{{.Id}}" "$image")
        test "$(cat /tmp/verified-image)" = "$REVISION $id"
        docker run -d --name registry -p 127.0.0.1:5000:5000 registry:2.8.3@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373
        timeout 30 sh -c 'until wget -qO- http://127.0.0.1:5000/v2/; do sleep 1; done'
        docker push "127.0.0.1:5000/confmanager:${REVISION:?}"
        wget -qO reports/tags.json http://127.0.0.1:5000/v2/confmanager/tags/list
        grep -F "$REVISION" reports/tags.json
        ;;
    *) exit 2 ;;
esac
