"""Campaign managers, their strategy, and the presets they choose from."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from campopt.api.deps import CMDep, SessionDep
from campopt.api.schemas import CM, Me, PresetOut, Strategy, StrategyIn
from campopt.db import models

router = APIRouter()


def _me(session: SessionDep, cm: models.CMUser) -> Me:
    s = session.get(models.StrategySetting, cm.id)
    if s is None:
        raise HTTPException(404, f"no strategy for campaign manager {cm.id}")
    return Me(
        id=cm.id,
        name=cm.name,
        strategy=Strategy(preset=s.preset_name, target_roas=s.target_roas, auto_apply=s.auto_apply),
    )


@router.get("/cms")
def list_cms(session: SessionDep) -> list[CM]:
    return [CM.model_validate(c) for c in session.scalars(select(models.CMUser))]


@router.get("/me")
def get_me(session: SessionDep, cm: CMDep) -> Me:
    return _me(session, cm)


@router.put("/me/strategy")
def set_strategy(body: StrategyIn, session: SessionDep, cm: CMDep) -> Me:
    if session.get(models.Preset, body.preset) is None:
        raise HTTPException(422, f"no preset {body.preset!r}")
    s = session.get(models.StrategySetting, cm.id)
    if s is None:
        raise HTTPException(404, f"no strategy for campaign manager {cm.id}")
    s.preset_name, s.target_roas = body.preset, body.target_roas
    if body.auto_apply is not None:
        s.auto_apply = body.auto_apply
    session.commit()
    return _me(session, cm)


@router.get("/presets")
def list_presets(session: SessionDep) -> list[PresetOut]:
    return [PresetOut.model_validate(p) for p in session.scalars(select(models.Preset))]
