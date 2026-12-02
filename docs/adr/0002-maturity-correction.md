# ADR 0002: Correct revenue for late reporting before judging a campaign

- Status: accepted
- Date: 2026-12-02

## Context

Partner revenue for a day keeps arriving for about ten days, and how fast depends on the traffic source (in the simulator, Google reports most of a day within a day or two, Taboola takes several). Yesterday's revenue is therefore always incomplete, and any ROAS that includes recent days reads low. A window rule sees that as a loss: on this code, raw 7-day ROAS reads about 18% below the truth (mean log bias -0.18 to -0.20 on seeds 7 and 11), which is what drives the naive rules' false kills.

## Decision

Fit a maturity curve per traffic source and divide it out:

- `M_source(age)` = revenue reported at that age / final revenue, from the revision log, using only days that have reached age 10 (treated as final).
- The curve is forced non-decreasing and capped at 1. A source with fewer than 20 such days uses the curve pooled over all sources.
- Corrected revenue = reported / `M(age)`. The day's weight in the posterior is also multiplied by `M(age)`, because the part not yet reported is uncertain.
- Hard rules use corrected revenue too, so they don't fire on yesterday's half-reported numbers.

## Consequences

- The model's estimate is unbiased (mean log bias about 0.00 against -0.19 for the raw window) and its error is less than half the raw window's (mean absolute log error 0.08 against 0.21).
- The optimizer needs a revision log before it can act, so backtests start deciding on day 21.
- Recent days still count, just for less: a campaign that collapses yesterday is visible today, with a wider interval.
- One more fitted component to test: the curves are checked against the simulator's true reporting shares (within 0.08).
