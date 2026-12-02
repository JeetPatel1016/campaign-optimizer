from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campopt import datagen
from campopt.config import Settings
from campopt.db import models
from campopt.db.seed import upgrade
from campopt.db.session import make_engine
from campopt.lake import store
from campopt.pipeline import apply_budget
from campopt.policy.presets import PRESETS

HISTORY = 25


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[tuple[Session, Settings]]:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    settings = Settings(lake_root=tmp_path / "lake", sim_history_days=HISTORY, sim_horizon_days=60)
    with Session(make_engine(url)) as session:
        yield session, settings


def costrev(settings: Settings) -> pd.DataFrame:
    latest = store.latest_date(settings.lake_root)
    assert latest is not None
    return store.read_costrev(settings.lake_root, latest + timedelta(days=1), days=90)


def test_init_seeds_and_writes_history_once(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    assert datagen.init(session, settings, list(PRESETS.values()))
    assert session.scalar(select(func.count()).select_from(models.Campaign)) == 250
    start = datagen.make_world(settings).cfg.start_date
    assert store.latest_date(settings.lake_root) == start + timedelta(days=HISTORY - 1)
    assert not datagen.init(session, settings, list(PRESETS.values()))  # lake has data


def test_tick_plays_one_day_with_mysql_budgets(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    datagen.init(session, settings, list(PRESETS.values()))
    before = costrev(settings)
    day = store.latest_date(settings.lake_root)
    assert day is not None
    new_day = day + timedelta(days=1)

    apply_budget(session, "c003", 0.0, new_day, "cm")  # paused from the day about to be played
    session.commit()
    load_date = datagen.tick(session, settings)
    assert load_date == new_day + timedelta(days=1)
    assert store.latest_date(settings.lake_root) == new_day

    after = costrev(settings)
    played = after[pd.to_datetime(after["date"]) == pd.Timestamp(new_day)]
    assert "c003" not in set(played["campaign_id"]) and len(played) > 200

    # a replay reproduces the old days exactly; only revenue for recent days keeps arriving
    old = pd.Timestamp(day - timedelta(days=15))
    cols = ["campaign_id", "spend", "clicks", "revenue"]
    pd.testing.assert_frame_equal(
        before[pd.to_datetime(before["date"]) == old][cols].reset_index(drop=True),
        after[pd.to_datetime(after["date"]) == old][cols].reset_index(drop=True),
    )
    revisions = store.read(
        settings.lake_root, "revenue_revisions", load_date, load_date + timedelta(1)
    )
    assert len(revisions) > 0 and (revisions["age_days"] <= 10).all()


def test_tick_needs_an_initialised_lake(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    with pytest.raises(RuntimeError, match="init"):
        datagen.tick(session, settings)
