# ADR 0001: Bayesian ROAS posterior instead of window thresholds

- Status: accepted
- Date: 2026-11-30

## Context

The first version of this kind of optimizer compared raw ROAS over fixed windows (for example 7 days) against thresholds: under 0.8 pause, under 1.1 cut, over 1.4 add. That approach has three problems:

1. **It ignores how much evidence there is.** A $20/day and a $2,000/day campaign showing the same 7-day ROAS are treated identically, even though the small one's number is mostly noise.
2. **It reads recent days as losses.** Partner revenue for a day keeps arriving for several days, so raw recent ROAS is biased low. In the prototype, raw 7-day ROAS read about 20% low, which caused most of the naive rules' false kills.
3. **It has nothing to fall back on.** A new or tiny campaign has no history, and a fixed window either waits too long or reacts to noise.

## Decision

Each morning, compute a posterior distribution for every campaign's log ROAS and decide on probabilities, not point estimates:

- Correct each day's revenue for reporting maturity, and down-weight immature days.
- Weight each day by its noise (`sigma^2 / spend + floor`) and by an exponential decay with a preset half-life, so the estimate tracks drift.
- Use an empirical-Bayes prior from similar campaigns (topic and country), so new campaigns start at their group's level.
- With a Normal posterior on log ROAS, `P(ROAS > x)` and percentiles are closed form.

The policy acts on statements like "P(ROAS > 1.26) = 96%, q10 1.31", and step sizes come from q10/q90, so uncertain estimates move budgets less.

## Consequences

- Decisions are comparable across campaigns of very different size.
- The model is conjugate and cheap (numpy/scipy only, no MCMC), so it runs on every campaign every day and inside fast backtests.
- More moving parts than a window rule: maturity curves, a noise model and group priors all have to be fitted and tested.
- The Normal-on-log assumption can make intervals slightly overconfident; interval coverage is checked against the simulator's truth.
