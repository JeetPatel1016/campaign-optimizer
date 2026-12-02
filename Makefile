UV ?= uv
BACKEND := backend
RUN := cd $(BACKEND) && $(UV) run

.PHONY: install test lint format backtest tune up integration api-client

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

api-client:  ## Regenerate the web's typed API client after API changes
	$(RUN) campopt api-schema
	cd web && npm run gen:api

up:  ## The demo stack
	docker compose up --build

integration: export CAMPOPT_API = http://localhost:8000
integration:  ## Stack end to end (no auto-apply, no LLM calls; keeps data volumes)
	docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build --wait api worker scheduler
	$(RUN) pytest tests/integration -v
