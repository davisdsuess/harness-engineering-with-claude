# Harness Engineering with Claude: capstone runner.
# `make help` lists the targets. Every target is a thin wrapper around scripts/.

SHELL := /bin/bash
PYTHON ?= python3
export PYTHON

.DEFAULT_GOAL := help
.PHONY: help setup check-env test system1 system2 system3 system4 system4-live \
        offline run experiments brief package all clean

help: ## Show this help
	@awk 'BEGIN{FS=":.*## "} /^[a-zA-Z0-9_-]+:.*## /{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Task 1: copy the 4 reference solutions to work/, one venv each, pip install -e ".[dev]"
	@scripts/setup_all.sh

check-env: ## Verify Python per venv, API key / base URL visibility (never prints the key)
	@scripts/check_env.sh

test: ## Task 1: run all four test suites -> evidence/systemN/pytest.log (30+30+35+33)
	@scripts/test_all.sh

system1: ## Task 2: claims intake agent over 8 fixtures (API key)
	@scripts/run_system1.sh

system2: ## Task 3: context strategy + eval + control, then re-run its tests (API key)
	@scripts/run_system2.sh

system3: ## Task 4: Claude Code config validator + .claude/ structure (offline)
	@scripts/run_system3.sh

system4: ## Task 5: orchestrator shift C with recorded response, fork + recovery demos (offline)
	@scripts/run_system4.sh

system4-live: ## Task 5 extra: same shift against the real API (API key)
	@scripts/run_system4.sh --live

offline: setup test system3 system4 brief ## Everything that needs no API key

run: system3 system4 system1 system2 ## Tasks 2-5 (systems 1 and 2 need the API key)

experiments: ## Stand-out extras: model comparison, hard claims, position test, live shift (API key)
	@scripts/experiments.sh

brief: ## Task 7: collect metrics from evidence/ and render reflection-brief.md
	@$(PYTHON) scripts/make_brief.py

package: brief ## Task 6/7: dist/submission.zip (system1-4/ + brief at the top level)
	@scripts/package_submission.sh

all: setup test run brief package ## The full capstone, start to finish (API key)

clean: ## Remove work/ copies, venvs and dist/ (evidence/ is kept)
	rm -rf work dist
