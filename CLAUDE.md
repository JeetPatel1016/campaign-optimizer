# CLAUDE.md

- [notes/handbook.md](notes/handbook.md) (private, gitignored) is the spec. Build in its phase order and tick tasks as they land. If something in it seems wrong, say so before changing it.
- Never name any company the author worked at, in code, docs or commits. All data is synthetic.
- Write tests with each milestone. The engine (`sim`, `model`, `policy`, `llm`, `evaluation`) never imports from `api`, `worker` or `db`.
- Prototype numbers in the handbook are targets; only results re-run on this code go in the README.
- Checks: from `backend/`, `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` (or `make lint test` once `make` is installed).
