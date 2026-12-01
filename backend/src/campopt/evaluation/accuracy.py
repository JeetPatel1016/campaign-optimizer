"""Estimator accuracy on one snapshot, against the simulator's hidden truth."""

from datetime import timedelta

import numpy as np

from campopt.model.estimator import estimate
from campopt.model.maturity import fit_maturity
from campopt.model.noise import fit_drift, fit_noise_by_source
from campopt.sim import reporting
from campopt.sim.world import World

WINDOW_DAYS = 90


def accuracy(
    world: World, as_of: int, half_life: float = 7.0, use_drift: bool = True
) -> dict[str, float]:
    """Model vs raw 7-day ROAS (revenue as reported) against true ROAS yesterday, in log terms."""
    cr = reporting.costrev(world, as_of)
    cr = cr[cr["date"] >= world.cfg.start_date + timedelta(days=as_of - WINDOW_DAYS)]
    maturity = fit_maturity(reporting.revenue_revisions(world, as_of))
    noise = fit_noise_by_source(cr)
    drift = fit_drift(cr, noise) if use_drift else 0.0
    est = estimate(cr, maturity, noise, half_life, drift)

    index = {cid: i for i, cid in enumerate(world.ids)}
    rows = est["campaign_id"].map(index).to_numpy()
    true = np.log(world.true_roas_at_budget[rows, as_of - 1])
    recent = cr[cr["date"] >= world.cfg.start_date + timedelta(days=as_of - 7)]
    raw = recent.groupby("campaign_id")[["revenue", "spend"]].sum()
    raw7 = np.log((raw["revenue"] / raw["spend"]).reindex(est["campaign_id"]).to_numpy())

    ok = np.isfinite(true) & np.isfinite(raw7)  # ran yesterday, has a raw 7-day ROAS
    model_err = est["mean_log"].to_numpy()[ok] - true[ok]
    raw_err = raw7[ok] - true[ok]
    sd = np.sqrt(est["var_log"].to_numpy()[ok])
    return {
        "campaigns": float(ok.sum()),
        "model_mae": float(np.mean(np.abs(model_err))),
        "raw7_mae": float(np.mean(np.abs(raw_err))),
        "model_bias": float(np.mean(model_err)),
        "raw7_bias": float(np.mean(raw_err)),
        "coverage_90": float(np.mean(np.abs(model_err) < 1.645 * sd)),
        "shifted": float(est["shifted"].sum()),
        "drift": drift,
    }
