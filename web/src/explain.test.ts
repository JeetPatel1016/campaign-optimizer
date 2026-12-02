import { expect, test } from "vitest";

import { explain } from "./explain";
import { recommendations } from "./test/fixtures";

const [up, hold] = recommendations;

test("scale up: estimate, confidence against the margin, and the budget move", () => {
  expect(explain(up, 1.2)).toBe(
    "ROAS is most likely around 1.41, and probably between 1.26 and 1.58. It's 96% likely to beat 1.26 " +
      "(your 1.20 target plus a safety margin), so the budget goes up 17.50% to $117.50/day.",
  );
});

test("uncertain hold, with a detected shift", () => {
  expect(explain(hold, 1.2)).toBe(
    "ROAS is most likely around 1.41, and probably between 1.26 and 1.58. It's 55% likely to beat your 1.20 target: " +
      "not sure enough to move either way, so the budget stays at $80.00/day. " +
      "Recent days look different from the weeks before (a shift was detected).",
  );
});

test("hard rule names the rule", () => {
  const rec = { ...up, action: "pause", new_budget: 0, hard_rule: "Sustained loser", reason: "hard rule: Sustained loser" };
  expect(explain(rec, 1.2)).toBe("Your hard rule “Sustained loser” matched, so we pause it. Hard rules are checked before the model.");
});

test("a hold at the budget cap says so", () => {
  const rec = { ...up, action: "hold", new_budget: up.budget };
  expect(explain(rec, 1.2)).toContain("but the budget is already at its limit, so it stays at $100.00/day.");
});
