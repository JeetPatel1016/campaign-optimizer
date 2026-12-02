# ADR 0004: Tune the policy on a simulator that knows the truth

- Status: accepted
- Date: 2026-12-02

## Context

The policy has knobs: how sure to be before scaling up or down, how fast to forget old days, how long to wait after a budget change, how much spend to require before acting. On real data there is no ground truth, so these get set by trial and error and judged by feel. A simulator that knows each campaign's true ROAS can score any setting exactly, including against an oracle that knows the truth.

## Decision

- Run closed-loop backtests: each simulated day the policy sees only what a real optimizer would (partly reported revenue, the revision log, Trends), sets budgets, and the simulator plays the day out with them.
- Score a setting as mean profit over tuning seeds 1-3, minus $5,000 per false kill (pausing a campaign that was actually profitable), since false kills are what cost a campaign manager's trust.
- Search with one pass of coordinate descent over `p_up`, `p_down`, `half_life`, `cooldown` and `min_spend`; keep each preset's risk limits (`margin`, `max_up`, `max_down`, `p_pause`) fixed so the presets stay distinct.
- Report only on holdout seeds 7, 11, 13 and 17, which the tuner never sees.

## Consequences

- Tuning beat hand-set values on the holdout seeds for every preset, as profit % of oracle: conservative 81.5 -> 86.8, balanced 84.2 -> 87.8, aggressive 85.4 -> 87.8.
- All three presets converged on the same pattern: a 7-day half-life, a 1-day cooldown, a $50 spend minimum, and cutting at 65% confidence that ROAS is under target.
- The results are only as good as the simulator's assumptions (its knobs are stated guesses, not fitted to real data). On real traffic the same method would need logged decisions and outcomes, or a careful A/B test.
- Tuning takes minutes, so it runs in the `tools` container, not CI. CI runs a one-seed smoke backtest with a floor instead.
