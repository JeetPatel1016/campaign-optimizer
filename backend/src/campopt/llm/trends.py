"""Google Trends-style search interest: providers, demand features and the flat pre-check."""

from datetime import date, timedelta
from typing import Protocol

import numpy as np
import numpy.typing as npt
import pandas as pd

Floats = npt.NDArray[np.float64]

HISTORY_DAYS = 392  # the last 28 days plus the same 28 a year (364 days) earlier
FLAT_THRESHOLD = 0.05  # every feature moving less than this counts as flat demand
WEEKS = 16


class TrendsProvider(Protocol):
    def interest(self, topic: str, country: str, end: date, days: int) -> Floats:
        """Daily interest (0-100) for the `days` days before `end`, oldest first."""
        ...


class SyntheticTrends:
    """Reads the simulator's trends table, as dates x (topic, country) columns."""

    def __init__(self, wide: pd.DataFrame) -> None:
        self.wide = wide

    @classmethod
    def from_long(cls, df: pd.DataFrame) -> "SyntheticTrends":
        """From lake rows with date, topic, country and interest columns."""
        df = df.assign(date=pd.to_datetime(df["date"]).dt.date)  # lake dates arrive as timestamps
        return cls(df.pivot_table(index="date", columns=["topic", "country"], values="interest"))

    def interest(self, topic: str, country: str, end: date, days: int) -> Floats:
        series = self.wide[(topic, country)]
        window = series[(series.index >= end - timedelta(days=days)) & (series.index < end)]
        return window.to_numpy(np.float64)


def features(series: Floats) -> dict[str, float]:
    """Demand features from a HISTORY_DAYS series ending yesterday."""
    s = np.maximum(series, 1.0)  # Trends reports 0 for very low interest
    slope = np.polyfit(np.arange(28), np.log(s[-28:]), 1)[0]
    return {
        "momentum_7v28": float(s[-7:].mean() / s[-35:-7].mean() - 1),
        "slope_28d": float(np.exp(28 * slope) - 1),
        "yoy": float(s[-28:].mean() / s[-392:-364].mean() - 1),
        "seasonal_outlook_14d": float(s[-364:-350].mean() / s[-378:-364].mean() - 1),
    }


def weekly_means(series: Floats) -> list[float]:
    """The last WEEKS weeks of interest as weekly means, oldest first."""
    return [round(float(w), 1) for w in series[-7 * WEEKS :].reshape(WEEKS, 7).mean(axis=1)]


def is_flat(feats: dict[str, float]) -> bool:
    return all(abs(v) < FLAT_THRESHOLD for v in feats.values())
