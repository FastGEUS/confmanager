FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apk add --no-cache --upgrade busybox=1.38.0-r13 busybox-binsh=1.38.0-r13 ssl_client=1.38.0-r13 sqlite-libs=3.54.1-r1
WORKDIR /srv
COPY requirements.txt constraints.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -c constraints.txt -r requirements.txt && python -m pip check
COPY app/ app/
ARG REVISION=local
LABEL org.opencontainers.image.revision=$REVISION
ENV BUILD_REVISION=$REVISION
LABEL org.confmanager.schema="003"
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
CMD ["python", "-m", "uvicorn", "app.main:app", "--no-access-log", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "10"]
