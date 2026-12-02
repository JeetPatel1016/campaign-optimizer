// Landing page: the latest run in four numbers, how it split by action, recent runs, and
// the campaigns that need a look.
import { Box, Link, useMediaQuery } from "@mui/material";
import { Link as RouterLink } from "react-router-dom";

import type { Schemas } from "../api/client";
import { useRecommendations, useRuns } from "../api/queries";
import { ActionChip, Flags } from "../components/ActionChip";
import { ActionsChart } from "../components/ActionsChart";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { RunBanner } from "../components/RunStatus";
import { perDay, StatCard, StatGrid } from "../components/StatCard";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { cost, money, pct, signedMoney } from "../format";
import { va } from "../theme";
import { ACTIONS, viz, type Action } from "../viz";

type Rec = Schemas["RecommendationOut"];

function ActionsBreakdown({ counts, total, runId }: { counts: Record<Action, number>; total: number; runId: number }) {
  return (
    <Panel title="Latest run by action" description={`${total} campaigns · run #${runId}`} sx={{ flex: "1 1 300px" }}>
      <Box aria-hidden sx={{ display: "flex", gap: "2px", height: 10, borderRadius: "2px", overflow: "hidden", mb: 4 }}>
        {ACTIONS.filter((a) => counts[a] > 0).map((a) => (
          <Box key={a} sx={{ flexGrow: counts[a], bgcolor: viz.action[a] }} />
        ))}
      </Box>
      {ACTIONS.map((a) => (
        <Box key={a} sx={{ display: "grid", gridTemplateColumns: "1fr 48px 72px", alignItems: "center", py: 2, borderTop: `1px solid ${va.hairline}` }}>
          <span><ActionChip action={a} /></span>
          <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.inkStrong, textAlign: "right" }}>{counts[a]}</Box>
          <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.mute, textAlign: "right" }}>{total ? pct(counts[a] / total) : "–"}</Box>
        </Box>
      ))}
    </Panel>
  );
}

function AttentionList({ recs }: { recs: Rec[] }) {
  const wide = useMediaQuery("(min-width:900px)");
  return (
    <Panel
      title="Needs attention"
      description={`${recs.length} shifted or uncertain campaigns · biggest budgets first`}
      actions={<Link component={RouterLink} to="/recommendations?attention=1" sx={{ fontSize: 14 }}>Open all in Recommendations →</Link>}
      flush
    >
      {recs.length === 0 ? (
        <Box role="status" sx={{ px: 6, pb: 5, color: va.body }}>Nothing flagged in the latest run.</Box>
      ) : (
        recs.slice(0, 8).map((r) => (
          <Box
            key={r.id}
            sx={{ display: "grid", gridTemplateColumns: wide ? "minmax(0,1.3fr) 120px minmax(0,1.6fr) 120px" : "minmax(0,1fr) auto", gap: "8px 16px", alignItems: "center", px: 6, py: 3, borderTop: `1px solid ${va.hairline}` }}
          >
            <Box sx={{ minWidth: 0 }}>
              <Link component={RouterLink} to={`/campaigns/${r.campaign_id}`} sx={{ color: va.ink, fontWeight: 500 }}>{r.campaign_name}</Link>
              <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.mute }}>{r.topic} · {r.country}</Box>
            </Box>
            {wide && <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.inkStrong }}>{money(r.budget)}/day</Box>}
            {wide && (
              <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "6px 10px", minWidth: 0, fontSize: 12, lineHeight: "18px", color: va.body }}>
                <Flags shifted={r.shifted} uncertain={r.uncertain} />
                <span>{Math.round(r.p_above_target * 100)}% likely to beat target</span>
              </Box>
            )}
            <div><ActionChip action={r.action as Action} /></div>
          </Box>
        ))
      )}
    </Panel>
  );
}

export function OverviewPage() {
  const runs = useRuns(30);
  const recs = useRecommendations();
  const latest = runs.data?.find((r) => r.status === "done");

  if (runs.isError || recs.isError) {
    return (
      <>
        <PageHeader title="Overview" />
        <ErrorState message={(runs.error ?? recs.error)!.message} onRetry={() => { runs.refetch(); recs.refetch(); }} />
      </>
    );
  }
  if (runs.isLoading || recs.isLoading) return <LoadingState label="Loading the latest run…" />;
  if (!latest) {
    return (
      <>
        <PageHeader title="Overview" />
        <RunBanner />
        <EmptyState title="No finished runs yet" description="The scheduler queues a run every tick. Recommendations appear here once the first run finishes." />
      </>
    );
  }

  const rows = recs.data ?? [];
  const attention = rows.filter((r) => r.shifted || r.uncertain).sort((a, b) => b.budget - a.budget);
  const counts = Object.fromEntries(ACTIONS.map((a) => [a, Number(latest.action_counts[a] ?? 0)])) as Record<Action, number>;
  const net = rows.reduce((s, r) => s + r.new_budget - r.budget, 0);

  return (
    <>
      <PageHeader
        title="Overview"
        description={<Box component="span" sx={{ color: va.mute }}>Latest finished run · <Box component="span" sx={{ fontFamily: va.mono }}>#{latest.id} · {latest.as_of}</Box></Box>}
      />
      <RunBanner />
      <StatGrid>
        <StatCard label="Campaigns decided" value={latest.campaigns} note={`One action each in run #${latest.id}`} />
        <StatCard label="Net budget change" value={<><span>{signedMoney(net)}</span>{perDay}</>} note="If every recommendation is applied" />
        <StatCard
          label="Needs attention"
          value={attention.length}
          color={attention.length ? va.warning : va.inkStrong}
          note={<>Shifted or uncertain · <Link component={RouterLink} to="/recommendations?attention=1">Review →</Link></>}
        />
        <StatCard
          label="LLM calls"
          value={latest.llm_calls}
          note={<><Box component="span" sx={{ fontFamily: va.mono }}>{cost(latest.llm_cost)}</Box> total · <Link component={RouterLink} to="/llm">Log →</Link></>}
        />
      </StatGrid>
      <Box sx={{ display: "flex", flexWrap: "wrap", gap: 4, alignItems: "stretch" }}>
        <ActionsBreakdown counts={counts} total={latest.campaigns} runId={latest.id} />
        <ActionsChart runs={runs.data ?? []} />
      </Box>
      <AttentionList recs={attention} />
    </>
  );
}
