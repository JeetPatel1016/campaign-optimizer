from dataclasses import replace
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from campopt.db import models
from campopt.db.seed import ALEMBIC_INI, campaign_name, seed, upgrade
from campopt.db.session import make_engine
from campopt.policy.presets import PRESETS
from campopt.sim.config import SimConfig
from campopt.sim.world import World

TABLES = {
    "cm_users",
    "campaigns",
    "budget_history",
    "hard_rules",
    "strategy_settings",
    "presets",
    "runs",
    "recommendations",
    "llm_assessments",
}


def count(session: Session, model: type[models.Base]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_migration_creates_and_drops_all_tables(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    assert set(inspect(make_engine(url)).get_table_names()) >= TABLES

    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    command.downgrade(config, "base")
    assert not TABLES & set(inspect(make_engine(url)).get_table_names())


def test_seed_is_complete_and_idempotent(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    world = World(SimConfig(seed=7))
    with Session(make_engine(url)) as session:
        seed(session, world, list(PRESETS.values()))
        changed = replace(PRESETS["balanced"], p_up=0.5)
        seed(session, world, [changed])  # second run: refresh presets only

        assert count(session, models.CMUser) == 3
        assert count(session, models.Campaign) == len(world.ids)
        assert count(session, models.BudgetHistory) == len(world.ids)
        assert count(session, models.HardRule) == 3 * 3
        assert count(session, models.StrategySetting) == 3
        assert count(session, models.Preset) == 3
        balanced = session.get(models.Preset, "balanced")
        assert balanced is not None and balanced.p_up == 0.5

        c = session.get(models.Campaign, "c000")
        assert c is not None and c.status == "active" and c.resumed_on is None
        assert c.name == campaign_name(0, c.topic, c.country)


def test_campaign_names_read_like_real_campaigns() -> None:
    assert campaign_name(1, "auto insurance", "CA") == "Compare Auto Insurance Quotes - CA"
    assert campaign_name(2, "cnc machines", "SE") == "Top CNC Machines Offers - SE"
    assert campaign_name(0, "ai chatbots", "US") == "Best AI Chatbots Deals - US"
