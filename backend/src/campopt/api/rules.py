"""The current CM's hard rules."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from campopt.api.deps import CMDep, SessionDep
from campopt.api.schemas import RuleIn, RuleOut, RulePatch
from campopt.db import models

router = APIRouter(prefix="/rules")


def _own(session: SessionDep, cm: models.CMUser, rule_id: int) -> models.HardRule:
    rule = session.get(models.HardRule, rule_id)
    if rule is None or rule.cm_id != cm.id:
        raise HTTPException(404, f"no rule {rule_id}")
    return rule


@router.get("")
def list_rules(session: SessionDep, cm: CMDep) -> list[RuleOut]:
    rules = session.scalars(select(models.HardRule).where(models.HardRule.cm_id == cm.id))
    return [RuleOut.model_validate(r) for r in rules]


@router.post("", status_code=201)
def create_rule(body: RuleIn, session: SessionDep, cm: CMDep) -> RuleOut:
    rule = models.HardRule(cm_id=cm.id, **body.model_dump())
    session.add(rule)
    session.commit()
    return RuleOut.model_validate(rule)


@router.patch("/{rule_id}")
def update_rule(rule_id: int, body: RulePatch, session: SessionDep, cm: CMDep) -> RuleOut:
    rule = _own(session, cm, rule_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(rule, key, value)
    session.commit()
    return RuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=204)
def delete_rule(rule_id: int, session: SessionDep, cm: CMDep) -> None:
    session.delete(_own(session, cm, rule_id))
    session.commit()
