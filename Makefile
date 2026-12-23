PYTHON ?= $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo python)
UI ?= streamlit

.PHONY: install lint test test-python test-node build e2e run offline docker docker-react

install:
	$(PYTHON) -m pip install -r requirements-dev.txt
	npm ci

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .
	npm run typecheck

test: test-python test-node

test-python:
	$(PYTHON) -m pytest tests -q -rs

test-node:
	npm test

build:
	npm run build

e2e: build
	npm run e2e

run:
	UI=$(UI) PYTHON=$(PYTHON) scripts/linux/run.sh

offline:
	PRIORITIZER_FEED=snapshot HF_HUB_OFFLINE=1 UI=$(UI) PYTHON=$(PYTHON) scripts/linux/run.sh

docker:
	docker build -t job-prioritizer .

docker-react:
	docker build --target react -t job-prioritizer:react .
