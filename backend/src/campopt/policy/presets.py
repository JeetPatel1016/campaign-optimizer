"""Strategy presets. margin, max_up and max_down are fixed risk limits; the rest get tuned."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    name: str
    margin: float  # scale up only if confident ROAS beats target * (1 + margin)
    max_up: float  # largest budget increase per step
    max_down: float  # largest budget cut per step
    p_up: float
    p_down: float
    p_pause: float
    half_life: float  # days
    cooldown: int  # days to wait after a budget change
    min_spend: float  # weighted spend needed before acting


# Tunable values start mid-search-space; Phase 4 tuning replaces them.
PRESETS = {
    p.name: p
    for p in (
        Preset("conservative", 0.10, 0.15, 0.25, 0.90, 0.75, 0.90, 7, 2, 100),
        Preset("balanced", 0.05, 0.25, 0.30, 0.90, 0.75, 0.90, 7, 2, 100),
        Preset("aggressive", 0.00, 0.50, 0.40, 0.90, 0.75, 0.85, 7, 2, 100),
    )
}
