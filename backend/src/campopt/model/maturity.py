"""Revenue maturity: the share of a day's final revenue reported by each age."""

import numpy as np
import numpy.typing as npt
import pandas as pd

FULL_AGE = 10  # revenue is treated as final from this age

Floats = npt.NDArray[np.float64]


def _curve(wide: pd.DataFrame) -> Floats:
    totals = wide.sum().to_numpy()
    return np.minimum(np.maximum.accumulate(totals / totals[FULL_AGE]), 1.0)


def fit_maturity(revisions: pd.DataFrame, min_days: int = 20) -> dict[str, Floats]:
    """Per source, M[age] for ages 0..FULL_AGE from days that reached FULL_AGE.

    Sources with fewer than `min_days` such days get the curve pooled over all sources.
    """
    wide = revisions.pivot_table(
        index=["traffic_source", "date", "campaign_id"],
        columns="age_days",
        values="revenue",
        aggfunc="sum",
    )[list(range(FULL_AGE + 1))].dropna()
    pooled = _curve(wide)
    curves = {}
    for source, part in wide.groupby(level="traffic_source"):
        n_days = part.index.get_level_values("date").nunique()
        curves[str(source)] = _curve(part) if n_days >= min_days else pooled
    return curves
