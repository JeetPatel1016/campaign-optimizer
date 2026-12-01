"""Day-to-day noise in log ROAS: variance = sigma2 / spend + floor."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd

from campopt.model.maturity import FULL_AGE, Floats


@dataclass(frozen=True)
class NoiseModel:
    sigma2: float
    floor: float

    def variance(self, spend: npt.ArrayLike) -> Floats:
        out: Floats = self.sigma2 / np.asarray(spend, dtype=np.float64) + self.floor
        return out


def _mature(costrev: pd.DataFrame) -> pd.DataFrame:
    """Rows with final revenue, sorted, with log ROAS in column y."""
    df = costrev.copy()
    df["date"] = pd.to_datetime(df["date"])
    age = (pd.to_datetime(df["load_date"]) - df["date"]).dt.days - 1
    df = df[(age >= FULL_AGE) & (df["revenue"] > 0)].sort_values(["campaign_id", "date"])
    df["y"] = np.log(df["revenue"] / df["spend"])
    return df


def fit_noise(costrev: pd.DataFrame, trim: float = 0.01) -> NoiseModel:
    """Regress half the squared change in log ROAS between consecutive mature days on 1/spend.

    Differencing removes slow drift; the largest `trim` share of changes is dropped.
    """
    df = _mature(costrev)
    g = df.groupby("campaign_id")
    consecutive = g["date"].diff().dt.days == 1
    half_sq = 0.5 * g["y"].diff() ** 2
    inv_spend = 0.5 * (1 / df["spend"] + 1 / g["spend"].shift())
    x, target = inv_spend[consecutive].to_numpy(), half_sq[consecutive].to_numpy()
    keep = target <= np.quantile(target, 1 - trim)
    slope, intercept = np.polyfit(x[keep], target[keep], 1)
    return NoiseModel(sigma2=float(slope), floor=max(float(intercept), 0.0))


def fit_noise_by_source(costrev: pd.DataFrame, min_days: int = 20) -> dict[str, NoiseModel]:
    """One noise model per traffic source, since clicks per dollar differ by source.

    Sources with fewer than `min_days` mature days get the fit pooled over all sources.
    """
    pooled = fit_noise(costrev)
    out = {}
    for source, part in costrev.groupby("traffic_source"):
        enough = _mature(part)["date"].nunique() >= min_days
        out[str(source)] = fit_noise(part) if enough else pooled
    return out


MAX_DRIFT_LAG = 14


def fit_drift(costrev: pd.DataFrame, noise: dict[str, NoiseModel], trim: float = 0.01) -> float:
    """Daily variance q of random-walk drift in log ROAS.

    For mature days `lag` apart, half the squared change minus the two days' expected noise grows
    by about q / 2 per day of lag; the slope is fitted over lags 1..MAX_DRIFT_LAG that have pairs.
    Returns 0 when fewer than 3 lags have data (too little history to tell drift from noise).
    """
    df = _mature(costrev)
    model = df["traffic_source"].map(noise)
    df["s2"] = [m.sigma2 for m in model] / df["spend"] + [m.floor for m in model]
    # campaign x calendar-day grids, NaN where a campaign has no mature day
    days = pd.date_range(df["date"].min(), df["date"].max())
    y, s2 = (
        df.pivot(index="campaign_id", columns="date", values=col).reindex(columns=days).to_numpy()
        for col in ("y", "s2")
    )
    lags, excess = [], []
    for lag in range(1, min(MAX_DRIFT_LAG, len(days) - 1) + 1):
        half_sq = 0.5 * (y[:, lag:] - y[:, :-lag]) ** 2
        expected = 0.5 * (s2[:, lag:] + s2[:, :-lag])
        ok = np.isfinite(half_sq)
        if not ok.any():
            continue
        keep = ok & (half_sq <= np.quantile(half_sq[ok], 1 - trim))
        lags.append(lag)
        excess.append(float((half_sq - expected)[keep].mean()))
    if len(lags) < 3:
        return 0.0
    slope = np.polyfit(lags, excess, 1)[0]
    return max(2 * float(slope), 0.0)
