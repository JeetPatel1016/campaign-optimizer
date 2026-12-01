import dataclasses
from pathlib import Path

import numpy as np
import pytest

import campopt
from campopt.evaluation.backtest import (
    START_DAY,
    Policy,
    View,
    model_policy,
    run,
    static_policy,
)
from campopt.evaluation.metrics import metrics
from campopt.evaluation.tune import HOLDOUT_SEEDS, tune
from campopt.policy.presets import PRESETS
from campopt.sim.config import SimConfig
from campopt.sim.world import Floats, World

ENGINE = Path(campopt.__file__).parent


@pytest.mark.parametrize("package", ["model", "policy", "llm"])
def test_engine_never_touches_the_simulator(package: str) -> None:
    """The model and policy only see lake data, so they may not import the sim or evaluation."""
    for path in (ENGINE / package).glob("*.py"):
        source = path.read_text()
        assert "campopt.sim" not in source and "campopt.evaluation" not in source, path


def test_view_carries_no_world() -> None:
    assert all(f.type is not World for f in dataclasses.fields(View))


def test_paused_stays_paused() -> None:
    def factory(world: World) -> Policy:
        def policy(view: View) -> Floats:
            if view.day == START_DAY:
                return np.zeros_like(view.budget)  # pause everything
            return view.launch_budget  # then try to restart everything

        return policy

    world = run(SimConfig(seed=5, n_days=30), factory)
    launched = world.launch_day <= START_DAY
    assert (world.spend[launched, START_DAY:] == 0).all()
    assert (world.spend[~launched, START_DAY:].sum(axis=1) > 0).any()  # later launches still run


def test_model_beats_static_budgets() -> None:
    cfg = SimConfig(seed=2, n_days=60)
    model = metrics(run(cfg, model_policy(PRESETS["balanced"])))
    static = metrics(run(cfg, static_policy))
    assert model["profit"] > static["profit"]


def test_tuning_refuses_holdout_seeds() -> None:
    with pytest.raises(ValueError, match="holdout"):
        tune(PRESETS["balanced"], seeds=[1, HOLDOUT_SEEDS[0]])
