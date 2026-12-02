// Realistic API payloads for page tests (shapes match the generated schema).
import type { Schemas } from "../api/client";

export const run: Schemas["RunOut"] = {
  id: 3,
  as_of: "2026-03-02",
  status: "done",
  started_at: "2026-03-02T06:00:00",
  finished_at: "2026-03-02T06:00:04",
  campaigns: 2,
  action_counts: { scale_up: 1, hold: 1 },
  llm_calls: 1,
  llm_cost: 0.000299,
  llm_stats: { candidates: 1, cache_hits: 0, flat: 0, calls: 1, skipped_budget: 0, cost: 0.000299 },
};

const base = {
  run_id: 3,
  topic: "auto insurance",
  country: "US",
  owner_id: 1,
  roas: 1.41,
  q10: 1.26,
  q90: 1.58,
  hard_rule: "",
  llm_note: "",
  decided_at: null,
};

export const recommendations: Schemas["RecommendationOut"][] = [
  { ...base, id: 11, campaign_id: "c000", campaign_name: "Best Auto Insurance Deals - US", action: "scale_up", budget: 100, new_budget: 117.5,
    p_above_target: 0.963, shifted: false, uncertain: false, reason: "P(ROAS > 1.26) = 96%, q10 1.31", decision: "pending" },
  { ...base, id: 12, campaign_id: "c003", campaign_name: "Compare Roofing Quotes - CA", action: "hold", budget: 80, new_budget: 80,
    p_above_target: 0.55, shifted: true, uncertain: true, reason: "uncertain: P(ROAS > 1.20) = 55%", decision: "auto",
    llm_note: "Interest is easing over the last week." },
]; // prettier-ignore

export const campaign: Schemas["CampaignDetail"] = {
  campaign: { id: "c003", name: "Compare Roofing Quotes - CA", vertical: "home services", topic: "roofing", country: "CA",
    traffic_source: "google", owner_id: 1, launch_date: "2026-01-01", launch_budget: 80, status: "paused", resumed_on: null },
  budgets: [
    { effective_date: "2026-01-01", budget: 80, source: "cm" },
    { effective_date: "2026-03-01", budget: 0, source: "hard_rule" },
  ],
  daily: [
    { date: "2026-02-27", spend: 76.1, revenue: 98.2, roas: 1.29, mature: true },
    { date: "2026-02-28", spend: 78.3, revenue: 41.0, roas: 0.52, mature: false },
  ],
  estimates: [
    { as_of: "2026-02-28", roas: 1.2, q10: 1.05, q90: 1.37, action: "hold", shifted: false },
    { as_of: "2026-03-01", roas: 0.61, q10: 0.48, q90: 0.77, action: "pause", shifted: true },
  ],
}; // prettier-ignore

export const presets: Schemas["PresetOut"][] = [
  { name: "conservative", margin: 0.1, max_up: 0.15, max_down: 0.25, p_up: 0.7, p_down: 0.7, p_pause: 0.9, half_life: 14, cooldown: 1, min_spend: 50 },
  { name: "balanced", margin: 0.05, max_up: 0.25, max_down: 0.3, p_up: 0.7, p_down: 0.7, p_pause: 0.85, half_life: 14, cooldown: 1, min_spend: 50 },
  { name: "aggressive", margin: 0, max_up: 0.5, max_down: 0.4, p_up: 0.8, p_down: 0.7, p_pause: 0.85, half_life: 14, cooldown: 1, min_spend: 50 },
]; // prettier-ignore

export const me: Schemas["Me"] = { id: 1, name: "Avery", strategy: { preset: "balanced", target_roas: 1.2, auto_apply: true } };

export const rules: Schemas["RuleOut"][] = [
  { id: 4, name: "3-day ROAS crash", metric: "roas", window_days: 3, op: "<", threshold: 0.5, min_spend: 150, enabled: true },
]; // prettier-ignore

export const llmStats: Schemas["LLMRunStats"][] = [
  { run_id: 3, as_of: "2026-03-02", candidates: 24, cache_hits: 11, flat: 2, calls: 10, skipped_budget: 3, cost: 0.003 },
]; // prettier-ignore

export const assessments: Schemas["AssessmentOut"][] = [
  { id: 1, run_id: 3, as_of: "2026-03-02", topic: "cnc machines", countries: ["DK"], tokens_in: 1043, tokens_out: 666, cost: 0.0004, mode: "shadow",
    reply: { topic: "cnc machines", confidence: 0.38, summary: "Weakening in DK.", risk_flags: ["Near-term demand is weakening in DK"],
      countries: [{ country: "DK", demand_trend: "declining", seasonal_outlook: "down", fit: "neutral", roas_multiplier: 0.85, reason: "Searches fell three weeks in a row." }] } },
]; // prettier-ignore

export const backtest = {
  seeds: [7, 11],
  days: 120,
  results: {
    oracle: { pct_of_oracle: 100, profit: 1520646, spend: 3753904, pauses: 108.5, false_kills: 5, loss_dollars: 0 },
    "balanced-tuned": { pct_of_oracle: 87.75, profit: 1336128, spend: 4020295, pauses: 21.5, false_kills: 2, loss_dollars: 15331 },
    static: { pct_of_oracle: 38.7, profit: 589218, spend: 2056624, pauses: 0, false_kills: 0, loss_dollars: 112322 },
  },
}; // prettier-ignore
