from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from campopt.api import deps
from campopt.api.main import app
from campopt.config import Settings
from campopt.db import models
from campopt.db.seed import seed, upgrade
from campopt.db.session import make_engine, make_sessions
from campopt.policy.presets import PRESETS
from campopt.sim.config import SimConfig
from campopt.sim.world import World

CM1 = {"X-CM-Id": "1"}
CM2 = {"X-CM-Id": "2"}


@pytest.fixture(scope="module")
def world() -> World:
    return World(SimConfig(seed=7))


@pytest.fixture
def sessions(world: World, tmp_path: Path) -> sessionmaker[Session]:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    factory = make_sessions(make_engine(url))
    with factory() as s:
        seed(s, world, list(PRESETS.values()))
    return factory


@pytest.fixture
def queued() -> list[int]:
    return []


@pytest.fixture
def client(
    sessions: sessionmaker[Session], queued: list[int], tmp_path: Path
) -> Iterator[TestClient]:
    def session() -> Iterator[Session]:
        with sessions() as s:
            yield s

    app.dependency_overrides = {
        deps.get_session: session,
        deps.get_enqueue: lambda: queued.append,
        deps.get_settings: lambda: Settings(lake_root=tmp_path / "empty-lake"),
    }
    yield TestClient(app)
    app.dependency_overrides = {}


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_cms_me_and_strategy(client: TestClient) -> None:
    assert [c["name"] for c in client.get("/api/cms").json()] == ["Avery", "Jordan", "Riley"]
    me = client.get("/api/me", headers=CM1).json()
    assert me["strategy"] == {"preset": "balanced", "target_roas": 1.2}
    assert client.get("/api/me").status_code == 422  # header missing
    assert client.get("/api/me", headers={"X-CM-Id": "99"}).status_code == 404

    body = {"preset": "aggressive", "target_roas": 1.3}
    assert client.put("/api/me/strategy", json=body, headers=CM1).json()["strategy"] == body
    bad = client.put("/api/me/strategy", json={"preset": "yolo", "target_roas": 1.3}, headers=CM1)
    assert bad.status_code == 422
    assert len(client.get("/api/presets").json()) == 3


def test_rules_are_scoped_to_their_cm(client: TestClient) -> None:
    assert len(client.get("/api/rules", headers=CM1).json()) == 3
    rule = {"name": "CPC spike", "metric": "roas", "window_days": 3, "op": "<", "threshold": 0.3,
            "min_spend": 50}  # fmt: skip
    created = client.post("/api/rules", json=rule, headers=CM1).json()
    assert created["name"] == "CPC spike" and len(client.get("/api/rules", headers=CM1).json()) == 4

    rid = created["id"]
    patched = client.patch(f"/api/rules/{rid}", json={"enabled": False}, headers=CM1).json()
    assert patched["enabled"] is False and patched["threshold"] == 0.3
    assert client.patch(f"/api/rules/{rid}", json={"enabled": True}, headers=CM2).status_code == 404
    assert client.delete(f"/api/rules/{rid}", headers=CM1).status_code == 204
    assert len(client.get("/api/rules", headers=CM1).json()) == 3


def test_queue_a_run(client: TestClient, queued: list[int]) -> None:
    run = client.post("/api/runs").json()
    assert run["status"] == "queued" and run["as_of"] == date.today().isoformat()  # empty lake
    assert queued == [run["id"]]
    chosen = client.post("/api/runs", json={"as_of": "2026-03-02"}).json()
    assert chosen["as_of"] == "2026-03-02"
    assert [r["id"] for r in client.get("/api/runs").json()] == [chosen["id"], run["id"]]
    assert client.get("/api/runs/999").status_code == 404


def add_run(sessions: sessionmaker[Session]) -> tuple[int, int]:
    """A finished run with one scale-up (c000) and one uncertain hold (c003); returns rec ids."""
    with sessions() as s:
        run = models.Run(as_of=date(2026, 3, 2), status="done")
        s.add(run)
        s.flush()
        common = {"run_id": run.id, "roas": 1.4, "q10": 1.3, "q90": 1.5, "shifted": False,
                  "hard_rule": "", "llm_note": ""}  # fmt: skip
        up = models.Recommendation(campaign_id="c000", action="scale_up", budget=100,
                                   new_budget=125, p_above_target=0.97, uncertain=False,
                                   reason="P(ROAS > 1.26) = 97%", **common)  # fmt: skip
        hold = models.Recommendation(campaign_id="c003", action="hold", budget=80, new_budget=80,
                                     p_above_target=0.55, uncertain=True,
                                     reason="uncertain", **common)  # fmt: skip
        s.add_all([up, hold])
        s.commit()
        return up.id, hold.id


def test_recommendations_filters(client: TestClient, sessions: sessionmaker[Session]) -> None:
    add_run(sessions)
    recs = client.get("/api/recommendations").json()
    assert [r["campaign_id"] for r in recs] == ["c000", "c003"]
    assert recs[0]["campaign_name"].endswith(" - AU") and recs[0]["decision"] == "pending"
    by_action = client.get("/api/recommendations", params={"action": "hold"}).json()
    assert [r["campaign_id"] for r in by_action] == ["c003"]
    attention = client.get("/api/recommendations", params={"attention": True}).json()
    assert [r["campaign_id"] for r in attention] == ["c003"]
    mine = client.get("/api/recommendations", params={"cm": 1}).json()
    assert {r["owner_id"] for r in mine} == {1}


def test_accepting_writes_the_budget_once(
    client: TestClient, sessions: sessionmaker[Session]
) -> None:
    up, hold = add_run(sessions)
    accepted = client.post(f"/api/recommendations/{up}/decision", json={"decision": "accepted"})
    assert accepted.json()["decision"] == "accepted"
    again = client.post(f"/api/recommendations/{up}/decision", json={"decision": "rejected"})
    assert again.status_code == 409
    client.post(f"/api/recommendations/{hold}/decision", json={"decision": "rejected"})

    with sessions() as s:
        history = s.scalars(
            select(models.BudgetHistory).where(
                models.BudgetHistory.effective_date == date(2026, 3, 2)
            )
        ).all()
    assert [(h.campaign_id, h.budget, h.source) for h in history] == [("c000", 125, "optimizer")]


def test_resume_a_paused_campaign(client: TestClient, sessions: sessionmaker[Session]) -> None:
    with sessions() as s:
        campaign = s.get(models.Campaign, "c003")
        assert campaign is not None
        campaign.status = "paused"
        s.commit()
    resumed = client.post("/api/campaigns/c003/resume", json={"budget": 60}).json()
    assert resumed["status"] == "active" and resumed["resumed_on"] == date.today().isoformat()
    assert client.post("/api/campaigns/c003/resume").status_code == 409  # already active
    with sessions() as s:
        last = s.scalars(
            select(models.BudgetHistory)
            .where(models.BudgetHistory.campaign_id == "c003")
            .order_by(models.BudgetHistory.id.desc())
        ).first()
    assert last is not None and (last.budget, last.source) == (60, "cm")
