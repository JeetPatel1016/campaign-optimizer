import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { BacktestsPage } from "../pages/Backtests";
import { LLMLogPage } from "../pages/LLMLog";
import { RulesPage } from "../pages/Rules";
import { StrategyPage } from "../pages/Strategy";
import { assessments, backtest, llmStats, me, presets, rules } from "./fixtures";
import { fakeApi, renderAt } from "./render";

afterEach(() => vi.unstubAllGlobals());

const sent = (api: ReturnType<typeof fakeApi>, method: string) =>
  api.mock.calls.map(([request]) => request).filter((r) => r.method === method);

test("strategy: preset limits in plain words; saving sends the chosen preset and target", async () => {
  const api = fakeApi({ "/api/me": me, "/api/presets": presets, "/api/me/strategy": me });
  renderAt("/strategy", "/strategy", <StrategyPage />);
  expect(await screen.findByText("+50% / −40%")).toBeInTheDocument(); // aggressive's daily limits
  expect(screen.getByRole("button", { name: "Save strategy" })).toBeDisabled();

  await userEvent.click(screen.getByRole("button", { name: /Aggressive/ }));
  await userEvent.click(screen.getByRole("button", { name: "Save strategy" }));
  const [put] = sent(api, "PUT");
  expect(await put.json()).toEqual({ preset: "aggressive", target_roas: 1.2, auto_apply: true });
});

test("strategy: auto-apply can be switched off and saved", async () => {
  const api = fakeApi({ "/api/me": me, "/api/presets": presets, "/api/me/strategy": me });
  renderAt("/strategy", "/strategy", <StrategyPage />);
  await userEvent.click(await screen.findByRole("switch", { name: "Auto-apply recommendations" }));
  expect(screen.getByText(/Off: recommendations wait for you/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Save strategy" }));
  const [put] = sent(api, "PUT");
  expect(await put.json()).toEqual({ preset: "balanced", target_roas: 1.2, auto_apply: false });
});

test("rules: condition in words; switching off and deleting call the API", async () => {
  const api = fakeApi({ "/api/rules": rules, "/api/rules/4": rules[0] });
  renderAt("/rules", "/rules", <RulesPage />);
  expect(await screen.findByText("ROAS < 0.50 over 3 days")).toBeInTheDocument();

  await userEvent.click(screen.getByRole("switch", { name: "3-day ROAS crash: on" }));
  const [patch] = sent(api, "PATCH");
  expect(await patch.json()).toEqual({ enabled: false });

  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(sent(api, "DELETE").map((r) => new URL(r.url).pathname)).toEqual(["/api/rules/4"]);
});

test("rules: a new rule needs a name before it saves", async () => {
  const api = fakeApi({ "/api/rules": rules });
  renderAt("/rules", "/rules", <RulesPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Add rule" }));
  await userEvent.click(screen.getByRole("button", { name: "Save rule" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Give the rule a name.");
  expect(sent(api, "POST")).toHaveLength(0);
});

test("LLM log: per-run counts and each country's assessment", async () => {
  fakeApi({ "/api/llm/stats": llmStats, "/api/llm/assessments": assessments });
  renderAt("/llm", "/llm", <LLMLogPage />);
  expect(await screen.findByText("cnc machines")).toBeInTheDocument();
  expect(screen.getByText("×0.85")).toBeInTheDocument();
  expect(screen.getByText("Near-term demand is weakening in DK")).toBeInTheDocument();
  const table = screen.getByRole("table", { name: "LLM calls per run" });
  expect(within(table).getByRole("cell", { name: "$0.0030" })).toBeInTheDocument();
});

test("backtests: baselines first, oracle last, readable names", async () => {
  fakeApi({ "/api/backtests/latest": backtest });
  renderAt("/backtests", "/backtests", <BacktestsPage />);
  const table = await screen.findByRole("table", { name: "Backtest results" });
  const names = within(table).getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell")[0].textContent);
  expect(names).toEqual(["Static budgets", "Model, balanced (tuned)", "Oracle (knows the truth)"]);
  expect(within(table).getByText("87.8%")).toBeInTheDocument();
});

test("backtests: says how to run one when there is none", async () => {
  fakeApi({}); // every path answers 404
  renderAt("/backtests", "/backtests", <BacktestsPage />);
  expect(await screen.findByText("No backtest yet")).toBeInTheDocument();
});
