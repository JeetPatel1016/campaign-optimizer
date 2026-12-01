"""Tune a preset on the simulator: one pass of coordinate descent over the search space.

Score = mean over the tuning seeds of (profit - FALSE_KILL_PENALTY * false kills). Risk limits
(margin, max_up, max_down) and p_pause stay fixed. Never tune on the holdout seeds.
"""

import json
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import partial
from pathlib import Path
from typing import Any

from campopt.evaluation.backtest import model_policy, run
from campopt.evaluation.metrics import metrics
from campopt.policy.presets import Preset
from campopt.sim.config import SimConfig

TUNE_SEEDS = (1, 2, 3)
HOLDOUT_SEEDS = (7, 11, 13, 17)
FALSE_KILL_PENALTY = 5000.0
SEARCH: dict[str, list[Any]] = {
    "p_up": [0.70, 0.80, 0.90, 0.95],
    "p_down": [0.65, 0.75, 0.85],
    "half_life": [4, 7, 10, 14],
    "cooldown": [1, 2, 3],
    "min_spend": [50, 100, 200],
}
LOG = partial(print, flush=True)


def evaluate(preset: Preset, seed: int, days: int = 120) -> dict[str, float]:
    return metrics(run(SimConfig(seed=seed, n_days=days), model_policy(preset)))


def tune(
    preset: Preset,
    seeds: Sequence[int] = TUNE_SEEDS,
    days: int = 120,
    workers: int | None = None,
    log: Callable[[str], None] = LOG,
) -> Preset:
    if set(seeds) & set(HOLDOUT_SEEDS):
        raise ValueError(f"tuning seeds overlap the holdout seeds {HOLDOUT_SEEDS}")

    def scores(candidates: list[Preset]) -> list[float]:
        jobs = [(c, s) for c in candidates for s in seeds]
        with ProcessPoolExecutor(workers) as pool:
            results = list(pool.map(evaluate, *zip(*jobs, strict=True), [days] * len(jobs)))
        per = [r["profit"] - FALSE_KILL_PENALTY * r["false_kills"] for r in results]
        return [sum(per[i : i + len(seeds)]) / len(seeds) for i in range(0, len(per), len(seeds))]

    best, best_score = preset, scores([preset])[0]
    log(f"{preset.name}: start score {best_score:,.0f}")
    for param, values in SEARCH.items():
        candidates = [replace(best, **{param: v}) for v in values if v != getattr(best, param)]
        for c, s in zip(candidates, scores(candidates), strict=True):
            log(f"  {param}={getattr(c, param)}: {s:,.0f}")
            if s > best_score:
                best, best_score = c, s
        log(f"  -> {param}={getattr(best, param)} (score {best_score:,.0f})")
    return best


def save(presets: Sequence[Preset], path: Path) -> None:
    path.write_text(json.dumps([asdict(p) for p in presets], indent=2) + "\n")


def load(path: Path) -> dict[str, Preset]:
    return {d["name"]: Preset(**d) for d in json.loads(path.read_text())}
