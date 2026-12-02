"""The LLM layer: gate -> cache -> flat check -> one call per topic -> nudge -> re-decide.

The statistics decide; the LLM only nudges the estimate of flagged campaigns:
mean_log += confidence * log(clip(roas_multiplier, 0.7, 1.3)). Cold starts get the note only.
Modes: off (gate runs, no calls), shadow (calls are made and logged, decisions unchanged),
on (nudged decisions replace the originals).
"""

import hashlib
import re
from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from typing import Any, Literal

import numpy as np
import pandas as pd

from campopt.llm.advisor import Advisor, CountryContext, TopicContext
from campopt.llm.gate import candidates
from campopt.llm.schema import CountryAssessment
from campopt.llm.trends import HISTORY_DAYS, TrendsProvider, features, is_flat, weekly_means
from campopt.policy.decide import decide
from campopt.policy.presets import Preset
from campopt.policy.rules import DEFAULT_RULES, HardRule

Mode = Literal["off", "shadow", "on"]
MULTIPLIER_RANGE = (0.7, 1.3)
CACHE_DAYS = 7
PROMPT_CAMPAIGN_COLS = ["traffic_source", "budget", "roas", "p_above_target", "trigger"]


def match_country(name: str, asked: set[str]) -> str | None:
    """The asked country code a reply means: exact, or the one code inside e.g. "Denmark (DK)"."""
    if name in asked:
        return name
    found = [code for code in asked if re.search(rf"\b{re.escape(code)}\b", name)]
    return found[0] if len(found) == 1 else None


class LLMLayer:
    def __init__(
        self,
        advisor: Advisor,
        mode: Mode = "shadow",
        max_calls_per_day: int = 10,
        cache_days: int = CACHE_DAYS,
    ) -> None:
        self.advisor, self.mode = advisor, mode
        self.max_calls, self.cache_days = max_calls_per_day, cache_days
        # (topic, country) -> (assessed on, assessment, confidence)
        self.cache: dict[tuple[str, str], tuple[date, CountryAssessment, float]] = {}
        self.calls: list[dict[str, Any]] = []  # one per LLM call, for llm_assessments
        self.shadow: list[dict[str, Any]] = []  # would-be decisions in shadow mode
        self.daily: list[dict[str, Any]] = []  # gate and call counts per run

    def run(
        self,
        as_of: date,
        est: pd.DataFrame,
        decisions: pd.DataFrame,
        trends: TrendsProvider,
        preset: Preset,
        target: float,
        rules: Sequence[HardRule] = DEFAULT_RULES,
    ) -> pd.DataFrame:
        """`est` needs budget and launch_budget columns; returns decisions with an llm_note."""
        cands = candidates(decisions, est, preset.min_spend)
        stats: dict[str, Any] = {"as_of": as_of, "candidates": len(cands), "cache_hits": 0}
        stats.update(flat=0, calls=0, skipped_budget=0, cost=0.0)

        notes: dict[tuple[str, str], tuple[CountryAssessment, float]] = {}
        asks: dict[str, list[CountryContext]] = defaultdict(list)
        priority: dict[str, float] = defaultdict(float)
        for (topic, country), rows in cands.groupby(["topic", "country"]):
            key = (str(topic), str(country))
            cached = self.cache.get(key)
            if cached and (as_of - cached[0]).days < self.cache_days:
                notes[key] = cached[1:]
                stats["cache_hits"] += 1
                continue
            series = trends.interest(key[0], key[1], as_of, HISTORY_DAYS)
            feats = features(series)
            if is_flat(feats) and not rows["shifted"].any():
                stats["flat"] += 1
                continue
            records = rows[PROMPT_CAMPAIGN_COLS].round(3).to_dict("records")
            campaigns = [{str(k): v for k, v in r.items()} for r in records]
            asks[key[0]].append(CountryContext(key[1], feats, weekly_means(series), campaigns))
            priority[key[0]] += float(rows["priority"].sum())

        ranked = sorted(asks, key=priority.__getitem__, reverse=True)
        made_today = sum(c["as_of"] == as_of for c in self.calls)  # earlier runs on this date
        remaining = max(self.max_calls - made_today, 0) if self.mode != "off" else 0
        allowed = ranked[:remaining]
        stats["skipped_budget"] = len(ranked) - len(allowed)
        for topic in allowed:
            ctx = TopicContext(topic, as_of, target, asks[topic])
            reply = self.advisor.assess(ctx)
            asked = {c.country for c in asks[topic]}
            for ca in reply.assessment.countries:
                country = match_country(ca.country, asked)
                if country is not None:
                    self.cache[topic, country] = (as_of, ca, reply.assessment.confidence)
                    notes[topic, country] = (ca, reply.assessment.confidence)
            stats["calls"] += 1
            stats["cost"] += reply.cost
            self.calls.append(
                {
                    "as_of": as_of,
                    "topic": topic,
                    "countries": sorted(asked),
                    "context_hash": hashlib.sha256(ctx.to_prompt().encode()).hexdigest()[:16],
                    "reply": reply.assessment.model_dump(),
                    "tokens_in": reply.tokens_in,
                    "tokens_out": reply.tokens_out,
                    "cost": reply.cost,
                    "mode": self.mode,
                }
            )
        self.daily.append(stats)
        return self._apply(cands, notes, est, decisions, preset, target, rules)

    def _apply(
        self,
        cands: pd.DataFrame,
        notes: dict[tuple[str, str], tuple[CountryAssessment, float]],
        est: pd.DataFrame,
        decisions: pd.DataFrame,
        preset: Preset,
        target: float,
        rules: Sequence[HardRule],
    ) -> pd.DataFrame:
        out = decisions.assign(llm_note="")
        assessed = {
            cid: notes[topic, country]
            for cid, topic, country in zip(
                cands["campaign_id"], cands["topic"], cands["country"], strict=True
            )
            if (topic, country) in notes
        }
        if not assessed:
            return out
        reasons = {cid: ca.reason for cid, (ca, _) in assessed.items()}
        out["llm_note"] = out["campaign_id"].map(reasons).fillna("")

        cold = set(cands.loc[cands["cold_start"], "campaign_id"])
        shift = {}
        for cid, (ca, confidence) in assessed.items():
            if cid not in cold:
                shift[cid] = confidence * np.log(np.clip(ca.roas_multiplier, *MULTIPLIER_RANGE))
        if self.mode == "off" or not shift:
            return out
        sub = est[est["campaign_id"].isin(shift)].copy()
        sub["mean_log"] += sub["campaign_id"].map(shift)
        redo = decide(sub, preset, target, rules).set_index("campaign_id")
        redo["reason"] += " (after demand check)"

        if self.mode == "shadow":
            before = out.set_index("campaign_id").loc[redo.index, "action"]
            self.shadow += [
                {"campaign_id": cid, "action": before[cid], "shadow_action": redo.at[cid, "action"]}
                for cid in redo.index
            ]
            return out
        cols = list(redo.columns)
        out = out.set_index("campaign_id")
        out.loc[redo.index, cols] = redo[cols]
        return out.reset_index()
