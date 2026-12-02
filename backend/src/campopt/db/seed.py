"""Demo data: 3 campaign managers, the simulator's campaigns, presets, rules and strategies."""

from collections.abc import Sequence
from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campopt.db import models
from campopt.policy.presets import Preset
from campopt.policy.rules import DEFAULT_RULES, HardRule
from campopt.sim.world import World

ALEMBIC_INI = Path(__file__).parents[3] / "alembic.ini"
CM_NAMES = ("Avery", "Jordan", "Riley")
NAME_TEMPLATES = ("Best {} Deals", "Compare {} Quotes", "Top {} Offers", "{} Buyer's Guide")
ACRONYMS = {"ai": "AI", "cnc": "CNC", "crm": "CRM", "voip": "VoIP"}


def upgrade(url: str) -> None:
    """Apply all migrations to the database at `url`."""
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def campaign_name(index: int, topic: str, country: str) -> str:
    title = " ".join(ACRONYMS.get(w, w.capitalize()) for w in topic.split())
    return f"{NAME_TEMPLATES[index % len(NAME_TEMPLATES)].format(title)} - {country}"


def seed(
    session: Session,
    world: World,
    presets: Sequence[Preset],
    rules: Sequence[HardRule] = DEFAULT_RULES,
    target_roas: float = 1.2,
    default_preset: str = "balanced",
    auto_apply: bool = True,
) -> None:
    """Presets are always refreshed; everything else is added only to an empty database."""
    for p in presets:
        session.merge(models.Preset(**asdict(p)))
    if session.scalar(select(func.count()).select_from(models.Campaign)):
        session.commit()
        return

    cms = [models.CMUser(name=name) for name in CM_NAMES]
    session.add_all(cms)
    session.flush()
    for cm in cms:
        session.add(
            models.StrategySetting(
                cm_id=cm.id,
                preset_name=default_preset,
                target_roas=target_roas,
                auto_apply=auto_apply,
            )
        )
        for r in rules:
            session.add(
                models.HardRule(
                    cm_id=cm.id,
                    name=r.name,
                    metric=r.metric,
                    window_days=r.window,
                    op=r.op,
                    threshold=r.threshold,
                    min_spend=r.min_spend,
                )
            )

    cfg = world.cfg
    launches = []
    for i, cid in enumerate(world.ids):
        topic = world.topics[world.topic[i]]
        country = list(cfg.countries)[world.country[i]]
        launch_date = cfg.start_date + timedelta(days=int(world.launch_day[i]))
        budget = round(float(world.launch_budget[i]), 2)
        launches.append((cid, launch_date, budget))
        session.add(
            models.Campaign(
                id=cid,
                name=campaign_name(i, topic, country),
                vertical=list(cfg.verticals)[world.topic_vertical[world.topic[i]]],
                topic=topic,
                country=country,
                traffic_source=cfg.sources[world.source[i]],
                owner_id=cms[i % len(cms)].id,
                launch_date=launch_date,
                launch_budget=budget,
                status="active",
            )
        )
    session.flush()  # campaigns must exist before rows that reference them
    session.add_all(
        models.BudgetHistory(campaign_id=cid, effective_date=day, budget=budget, source="cm")
        for cid, day, budget in launches
    )
    session.commit()
