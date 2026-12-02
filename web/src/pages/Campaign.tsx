// One campaign: today's recommendation, ROAS estimate and daily evidence over time, budget
// changes, and Resume if paused.
import { Box, Button, Link, MenuItem, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";

import type { Schemas } from "../api/client";
import { useCampaign, useDecision, useMe, useRecommendations } from "../api/queries";
import { useCM } from "../cm";
import { ActionChip, Tag } from "../components/ActionChip";
import { BudgetChart } from "../components/BudgetChart";
import { dayRange } from "../components/chartTime";
import { Panel } from "../components/Panel";
import { RangeBar } from "../components/RangeBar";
import { budgetChange } from "../components/RecommendationsTable";
import { ResumeDialog } from "../components/ResumeDialog";
import { RoasChart, RoasLegend } from "../components/RoasChart";
import { perDay, StatCard, StatGrid } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { explain } from "../explain";
import { money } from "../format";
import { eyebrow, va } from "../theme";
import { useToast } from "../toast";
import type { Action } from "../viz";

type Rec = Schemas["RecommendationOut"];
const BY = { hard_rule: "a hard rule", optimizer: "the optimizer", cm: "a campaign manager" } as Record<string, string>;
const monoCell = { fontFamily: va.mono, fontSize: 13 };
const RANGES = [30, 90, 180] as const;
type Range = (typeof RANGES)[number];

function StatusPill({ paused }: { paused: boolean }) {
  const color = paused ? va.danger : va.green;
  return (
    <Box component="span" sx={{ display: "inline-flex", alignItems: "center", gap: 1.5, px: 3, py: 1, borderRadius: 999, border: `1px solid ${paused ? "rgba(250,56,62,0.45)" : "rgba(0,217,146,0.4)"}`, color, fontSize: 14, lineHeight: "20px" }}>
      <Box component="span" aria-hidden sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: color }} />
      {paused ? "Paused" : "Active"}
    </Box>
  );
}

function TodaysRecommendation({ rec, target }: { rec: Rec; target?: number }) {
  const decision = useDecision();
  const toast = useToast();
  const change = budgetChange(rec);
  const decide = (choice: "accepted" | "rejected") =>
    decision.mutate({ id: rec.id, decision: choice }, { onSuccess: () => toast(`${choice === "accepted" ? "Accepted" : "Rejected"} · ${rec.campaign_name}`) });
  return (
    <Panel>
      <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "12px 24px", mt: -1 }}>
        <Box sx={eyebrow}>Today's recommendation</Box>
        <ActionChip action={rec.action as Action} />
        <Box component="span" sx={{ ...monoCell, color: va.body }}>
          {money(rec.budget)} → <Box component="span" sx={{ color: va.inkStrong }}>{money(rec.new_budget)}</Box> <Box component="span" sx={{ color: change.color }}>{change.text}</Box>
        </Box>
        <Box sx={{ ml: "auto" }}>
          {rec.decision === "pending" ? (
            <Box sx={{ display: "flex", gap: 2 }}>
              <Button variant="contained" disabled={decision.isPending} onClick={() => decide("accepted")}>Accept</Button>
              <Button variant="outlined" disabled={decision.isPending} onClick={() => decide("rejected")}>Reject</Button>
            </Box>
          ) : (
            <Box component="span" sx={{ fontSize: 13, color: rec.decision === "accepted" ? va.greenDeep : va.mute }}>
              {{ auto: "Auto-applied", accepted: "Accepted", rejected: "Rejected" }[rec.decision] ?? rec.decision}
            </Box>
          )}
        </Box>
      </Box>
      <Box component="p" sx={{ m: 0, mt: 3, maxWidth: 760, color: va.body }}>{explain(rec, target)}</Box>
      {rec.llm_note && (
        <Box sx={{ display: "flex", alignItems: "baseline", gap: 2, mt: 2, color: va.body }}>
          <Tag color={va.info}>LLM</Tag>
          {rec.llm_note}
        </Box>
      )}
    </Panel>
  );
}

export function CampaignPage() {
  const { campaignId = "" } = useParams();
  const { cmId } = useCM();
  const [days, setDays] = useState<Range>(90);
  const detail = useCampaign(campaignId, days);
  const rec = useRecommendations().data?.find((r) => r.campaign_id === campaignId);
  const target = useMe(cmId).data?.strategy.target_roas;
  const [resuming, setResuming] = useState(false);

  const back = <Link component={RouterLink} to="/recommendations" sx={{ fontSize: 13 }}>← Recommendations</Link>;
  if (detail.isError) {
    return (
      <>
        {back}
        <ErrorState message={detail.error.message} onRetry={() => detail.refetch()} />
      </>
    );
  }
  if (detail.isLoading || !detail.data) return <LoadingState label="Loading campaign…" />;

  const { campaign, budgets, daily, estimates } = detail.data;
  const from = daily[0]?.date ?? "";
  const dates = dayRange([...daily.map((d) => d.date), ...estimates.filter((e) => e.as_of >= from).map((e) => e.as_of)]);
  const paused = campaign.status === "paused";
  const latest = estimates.at(-1);
  const current = budgets.at(-1);
  const pausedBy = rec?.hard_rule ? `hard rule “${rec.hard_rule}”` : BY[current?.source ?? ""] ?? "the optimizer";

  return (
    <>
      <Box sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
        {back}
        <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "12px 16px" }}>
          <Typography variant="h1">{campaign.name}</Typography>
          <StatusPill paused={paused} />
        </Box>
        <Box sx={{ color: va.body }}>{campaign.vertical} › {campaign.topic} · {campaign.country} · {campaign.traffic_source}</Box>
      </Box>

      {paused && (
        <Box sx={{ border: "1px solid rgba(250,56,62,0.45)", borderRadius: "8px", px: 5, py: 4, display: "flex", flexWrap: "wrap", alignItems: "center", gap: "12px 24px" }}>
          <Box sx={{ flex: 1, minWidth: 260 }}>
            <Box sx={{ color: va.inkStrong, fontWeight: 500 }}>Paused {current ? `on ${current.effective_date} ` : ""}by {pausedBy}</Box>
            <Box sx={{ color: va.body }}>The optimizer won't spend on this campaign until you resume it.</Box>
          </Box>
          <Button variant="contained" size="medium" onClick={() => setResuming(true)}>Resume campaign</Button>
        </Box>
      )}

      <StatGrid min={200}>
        <StatCard size={20} label="Launched" value={campaign.launch_date} />
        <StatCard size={20} label="Launch budget" value={<><span>{money(campaign.launch_budget)}</span>{perDay}</>} />
        <StatCard size={20} label="Current budget" value={current ? <><span>{money(current.budget)}</span>{perDay}</> : "–"} />
        <StatCard size={20} label="Latest ROAS estimate" value={latest ? <RangeBar roas={latest.roas} q10={latest.q10} q90={latest.q90} size={20} /> : "–"} />
      </StatGrid>

      {rec && !paused && <TodaysRecommendation rec={rec} target={target} />}

      <Panel
        title="ROAS over time"
        description="The estimate corrects recent days for revenue that is still arriving"
        actions={
          <TextField
            select
            value={days}
            onChange={(e) => setDays(Number(e.target.value) as Range)}
            slotProps={{ htmlInput: { "aria-label": "Date range" } }}
            sx={{ "& .MuiSelect-select": { py: 1.5, pl: 3, fontSize: 13, lineHeight: "20px" } }}
          >
            {RANGES.map((r) => (
              <MenuItem key={r} value={r} sx={{ fontSize: 13 }}>Last {r} days</MenuItem>
            ))}
          </TextField>
        }
      >
        {dates.length === 0 ? (
          <EmptyState title="No data yet" description="This campaign has no spend or estimates yet." />
        ) : (
          <>
            <RoasLegend target={target} />
            <RoasChart detail={detail.data} dates={dates} target={target} />
            <BudgetChart budgets={budgets} dates={dates} />
          </>
        )}
      </Panel>

      {paused && (
        <ResumeDialog campaignId={campaign.id} name={campaign.name} launchBudget={campaign.launch_budget} open={resuming} onClose={() => setResuming(false)} />
      )}
    </>
  );
}
