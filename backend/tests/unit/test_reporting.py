from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from campopt.lake import store
from campopt.sim import reporting
from campopt.sim.calibrate import TARGETS, calibration, simulate_static
from campopt.sim.config import SimConfig
from campopt.sim.world import World

AS_OF = 40


@pytest.fixture(scope="module")
def world() -> World:
    return simulate_static(SimConfig(seed=3, n_days=AS_OF))


def test_costrev_reports_partial_recent_revenue(world: World) -> None:
    cr = reporting.costrev(world, AS_OF)
    assert cr["date"].max() == world.cfg.start_date + timedelta(days=AS_OF - 1)
    truth = reporting.truth(world).set_index(["date", "campaign_id"])["final_revenue"]
    reported = cr.set_index(["date", "campaign_id"])["revenue"]
    ratio = (reported / truth.loc[reported.index]).to_numpy()
    age = (cr["load_date"] - cr["date"]).map(lambda d: d.days - 1).to_numpy()
    assert (ratio[age >= world.cfg.maturity_full_age] == 1).all()
    assert (ratio[age == 0] < 1).all()
    assert (ratio <= 1).all()


def test_revisions_rise_to_final(world: World) -> None:
    rev = reporting.revenue_revisions(world, AS_OF)
    wide = rev.pivot_table(index=["date", "campaign_id"], columns="age_days", values="revenue")
    full = wide.dropna()  # campaign-days seen at every age
    assert len(full) > 0
    assert (full.diff(axis=1).iloc[:, 1:] >= 0).all().all()
    curve = full.sum() / full[world.cfg.maturity_full_age].sum()
    assert curve.iloc[-1] == pytest.approx(1.0)
    assert curve.is_monotonic_increasing


def test_nothing_reported_on_or_after_load_date(world: World) -> None:
    as_of = 20
    load = world.cfg.start_date + timedelta(days=as_of)
    assert (reporting.costrev(world, as_of)["date"] < load).all()
    assert (reporting.revenue_revisions(world, as_of)["load_date"] <= load).all()


def test_trends_scaled_0_to_100(world: World) -> None:
    tr = reporting.trends(world, AS_OF)
    peaks = tr.groupby(["topic", "country"])["interest"].max()
    assert (peaks == 100).all()
    assert tr["interest"].min() >= 0


def test_same_seed_same_tables() -> None:
    a = simulate_static(SimConfig(seed=4, n_days=15))
    b = simulate_static(SimConfig(seed=4, n_days=15))
    pd.testing.assert_frame_equal(reporting.costrev(a, 15), reporting.costrev(b, 15))


def test_lake_round_trip(world: World, tmp_path: Path) -> None:
    cr = reporting.costrev(world, AS_OF)
    store.write(tmp_path, "costrev", cr)
    store.write(tmp_path, "costrev", cr)  # rewriting replaces, doesn't duplicate
    load = world.cfg.start_date + timedelta(days=AS_OF)
    got = store.read_costrev(tmp_path, load, days=7)
    want = cr[cr["date"] >= load - timedelta(days=7)]
    assert len(got) == len(want)
    np.testing.assert_allclose(np.sort(got["revenue"]), np.sort(want["revenue"]))


@pytest.mark.parametrize("seed", [1, 7])
def test_calibration_in_range(seed: int) -> None:
    for name, value in calibration(simulate_static(SimConfig(seed=seed))).items():
        lo, hi = TARGETS[name]
        assert lo <= value <= hi, f"{name} = {value:.2f} outside {lo}-{hi}"
