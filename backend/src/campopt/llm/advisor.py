"""Advisors give a structured second opinion on a topic's demand: simulated or OpenAI."""

import json
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Protocol

from campopt.llm.schema import CountryAssessment, TopicAssessment
from campopt.llm.trends import FLAT_THRESHOLD

SYSTEM_PROMPT = """You assess search demand for paid-traffic campaigns on one topic.
Judge only what demand and market context imply for ROAS over the next 1-2 weeks.
Use the numbers given and invent no data. Trends interest values are relative (0-100 per series).
Campaign figures are context only: the statistics already account for past ROAS, so the
multiplier must reflect demand and market conditions, not how well a campaign has done.
Per country, give roas_multiplier in [0.7, 1.3]; use 1.0 when unclear.
Use each country code exactly as given.
Set confidence below 0.4 when signals conflict.
Flag known regulatory and seasonal risks in risk_flags.
Do not recommend budget changes."""


@dataclass(frozen=True)
class CountryContext:
    country: str
    features: dict[str, float]  # see llm.trends.features
    weekly_interest: list[float]  # last 16 weeks, oldest first
    campaigns: list[dict[str, Any]]  # source, budget, roas, p_above_target, trigger


@dataclass(frozen=True)
class TopicContext:
    topic: str
    as_of: date
    target_roas: float
    countries: list[CountryContext]

    def to_prompt(self) -> str:
        return json.dumps(asdict(self), default=str)


@dataclass(frozen=True)
class Reply:
    assessment: TopicAssessment
    tokens_in: int
    tokens_out: int
    cost: float  # dollars


class Advisor(Protocol):
    def assess(self, ctx: TopicContext) -> Reply: ...


class SimulatedAdvisor:
    """Fixed rules on the trend features, for backtests: free, and knows nothing the model
    couldn't compute itself. Multiplier = 1 + 0.5 x (recent momentum + seasonal outlook) / 2."""

    def assess(self, ctx: TopicContext) -> Reply:
        countries = []
        for c in ctx.countries:
            momentum = c.features["momentum_7v28"]
            outlook = c.features["seasonal_outlook_14d"]
            t = FLAT_THRESHOLD
            countries.append(
                CountryAssessment(
                    country=c.country,
                    demand_trend="rising"
                    if momentum > t
                    else "declining"
                    if momentum < -t
                    else "stable",
                    seasonal_outlook="up" if outlook > t else "down" if outlook < -t else "flat",
                    fit="neutral",
                    roas_multiplier=1 + 0.5 * (momentum + outlook) / 2,
                    reason=f"interest {momentum:+.0%} vs the prior 4 weeks; "
                    f"last year the next 2 weeks moved {outlook:+.0%}",
                )
            )
        assessment = TopicAssessment(
            topic=ctx.topic,
            countries=countries,
            risk_flags=[],
            confidence=0.6,
            summary=f"Demand check on {ctx.topic} from Trends features only.",
        )
        tokens_in = (len(SYSTEM_PROMPT) + len(ctx.to_prompt())) // 4
        return Reply(assessment, tokens_in, len(assessment.model_dump_json()) // 4, 0.0)


class OpenAIAdvisor:
    """OpenAI Responses API with structured output. Prices are dollars per 1M tokens."""

    def __init__(
        self,
        model: str,
        price_in: float,
        price_out: float,
        web_search: bool = False,
        client: Any = None,
    ) -> None:
        if client is None:
            from openai import OpenAI  # optional dependency: the `llm` extra

            client = OpenAI()
        self.client, self.model = client, model
        self.price_in, self.price_out, self.web_search = price_in, price_out, web_search

    def assess(self, ctx: TopicContext) -> Reply:
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": ctx.to_prompt()},
            ],
            text_format=TopicAssessment,
            tools=[{"type": "web_search"}] if self.web_search else [],
        )
        if response.output_parsed is None:
            raise RuntimeError(f"no structured reply for {ctx.topic}")
        usage = response.usage
        tokens_in, tokens_out = (usage.input_tokens, usage.output_tokens) if usage else (0, 0)
        cost = (tokens_in * self.price_in + tokens_out * self.price_out) / 1e6
        return Reply(response.output_parsed, tokens_in, tokens_out, cost)
