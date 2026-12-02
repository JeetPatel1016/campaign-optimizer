"""The latest backtest table, as written by `campopt backtest`."""

import json
from typing import Any

from fastapi import APIRouter, HTTPException

from campopt.api.deps import SettingsDep

router = APIRouter(prefix="/backtests")


@router.get("/latest")
def latest_backtest(settings: SettingsDep) -> dict[str, Any]:
    if not settings.backtest_path.exists():
        raise HTTPException(404, "no backtest yet: run `campopt backtest`")
    result: dict[str, Any] = json.loads(settings.backtest_path.read_text())
    return result
