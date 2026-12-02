"""The REST API the CM screen and the scheduler use. Run with `uvicorn campopt.api.main:app`."""

from fastapi import APIRouter, FastAPI

from campopt.api import backtests, campaigns, llm, recommendations, rules, runs, strategy

app = FastAPI(title="Campaign Optimizer")
api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


for module in (strategy, rules, runs, recommendations, campaigns, llm, backtests):
    api.include_router(module.router)
app.include_router(api)
