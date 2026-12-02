from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campopt.config import Settings
from campopt.db import models
from campopt.db.seed import seed, upgrade
from campopt.db.session import make_engine
from campopt.lake import store
from campopt.llm.advisor import SimulatedAdvisor
from campopt.pipeline import make_advisor, run_daily
from campopt.policy.presets import PRESETS
from campopt.sim import reporting
from campopt.sim.calibrate import simulate_static
from campopt.sim.config import SimConfig
from campopt.sim.world import World

DAY = 50


@pytest.fixture(scope="module")
def world() -> World:
    return simulate_static(SimConfig(seed=3, n_days=DAY))


@pytest.fixture(scope="module")
def lake(world: World, tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("lake")
    store.write(root, "costrev", reporting.costrev(world, DAY))
    store.write(root, "revenue_revisions", reporting.revenue_revisions(world, DAY))
    store.write(root, "trends", reporting.trends(world, DAY))
    return root


@pytest.fixture
def session(world: World, tmp_path: Path) -> Iterator[Session]:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    with Session(make_engine(url)) as s:
        seed(s, world, list(PRESETS.values()))
        yield s


def settings(lake: Path, **overrides: object) -> Settings:
    base = Settings(lake_root=lake, llm_mode="on", llm_max_calls_per_day=10)
    return base.model_copy(update=overrides)


def manual(session: Session, *cm_ids: int) -> None:
    """Switch auto-apply off for these CMs (all of them if none are given)."""
    for s in session.scalars(select(models.StrategySetting)):
        if not cm_ids or s.cm_id in cm_ids:
            s.auto_apply = False
    session.commit()


def recs(session: Session, run_id: int) -> dict[str, models.Recommendation]:
    rows = session.scalars(
        select(models.Recommendation).where(models.Recommendation.run_id == run_id)
    )
    return {r.campaign_id: r for r in rows}


def test_daily_run_writes_recommendations_and_applies_budgets(
    session: Session, world: World, lake: Path
) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    run_id = run_daily(session, day, settings(lake), SimulatedAdvisor())
    run = session.get(models.Run, run_id)
    assert run is not None and run.status == "done"

    got = recs(session, run_id)
    launched = {cid for cid, d in zip(world.ids, world.launch_day, strict=True) if d < DAY}
    assert set(got) == launched  # every campaign with data, nothing else
    assert run.campaigns == len(got) and sum(run.action_counts.values()) == len(got)
    assert all(r.decision == "auto" for r in got.values())

    changed = {cid for cid, r in got.items() if r.new_budget != r.budget}
    written = set(
        session.scalars(
            select(models.BudgetHistory.campaign_id).where(
                models.BudgetHistory.effective_date == day
            )
        )
    )
    assert written == changed
    for cid, r in got.items():
        campaign = session.get(models.Campaign, cid)
        assert campaign is not None
        assert (campaign.status == "paused") == (r.action == "pause")


def test_paused_campaigns_are_skipped_and_revived_ones_start_fresh(
    session: Session, world: World, lake: Path
) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    first, second = [cid for cid, d in zip(world.ids, world.launch_day, strict=True) if d == 0][:2]
    paused, revived = session.get(models.Campaign, first), session.get(models.Campaign, second)
    assert paused is not None and revived is not None
    paused.status = "paused"
    revived.resumed_on = day - timedelta(days=1)  # one day of data since the revive
    session.commit()

    got = recs(session, run_daily(session, day, settings(lake), SimulatedAdvisor()))
    assert first not in got
    assert got[second].action == "hold" and "not enough data" in got[second].reason


def test_without_auto_apply_recommendations_wait_for_the_cm(
    session: Session, world: World, lake: Path
) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    manual(session)
    before = session.scalar(select(func.count()).select_from(models.BudgetHistory))
    got = recs(session, run_daily(session, day, settings(lake), SimulatedAdvisor()))
    assert all(r.decision == "pending" for r in got.values())
    assert session.scalar(select(func.count()).select_from(models.BudgetHistory)) == before


def test_auto_apply_is_per_cm(session: Session, world: World, lake: Path) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    manual(session, 1)
    owner = dict(session.execute(select(models.Campaign.id, models.Campaign.owner_id)).all())
    got = recs(session, run_daily(session, day, settings(lake), SimulatedAdvisor()))
    assert {r.decision for r in got.values() if owner[r.campaign_id] == 1} == {"pending"}
    assert {r.decision for r in got.values() if owner[r.campaign_id] != 1} == {"auto"}


def test_llm_calls_are_stored_and_the_daily_cap_spans_runs(
    session: Session, world: World, lake: Path
) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    manual(session)
    cfg = settings(lake, llm_max_calls_per_day=2)
    first = run_daily(session, day, cfg, SimulatedAdvisor())
    run_daily(session, day, cfg, SimulatedAdvisor())  # a re-run the same day
    calls = session.scalars(select(models.LLMAssessment)).all()
    assert len(calls) == 2 and all(c.run_id == first for c in calls)
    run = session.get(models.Run, first)
    assert run is not None and run.llm_calls == 2 and run.llm_stats["candidates"] > 0


def test_a_queued_run_is_picked_up_by_id(session: Session, world: World, lake: Path) -> None:
    day = world.cfg.start_date + timedelta(days=DAY)
    queued = models.Run(as_of=day, status="queued")
    session.add(queued)
    session.commit()
    run_id = run_daily(session, day, settings(lake, llm_mode="off"), SimulatedAdvisor(), queued.id)
    assert run_id == queued.id
    assert session.scalar(select(func.count()).select_from(models.Run)) == 1
    session.refresh(queued)
    assert queued.status == "done" and queued.campaigns > 0


def test_a_blank_openai_key_uses_the_simulated_advisor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "")  # as copied from .env.example
    settings = Settings(_env_file=None)  # type: ignore[call-arg]  # ignore a local .env
    assert isinstance(make_advisor(settings), SimulatedAdvisor)
