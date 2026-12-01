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
from campopt.llm.advisor import SimulatedAdvisor
from campopt.llm.layer import LLMLayer
from campopt.policy.presets import PRESETS
from campopt.sim.config import SimConfig
from campopt.sim.world import World

TUNED_PATH = Path(__file__).parents[1] / "policy" / "tuned_presets.json"
BASELINES: dict[str, Callable[[World], Policy]] = {
    "static": static_policy,
    "naive": naive_policy,
    "oracle": oracle_policy,
}


def run_named(name: str, seed: int, days: int) -> dict[str, float]:
    """'static', 'naive', 'oracle', or a preset: '<preset>[-tuned][+llm]'.

    '+llm' adds the LLM layer in 'on' mode with the simulated advisor, and reports its calls.
    """
    cfg = SimConfig(seed=seed, n_days=days)
    if name in BASELINES:
        return metrics(run(cfg, BASELINES[name]))
    base, _, llm = name.partition("+")
    preset, _, tuned = base.partition("-")
    layers: list[LLMLayer] = []

    def new_layer() -> LLMLayer:
        layers.append(LLMLayer(SimulatedAdvisor(), mode="on"))
        return layers[-1]

    params = load(TUNED_PATH)[preset] if tuned else PRESETS[preset]
    out = metrics(run(cfg, model_policy(params, llm=new_layer if llm else None)))
    if layers:
        days_run = layers[0].daily
        for key in ("candidates", "cache_hits", "flat", "calls", "skipped_budget", "cost"):
            out[f"llm_{key}_per_day"] = sum(d[key] for d in days_run) / len(days_run)
    return out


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
        mean = {k: sum(r[k] for r in rows) / len(rows) for k in rows[0]}  # same keys per name
        ratios = [by[n, s]["profit"] / by["oracle", s]["profit"] for s in seeds]
        out[n] = {"pct_of_oracle": 100 * sum(ratios) / len(ratios), **mean}
    return out
