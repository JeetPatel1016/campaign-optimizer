# ADR 0003: Empirical-Bayes priors from similar campaigns

- Status: accepted
- Date: 2026-12-02

## Context

A new or small campaign has little data, so its own ROAS estimate is mostly noise. Without a prior, the model would either wait a long time before acting or react to a few lucky or unlucky days. Campaigns on the same topic, or in the same country, tend to perform alike, which is information the model can borrow.

The first plan was a prior per topic + country group. With 36 topics and 35 countries, most of those groups hold one or two campaigns, so the group means would be no better than the campaigns themselves.

## Decision

Build the prior from the portfolio each morning, as additive effects:

- Estimate every campaign with no prior (14-day half-life).
- Shrink a vertical effect, a topic effect within it, and a country effect toward zero, each weighted by how precise its campaigns' estimates are. A campaign's prior mean is the sum of its effects; the prior variance is the spread left over after the effects.
- Only campaigns with a reasonably precise flat estimate (variance under 0.02) shape the priors.
- A campaign that helped shape the priors gets a leave-one-out prior, so its own data isn't counted twice.

## Consequences

- A new or tiny campaign starts at the level of similar campaigns and moves to its own as spend accumulates; tested by checking that a tiny campaign sits near its group prior.
- Fewer early mistakes on new launches, at the cost of a slower reaction when a campaign really is unlike its peers.
- The prior is refitted every run from the current portfolio, so it follows the market without a separate training job.
- More logic than a fixed prior: the shrinkage and leave-one-out steps need their own tests.
