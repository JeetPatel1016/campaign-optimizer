UV ?= uv
BACKEND := backend
RUN := cd $(BACKEND) && $(UV) run

.PHONY: install test lint format backtest tune up integration api-client

install:  ## Install Python 3.12 and all backend deps (incl. dev)
	cd $(BACKEND) && $(UV) sync --extra dev --extra llm

test:  ## Backend tests, no containers (includes a ~15 s backtest smoke test)
	$(RUN) pytest

lint:  ## Ruff lint + format check, mypy
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) mypy

format:  ## Auto-fix lint and format
	$(RUN) ruff check --fix .
	$(RUN) ruff format .

backtest:  ## Holdout backtest, saved where the demo's Backtests page reads it (a few minutes)
	docker compose --profile tools run --build --rm tools backtest \
		--policies static naive conservative-tuned balanced-tuned aggressive-tuned

tune:  ## Re-tune the presets on the tuning seeds; rewrites policy/tuned_presets.json (slow)
	$(RUN) campopt tune

api-client:  ## Regenerate the web's typed API client after API changes
	$(RUN) campopt api-schema
	cd web && npm run gen:api

up:  ## The demo stack
	docker compose up --build

integration: export CAMPOPT_API = http://localhost:8000
integration:  ## Stack end to end (no auto-apply, no LLM calls; keeps data volumes)
	docker compose -f docker-compose.yml -f docker-compose.test.yml up -d --build --wait api worker scheduler
	$(RUN) pytest tests/integration -v
