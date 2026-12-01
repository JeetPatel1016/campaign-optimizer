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
    by about q / 2 per day of lag; the slope is fitted over lags 1..MAX_DRIFT_LAG.
    """
    df = _mature(costrev)
    model = df["traffic_source"].map(noise)
    df["s2"] = [m.sigma2 for m in model] / df["spend"] + [m.floor for m in model]
    df = df[["campaign_id", "date", "y", "s2"]]
    excess = []
    for lag in range(1, MAX_DRIFT_LAG + 1):
        later = df.assign(date=df["date"] - pd.Timedelta(days=lag))
        pairs = df.merge(later, on=["campaign_id", "date"], suffixes=("", "_later"))
        half_sq = 0.5 * (pairs["y_later"] - pairs["y"]) ** 2
        keep = half_sq <= half_sq.quantile(1 - trim)
        expected = 0.5 * (pairs["s2"] + pairs["s2_later"])
        excess.append(float((half_sq - expected)[keep].mean()))
    slope = np.polyfit(np.arange(1, MAX_DRIFT_LAG + 1), excess, 1)[0]
    return max(2 * float(slope), 0.0)
