"""Empirical-Bayes priors for log ROAS: vertical -> topic effects plus a country effect.

Each level's group means are shrunk toward zero by between / (between + within / n), so a group
with few campaigns leans on the level above it. The prior for a campaign is the sum of its
effects; its variance is the spread between campaigns left after the effects. A campaign that
shaped the priors gets group means computed without itself, so its own data isn't counted twice.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]

FIT_MAX_VAR = 0.02  # campaigns with a less certain flat estimate don't shape the priors
MIN_PRIOR_VAR = 0.01


@dataclass(frozen=True)
class Prior:
    mean: Floats  # per campaign
    var: float


def _shrunk_effect(r: Floats, groups: Ints) -> tuple[Floats, Floats]:
    """Shrunk mean of `r` per group code, and per row the same with that row left out."""
    n = np.bincount(groups)
    totals = np.bincount(groups, r)
    has = n > 0
    means = totals / np.maximum(n, 1)
    within = float(np.sum((r - means[groups]) ** 2)) / max(len(r) - int(has.sum()), 1)
    between = max(float(np.var(means[has]) - np.mean(within / n[has])), 0.0)

    def shrunk(total: Floats, count: Ints) -> Floats:
        k = np.maximum(count, 1)
        out: Floats = np.where(count > 0, total / k * between / (between + within / k), 0.0)
        return out

    return shrunk(totals, n), shrunk(totals[groups] - r, n[groups] - 1)


def fit_priors(m: Floats, v: Floats, vertical: Ints, topic: Ints, country: Ints) -> Prior:
    """Fit from flat estimates `m` (mean log ROAS) with estimation variances `v`."""
    fit = v < FIT_MAX_VAR
    base = float(np.mean(m[fit]))
    r = m[fit] - base
    effects = []
    for codes in (vertical, topic, country):  # topic is fit on what vertical leaves, etc.
        group_effect, left_out = _shrunk_effect(r, codes[fit])
        effect = np.zeros(codes.max() + 1)
        effect[: group_effect.size] = group_effect
        per_campaign = effect[codes]
        per_campaign[fit] = left_out
        r = r - left_out
        effects.append(per_campaign)
    var = max(float(np.var(r) - np.mean(v[fit])), MIN_PRIOR_VAR)
    return Prior(mean=base + np.sum(effects, axis=0), var=var)
