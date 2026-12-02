"""End to end against the running stack: tick, run, accept, and the next day uses the new budget.

Run with `make integration` (starts the stack with docker-compose.test.yml, then sets
CAMPOPT_API). Skipped otherwise.
"""

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

API = os.environ.get("CAMPOPT_API", "")
REPO = Path(__file__).parents[3]
pytestmark = pytest.mark.skipif(not API, reason="needs the stack: run `make integration`")


def tick() -> int:
    """Play one more simulated day in the scheduler container; returns the run it queued.

    The demo plays up to yesterday, so `--next-day` asks for the day after the lake's latest.
    """
    out = subprocess.run(
        ["docker", "compose", "exec", "-T", "scheduler", "campopt", "sim", "tick",
         "--post-run", "http://api:8000", "--next-day"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    match = re.search(r"queued run (\d+)", out)
    assert match, out
    return int(match.group(1))


def finished(run_id: int, timeout: float = 300) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run: dict[str, Any] = httpx.get(f"{API}/api/runs/{run_id}").json()
        if run["status"] == "done":
            return run
        assert run["status"] != "failed", run
        time.sleep(2)
    raise TimeoutError(f"run {run_id} still {run['status']}")


def manual_mode() -> None:
    """Switch auto-apply off for every CM: the volume may hold a demo database with it on."""
    for cm in httpx.get(f"{API}/api/cms").json():
        headers = {"X-CM-Id": str(cm["id"])}
        strategy = httpx.get(f"{API}/api/me", headers=headers).json()["strategy"]
        body = {**strategy, "auto_apply": False}
        assert httpx.put(f"{API}/api/me/strategy", json=body, headers=headers).status_code == 200


def test_tick_run_accept_and_the_next_day_uses_the_budget() -> None:
    assert httpx.get(f"{API}/api/health").json() == {"status": "ok"}
    manual_mode()
    run = finished(tick())
    recs = httpx.get(f"{API}/api/recommendations", params={"run": run["id"]}).json()
    assert recs and all(r["decision"] == "pending" for r in recs)  # auto-apply is off

    rec = next(r for r in recs if r["new_budget"] > 0 and abs(r["new_budget"] - r["budget"]) > 1)
    decided = httpx.post(
        f"{API}/api/recommendations/{rec['id']}/decision", json={"decision": "accepted"}
    )
    assert decided.status_code == 200 and decided.json()["decision"] == "accepted"
    budgets = httpx.get(f"{API}/api/campaigns/{rec['campaign_id']}").json()["budgets"]
    assert budgets[-1]["effective_date"] == run["as_of"]
    assert budgets[-1]["budget"] == pytest.approx(rec["new_budget"], abs=0.001)

    finished(tick())  # plays the run's day
    daily = httpx.get(f"{API}/api/campaigns/{rec['campaign_id']}").json()["daily"]
    [played] = [d for d in daily if d["date"] == run["as_of"]]
    assert 0.84 * rec["new_budget"] <= played["spend"] <= rec["new_budget"] * 1.001  # delivery
