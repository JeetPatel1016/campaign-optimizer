import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";

import { cost, money, pct } from "../format";
import { CampaignPage } from "../pages/Campaign";
import { OverviewPage } from "../pages/Overview";
import { RecommendationsPage } from "../pages/Recommendations";
import { campaign, recommendations, run } from "./fixtures";
import { fakeApi, renderAt } from "./render";

afterEach(() => vi.unstubAllGlobals());

test("numbers show 2 decimals, LLM cost 4", () => {
  expect(money(117.5)).toBe("$117.50");
  expect(pct(0.963)).toBe("96.30%");
  expect(cost(0.000299)).toBe("$0.0003");
});

test("overview shows the latest run's numbers and what needs attention", async () => {
  fakeApi({ "/api/runs": [run], "/api/recommendations": recommendations });
  renderAt("/", "/", <OverviewPage />);
  expect(await screen.findByText("#3 · 2026-03-02")).toBeInTheDocument();
  expect(screen.getByText("+$17.50")).toBeInTheDocument(); // net budget change
  const attention = screen.getByRole("heading", { name: "Needs attention" }).closest(".MuiPaper-root") as HTMLElement;
  expect(within(attention).getByRole("link", { name: "Compare Roofing Quotes - CA" })).toHaveAttribute("href", "/campaigns/c003");
});

test("recommendations: accept a pending one; auto-applied ones have no buttons", async () => {
  const api = fakeApi({ "/api/recommendations": recommendations, "/api/recommendations/11/decision": recommendations[0] });
  renderAt("/recommendations", "/recommendations", <RecommendationsPage />);
  const row = (await screen.findByRole("link", { name: "Best Auto Insurance Deals - US" })).closest("tbody")!;
  expect(within(row).getByText("$117.50")).toBeInTheDocument();

  await userEvent.click(within(row).getByRole("button", { name: "Accept" }));
  const sent = api.mock.calls.map(([request]) => request).find((r) => r.method === "POST")!;
  expect(new URL(sent.url).pathname).toBe("/api/recommendations/11/decision");
  expect(await sent.json()).toEqual({ decision: "accepted" });

  const auto = screen.getByRole("link", { name: "Compare Roofing Quotes - CA" }).closest("tbody")!;
  expect(within(auto).queryByRole("button")).toBeNull();
  expect(within(auto).getByText("Auto-applied")).toBeInTheDocument();
});

test("campaign page renders its charts, a date range, and Resume for a paused campaign", async () => {
  const api = fakeApi({ "/api/campaigns/c003": campaign });
  renderAt("/campaigns/c003", "/campaigns/:campaignId", <CampaignPage />);
  expect(await screen.findByRole("heading", { name: "Compare Roofing Quotes - CA" })).toBeInTheDocument();
  expect(screen.getByText("Daily ROAS, revenue still arriving")).toBeInTheDocument(); // legend
  expect(screen.getByRole("button", { name: "Resume campaign" })).toBeInTheDocument();

  await userEvent.click(screen.getByRole("combobox", { name: "Date range" }));
  await userEvent.click(screen.getByRole("option", { name: "Last 30 days" }));
  const days = api.mock.calls.map(([request]) => new URL(request.url).searchParams.get("days"));
  expect(days).toEqual(expect.arrayContaining(["90", "30"]));
});
