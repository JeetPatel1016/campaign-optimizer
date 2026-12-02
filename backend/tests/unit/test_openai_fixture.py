"""Replays one real OpenAI reply (recorded by `campopt llm sample`) through OpenAIAdvisor."""

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from campopt.llm.advisor import CountryContext, OpenAIAdvisor, TopicContext
from campopt.llm.layer import match_country
from campopt.llm.schema import TopicAssessment

FIXTURE = Path(__file__).parents[1] / "fixtures" / "openai_reply.json"


class Replay:
    """Stands in for the OpenAI client and returns the recorded reply."""

    def __init__(self, record: dict[str, Any]) -> None:
        self.record, self.responses = record, self

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        usage = self.record["usage"]
        return SimpleNamespace(
            output_parsed=TopicAssessment.model_validate_json(self.record["output_text"]),
            usage=SimpleNamespace(**usage) if usage else None,
        )


@pytest.mark.skipif(not FIXTURE.exists(), reason="record it with `campopt llm sample`")
def test_recorded_openai_reply_parses() -> None:
    record = json.loads(FIXTURE.read_text())
    prompt = json.loads(record["prompt"])
    ctx = TopicContext(
        topic=prompt["topic"],
        as_of=date.fromisoformat(prompt["as_of"]),
        target_roas=prompt["target_roas"],
        countries=[CountryContext(**c) for c in prompt["countries"]],
    )
    advisor = OpenAIAdvisor("recorded", price_in=0.10, price_out=0.50, client=Replay(record))
    reply = advisor.assess(ctx)

    a = reply.assessment
    assert a.topic == ctx.topic
    asked = {c.country for c in ctx.countries}
    assert all(match_country(c.country, asked) for c in a.countries)  # e.g. "Denmark (DK)"
    assert 0 <= a.confidence <= 1
    assert all(0.5 <= c.roas_multiplier <= 2.0 for c in a.countries)  # layer clips to 0.7-1.3
    usage = record["usage"] or {"input_tokens": 0, "output_tokens": 0}
    expected = (usage["input_tokens"] * 0.10 + usage["output_tokens"] * 0.50) / 1e6
    assert reply.cost == pytest.approx(expected)
