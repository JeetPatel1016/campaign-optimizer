# ADR 0005: The LLM gives a gated second opinion and never decides

- Status: accepted
- Date: 2026-12-02

## Context

Search demand (seasons, news, a competitor's promotion) moves ROAS in ways the cost and revenue history can't see yet. An LLM reading Google Trends data can comment on that. But calling it for every campaign every day would cost money, add latency, and let a guess override a confident statistical decision.

## Decision

Call the LLM only when the statistics can't decide and enough money depends on the answer:

- **Never sent:** paused campaigns, confident decisions, and campaigns with under $350 a week of budget.
- **Triggers:** a detected shift, a big scale-up (25% or more on $150+/day), the policy's "uncertain" hold, or a cold start with a large budget. Each has a weight; priority = weekly budget x uncertainty x weight.
- **Before any call:** skip (topic, country) pairs assessed in the last 7 days, and skip pairs whose Trends features are all flat. What's left is grouped by topic (one call covers all its countries), ranked, and capped at `LLM_MAX_CALLS_PER_DAY`.
- **The call:** OpenAI `responses.parse` with a Pydantic schema, so the answer is structured (trend, outlook, a ROAS multiplier per country, risk flags, confidence).
- **Applying it:** the multiplier is clipped to [0.7, 1.3] in code and weighted by the model's confidence (`mean_log += confidence x log(multiplier)`), then the policy is re-run on those campaigns. Cold starts get the note only.
- **Modes:** `off` logs candidates without calling, `shadow` calls and logs without changing decisions, `on` changes estimates.

## Consequences

- A handful of calls a day at a fraction of a cent each; the gate matters more for protecting confident decisions than for the bill.
- Every assessment is logged with its cost and mode, and shown in the UI's LLM log.
- The backtest's simulated advisor only knows the same Trends numbers the model could use, so it proves the gate and plumbing, not GPT's value. Shadow mode with real calls is how that value gets measured.
- The cache is rebuilt from the `llm_assessments` table rather than kept in Redis, so a restart doesn't lose it.
