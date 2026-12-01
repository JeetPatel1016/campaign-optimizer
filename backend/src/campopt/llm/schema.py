"""Structured LLM output, also stored as-is in the llm_assessments table."""

from typing import Literal

from pydantic import BaseModel


class CountryAssessment(BaseModel):
    country: str
    demand_trend: Literal["rising", "stable", "declining"]
    seasonal_outlook: Literal["up", "flat", "down"]  # next 1-2 weeks vs now
    fit: Literal["good", "neutral", "poor"]
    roas_multiplier: float  # 0.7 to 1.3, 1.0 = no change; clipped in code
    reason: str  # one short sentence


class TopicAssessment(BaseModel):
    topic: str
    countries: list[CountryAssessment]
    risk_flags: list[str]  # policy, seasonality, news, data concerns
    confidence: float  # 0 to 1
    summary: str  # one line for the CM
