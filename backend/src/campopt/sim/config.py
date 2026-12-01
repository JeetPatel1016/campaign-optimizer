"""Simulator settings.

Values are assumptions, not fitted to real data.
"""

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class SimConfig:
    seed: int = 7
    n_days: int = 120  # simulated days; day 0 is the first campaign day
    start_date: date = date(2026, 1, 1)  # calendar date of day 0
    history_days: int = 400  # demand history before day 0, for year-over-year features

    # Portfolio
    n_campaigns: int = 250
    late_launch_frac: float = 0.30  # cold starts
    late_launch_days: tuple[int, int] = (1, 72)
    verticals: dict[str, tuple[str, ...]] = field(
        default_factory=lambda: {
            "insurance": ("auto insurance", "home insurance", "life insurance", "pet insurance"),
            "health": ("dental implants", "hearing aids", "senior living", "weight loss"),
            "finance": ("personal loans", "debt relief", "credit cards", "mortgage refinance"),
            "home services": ("solar panels", "home security", "roofing", "walk-in tubs"),
            "ai": ("ai writing tools", "ai image generators", "ai chatbots", "ai courses"),
            "industrial": ("forklifts", "generators", "cnc machines", "warehouse shelving"),
            "business": ("payroll software", "business loans", "voip phones", "crm software"),
            "fashion": ("designer handbags", "sneakers", "plus-size clothing", "wedding dresses"),
            "lifestyle": ("meal kits", "dating apps", "cruises", "fitness apps"),
        }
    )
    # Country code -> relative share of campaigns
    countries: dict[str, float] = field(
        default_factory=lambda: {
            "US": 5,
            "GB": 2,
            "AU": 2,
            "FR": 2,
            "IN": 2,
            "KR": 2,
            "NZ": 2,
            "DK": 2,
            "BR": 2,
            "CA": 1,
            "DE": 1,
            "ES": 1,
            "IT": 1,
            "NL": 1,
            "SE": 1,
            "NO": 1,
            "FI": 1,
            "IE": 1,
            "CH": 1,
            "AT": 1,
            "BE": 1,
            "PL": 1,
            "PT": 1,
            "JP": 1,
            "SG": 1,
            "MY": 1,
            "PH": 1,
            "ID": 1,
            "TH": 1,
            "MX": 1,
            "AR": 1,
            "CL": 1,
            "CO": 1,
            "ZA": 1,
            "AE": 1,
        }
    )
    southern_hemisphere: tuple[str, ...] = ("AU", "NZ", "BR", "AR", "CL", "ZA")  # season flipped
    sources: tuple[str, ...] = ("google", "facebook", "taboola", "bing")

    # True ROAS: log R = log(base) + effects + shifts - fatigue + demand - diminishing returns
    base_roas: float = 1.30
    sd_vertical: float = 0.10
    sd_topic: float = 0.08  # within its vertical
    sd_country: float = 0.08
    sd_source: float = 0.06
    sd_campaign: float = 0.22

    shift_rate: float = 1 / 15  # per campaign-day (2-4 every 45 days)
    shift_sd: float = 0.25
    shift_persistent_frac: float = 0.2  # the rest are blips that fade
    shift_blip_half_life: float = 7.0

    fatigue_per_day: float = 0.001
    demand_beta: float = 0.5
    elasticity_range: tuple[float, float] = (0.10, 0.35)

    # Budgets and delivery
    launch_budget_median: float = 80.0
    launch_budget_log_sd: float = 0.6
    budget_cap_mult: float = 8.0  # of launch budget
    budget_floor: float = 10.0  # oracle pauses below this
    delivery_range: tuple[float, float] = (0.85, 1.0)  # spend / budget
    cpc_median: dict[str, float] = field(
        default_factory=lambda: {"google": 0.55, "bing": 0.45, "facebook": 0.35, "taboola": 0.25}
    )
    cpc_log_sd: float = 0.3
    revenue_noise_k: float = 0.12  # daily revenue CV = 1 / sqrt(k * clicks)

    # Reporting delay: share reported by age a = (1 - exp(-(a + 1) / tau)) ** jitter
    maturity_tau: dict[str, float] = field(
        default_factory=lambda: {"google": 1.0, "bing": 1.2, "facebook": 1.6, "taboola": 2.6}
    )
    maturity_jitter_sd: float = 0.25  # jitter = exp(normal(0, sd)) per campaign-day
    maturity_full_age: int = 10  # fully reported from this age

    # Search demand (log scale), per topic x country
    season_amp: float = 0.15  # annual; southern hemisphere in opposite phase
    weekly_amp: float = 0.04
    rw_sd_vertical: float = 0.006  # daily random-walk steps
    rw_sd_topic: float = 0.006
    rw_sd_country: float = 0.004
    demand_event_rate: float = 1 / 180  # per series-day
    demand_event_sd: float = 0.20
    demand_event_persistent_frac: float = 0.5
    demand_event_half_life: float = 10.0
