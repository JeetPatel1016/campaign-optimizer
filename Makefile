UV ?= uv
BACKEND := backend
RUN := cd $(BACKEND) && $(UV) run

.PHONY: install test lint format backtest tune up

install:  ## Install Python 3.12 and all backend deps (incl. dev)
	cd $(BACKEND) && $(UV) sync --extra dev --extra llm

test:  ## Unit tests (no containers)
	$(RUN) pytest

lint:  ## Ruff lint + format check, mypy
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) mypy

format:  ## Auto-fix lint and format
	$(RUN) ruff check --fix .
	$(RUN) ruff format .

backtest:  ## Holdout backtest (Phase 4)
	@echo "backtest: not implemented yet (Phase 4)"; exit 1

tune:  ## Tune presets on the simulator (Phase 4)
	@echo "tune: not implemented yet (Phase 4)"; exit 1

up:  ## Full stack (Phase 6)
	docker compose up --build
