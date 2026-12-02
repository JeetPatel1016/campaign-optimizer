// A recommendation's evidence in plain words. The policy's `reason` (policy/decide.py) says which
// rule decided; the numbers come from the recommendation's own fields.
import type { Schemas } from "./api/client";
import { money, num, pct } from "./format";

type Rec = Schemas["RecommendationOut"];

const chance = (p: number) => (p >= 0.995 ? "almost certain" : p <= 0.005 ? "almost no chance" : `${Math.round(p * 100)}% likely`);
/** The "= 90%" in a reason like "P(ROAS > 1.26) = 90%, q10 1.31". */
const reasonShare = (reason: string) => Number(/=\s*(\d+)%/.exec(reason)?.[1] ?? NaN) / 100;
const reasonBar = (reason: string) => /P\(ROAS [<>] ([\d.]+)\)/.exec(reason)?.[1];

function budgetMove(rec: Rec) {
  if (rec.new_budget === 0) return rec.budget === 0 ? "it stays paused" : "we pause it";
  if (rec.new_budget === rec.budget) return `the budget stays at ${money(rec.budget)}/day`;
  const change = rec.new_budget / rec.budget - 1;
  return `the budget goes ${change > 0 ? "up" : "down"} ${pct(Math.abs(change))} to ${money(rec.new_budget)}/day`;
}

export function explain(rec: Rec, target: number | undefined): string {
  const goal = target === undefined ? "your target" : `your ${num(target)} target`;
  const estimate = `ROAS is most likely around ${num(rec.roas)}, and probably between ${num(rec.q10)} and ${num(rec.q90)}.`;
  const r = rec.reason;
  let text: string;

  if (r.startsWith("hard rule")) {
    text = `Your hard rule “${rec.hard_rule || r.slice("hard rule: ".length)}” matched, so we pause it. Hard rules are checked before the model.`;
  } else if (r.startsWith("not enough data")) {
    text = `It hasn't spent enough yet for a reliable estimate, so ${budgetMove(rec)}.`;
  } else if (r.startsWith("waiting for new data")) {
    text = `The budget changed recently, so we wait for data at the new budget before moving again. Until then ${budgetMove(rec)}.`;
  } else if (r.startsWith("uncertain")) {
    text = `${estimate} It's ${Math.round(rec.p_above_target * 100)}% likely to beat ${goal}: not sure enough to move either way, so ${budgetMove(rec)}.`;
  } else if (r.includes("ROAS >")) {
    const bar = reasonBar(r);
    text = `${estimate} It's ${chance(reasonShare(r))} to beat ${bar ?? goal}${bar ? ` (${goal} plus a safety margin)` : ""}, so ${budgetMove(rec)}.`;
  } else if (rec.action === "pause" || rec.new_budget === 0) {
    text = `${estimate} It's ${chance(reasonShare(r))} to be below ${reasonBar(r) ?? "break-even"}, losing money, so ${budgetMove(rec)}.`;
  } else {
    text = `${estimate} It's ${chance(1 - rec.p_above_target)} to fall short of ${goal}, so ${budgetMove(rec)}.`;
  }
  if (rec.action === "hold" && (r.includes("q10") || r.includes("q90"))) {
    text = text.replace(/, so the budget stays at/, ", but the budget is already at its limit, so it stays at");
  }
  if (rec.shifted) text += " Recent days look different from the weeks before (a shift was detected).";
  return text;
}
