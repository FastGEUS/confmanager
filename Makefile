PYTHON ?= .venv/bin/python
ARCHIVE ?= backups/confmanager.db
TARGET ?= restored.db
DUMP ?= backups/confmanager.dump
.PHONY: setup run migrate test quality verify backup restore pg-backup pg-restore

setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements-dev.txt
	$(PYTHON) -m app.manage setup

run:
	$(PYTHON) -m app.manage run

migrate:
	$(PYTHON) -m app.manage init-db

backup:
	$(PYTHON) -m app.snapshot backup "$(ARCHIVE)"

restore:
	$(PYTHON) -m app.snapshot restore "$(ARCHIVE)" --target "$(TARGET)"

pg-backup:
	@test -n "$$PGDATABASE"
	@mkdir -p backups
	@umask 077; set -C; pg_dump -Fc > "$(DUMP)"

pg-restore:
	@test -n "$$RESTORE_DB" && test "$$RESTORE_DB" != "$$PGDATABASE"
	createdb -- "$$RESTORE_DB"
	pg_restore --exit-on-error --single-transaction --no-owner --no-acl -d "$$RESTORE_DB" "$(DUMP)"

test:
	mkdir -p reports
	$(PYTHON) -m pytest -q --junitxml=reports/tests.xml --cov=app --cov-report=term-missing --cov-report=xml:reports/coverage.xml --cov-fail-under=85 tests

quality:
	mkdir -p reports
	$(PYTHON) -m ruff format --check app tests
	$(PYTHON) -m ruff check app tests
	$(PYTHON) -m bandit -q -r app -f json -o reports/bandit.json

verify:
	$(PYTHON) -m pip check
	$(PYTHON) -m compileall -q app
	$(MAKE) quality
	$(MAKE) test
