"""Shift detection: the last 5 days against the 28 before them."""

import numpy as np
import numpy.typing as npt

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]

RECENT_DAYS = 5
BASE_DAYS = 28
SHIFT_Z = 3.0  # |z| above this marks a campaign shifted


def shift_z(code: Ints, age: Ints, y: Floats, precision: Floats, n: int) -> Floats:
    """z-score of recent vs base mean log ROAS per campaign, with no prior and no decay.

    `precision` is each row's weight (0 for rows without a usable y). Campaigns missing either
    window get z = 0.
    """
    recent = age < RECENT_DAYS
    base = (age >= RECENT_DAYS) & (age < RECENT_DAYS + BASE_DAYS)
    y = np.where(precision > 0, y, 0.0)
    w_r = np.bincount(code, precision * recent, n)
    w_b = np.bincount(code, precision * base, n)
    ok = (w_r > 0) & (w_b > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        m_r = np.bincount(code, precision * recent * y, n) / w_r
        m_b = np.bincount(code, precision * base * y, n) / w_b
        z = (m_r - m_b) / np.sqrt(1 / w_r + 1 / w_b)
    out: Floats = np.where(ok, z, 0.0)
    return out
