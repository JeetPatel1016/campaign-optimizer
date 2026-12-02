import { Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { BacktestsPage } from "./pages/Backtests";
import { CampaignPage } from "./pages/Campaign";
import { LLMLogPage } from "./pages/LLMLog";
import { OverviewPage } from "./pages/Overview";
import { RecommendationsPage } from "./pages/Recommendations";
import { RulesPage } from "./pages/Rules";
import { StrategyPage } from "./pages/Strategy";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<OverviewPage />} />
        <Route path="recommendations" element={<RecommendationsPage />} />
        <Route path="campaigns/:campaignId" element={<CampaignPage />} />
        <Route path="strategy" element={<StrategyPage />} />
        <Route path="rules" element={<RulesPage />} />
        <Route path="llm" element={<LLMLogPage />} />
        <Route path="backtests" element={<BacktestsPage />} />
      </Route>
    </Routes>
  );
}
