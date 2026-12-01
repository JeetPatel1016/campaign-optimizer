"""Run named policies over seeds and average their metrics."""

from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from campopt.evaluation.backtest import (
    Policy,
    model_policy,
    naive_policy,
    oracle_policy,
    run,
    static_policy,
)
from campopt.evaluation.metrics import metrics
from campopt.evaluation.tune import load
from campopt.policy.presets import PRESETS
from campopt.sim.config import SimConfig
from campopt.sim.world import World

TUNED_PATH = Path(__file__).parents[1] / "policy" / "tuned_presets.json"
BASELINES: dict[str, Callable[[World], Policy]] = {
    "static": static_policy,
    "naive": naive_policy,
    "oracle": oracle_policy,
}


def make_policy(name: str) -> Callable[[World], Policy]:
    """'static', 'naive', 'oracle', or '<preset>' / '<preset>-tuned' for the model."""
    if name in BASELINES:
        return BASELINES[name]
    preset, _, tuned = name.partition("-")
    return model_policy(load(TUNED_PATH)[preset] if tuned else PRESETS[preset])


def run_named(name: str, seed: int, days: int) -> dict[str, float]:
    return metrics(run(SimConfig(seed=seed, n_days=days), make_policy(name)))


def compare(
    names: Sequence[str], seeds: Sequence[int], days: int = 120, workers: int | None = None
) -> dict[str, dict[str, float]]:
    """Mean metrics per policy; pct_of_oracle is the mean of per-seed ratios."""
    names = list(dict.fromkeys([*names, "oracle"]))
    jobs = [(n, s) for n in names for s in seeds]
    with ProcessPoolExecutor(workers) as pool:
        results = list(pool.map(run_named, *zip(*jobs, strict=True), [days] * len(jobs)))
    by = {(n, s): r for (n, s), r in zip(jobs, results, strict=True)}
    out = {}
    for n in names:
        rows = [by[n, s] for s in seeds]
        mean = {k: sum(r[k] for r in rows) / len(rows) for k in rows[0]}
        ratios = [by[n, s]["profit"] / by["oracle", s]["profit"] for s in seeds]
        out[n] = {"pct_of_oracle": 100 * sum(ratios) / len(ratios), **mean}
    return out
