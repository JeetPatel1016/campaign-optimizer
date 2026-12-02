// Today's recommendations: filter, read the evidence, accept or reject. The current CM's pending
// ones come first, then the biggest budgets.
import { Alert, Box, Button, ButtonBase, InputAdornment, Link, TextField, useMediaQuery } from "@mui/material";
import { useState } from "react";
import { Link as RouterLink, useSearchParams } from "react-router-dom";

import { useDecision, useMe, useRecommendations, type RecommendationFilters } from "../api/queries";
import { useCM } from "../cm";
import { FLAG_HINT } from "../components/ActionChip";
import { PageHeader } from "../components/PageHeader";
import { RecommendationCards, RecommendationsTable, type Decide } from "../components/RecommendationsTable";
import { RunBanner } from "../components/RunStatus";
import { Segmented } from "../components/Segmented";
import { ErrorState, LoadingState } from "../components/States";
import { num } from "../format";
import { va } from "../theme";
import { useToast } from "../toast";
import { ACTION_LABEL, ACTIONS } from "../viz";

type ActionFilter = NonNullable<RecommendationFilters["action"]> | "all";
const ACTION_OPTIONS = [{ value: "all" as const, label: "All" }, ...ACTIONS.map((a) => ({ value: a, label: ACTION_LABEL[a] }))];

function Toggle({ label, on, onClick }: { label: string; on: boolean; onClick: () => void }) {
  return (
    <ButtonBase
      aria-pressed={on}
      onClick={onClick}
      sx={{ px: 3, py: "7px", borderRadius: "6px", border: `1px solid ${on ? va.mute : va.hairline}`, bgcolor: on ? va.canvasSoft : "transparent", color: on ? va.inkStrong : va.body, fontSize: 13, lineHeight: "20px", fontWeight: 500, "&.Mui-focusVisible": { outline: `1px solid ${va.greenSoft}` } }}
    >
      {on ? "✓ " : ""}{label}
    </ButtonBase>
  );
}

export function RecommendationsPage() {
  const { cmId } = useCM();
  const [params] = useSearchParams();
  const [action, setAction] = useState<ActionFilter>("all");
  const [attention, setAttention] = useState(params.get("attention") === "1");
  const [mine, setMine] = useState(false);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const wide = useMediaQuery("(min-width:900px)");
  const perPage = wide ? 25 : 10;

  const recs = useRecommendations({
    ...(action !== "all" && { action }),
    ...(attention && { attention }),
    ...(mine && cmId !== null && { cm: cmId }),
  });
  const strategy = useMe(cmId).data?.strategy;
  const target = strategy?.target_roas;
  const decision = useDecision();
  const toast = useToast();

  const mineFirst = (r: { owner_id: number; decision: string }) => (r.decision === "pending" && r.owner_id === cmId ? 1 : 0);
  const needle = search.trim().toLowerCase();
  const rows = (recs.data ?? [])
    .filter((r) => !needle || r.campaign_name.toLowerCase().includes(needle))
    .sort((a, b) => mineFirst(b) - mineFirst(a) || b.budget - a.budget);
  const pages = Math.max(1, Math.ceil(rows.length / perPage));
  const current = Math.min(page, pages - 1);
  const shown = rows.slice(current * perPage, (current + 1) * perPage);
  const waiting = rows.filter((r) => r.decision === "pending" && r.owner_id === cmId).length;
  const pLabel = target === undefined ? "P(> target)" : `P(>${num(target)})`;
  const reset = () => setPage(0);

  const onDecide: Decide = (rec, choice) =>
    decision.mutate({ id: rec.id, decision: choice }, { onSuccess: () => toast(`${choice === "accepted" ? "Accepted" : "Rejected"} · ${rec.campaign_name}`) });

  if (recs.isError) {
    return (
      <>
        <PageHeader title="Recommendations" />
        <ErrorState message={recs.error.message} onRetry={() => recs.refetch()} />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Recommendations"
        description={
          recs.data && (
            <>
              <Box component="span" sx={{ fontFamily: va.mono, color: va.inkStrong }}>{rows.length}</Box> campaigns ·{" "}
              <Box component="span" sx={{ fontFamily: va.mono, color: va.inkStrong }}>{waiting}</Box> waiting for your decision
            </>
          )
        }
      />
      <RunBanner />
      {strategy?.auto_apply && (
        <Box role="note" sx={{ fontSize: 13, color: va.body }}>
          Auto-apply is on: each new run's recommendations for your campaigns take effect as soon as it finishes.{" "}
          <Link component={RouterLink} to="/strategy">Turn it off in Strategy</Link> to accept or reject them yourself.
        </Box>
      )}
      {decision.isError && <Alert severity="error" variant="outlined" onClose={() => decision.reset()}>{decision.error.message}</Alert>}
      <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 3 }}>
        <TextField
          placeholder="Search campaigns"
          value={search}
          onChange={(e) => { setSearch(e.target.value); reset(); }}
          slotProps={{ htmlInput: { "aria-label": "Search campaigns" }, input: { startAdornment: <InputAdornment position="start" sx={{ color: va.mute }}>⌕</InputAdornment> } }}
          sx={{ flex: "0 1 280px", minWidth: 200 }}
        />
        <Segmented label="Action" options={ACTION_OPTIONS} value={action} onChange={(a) => { setAction(a); reset(); }} />
        <Toggle label="Needs attention" on={attention} onClick={() => { setAttention(!attention); reset(); }} />
        <Toggle label="Only my campaigns" on={mine} onClick={() => { setMine(!mine); reset(); }} />
      </Box>

      {recs.isLoading ? (
        <LoadingState label="Loading recommendations…" />
      ) : (
        <Box sx={{ border: `1px solid ${va.hairline}`, borderRadius: "8px", overflow: "hidden" }}>
          {rows.length === 0 ? (
            <Box role="status" sx={{ py: 10, px: 4, textAlign: "center", color: va.body }}>No campaigns match these filters.</Box>
          ) : wide ? (
            <RecommendationsTable rows={shown} onDecide={onDecide} busy={decision.isPending} pLabel={pLabel} />
          ) : (
            <RecommendationCards rows={shown} onDecide={onDecide} busy={decision.isPending} pLabel={pLabel} />
          )}
          <Box sx={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 3, px: 4, py: 3, borderTop: `1px solid ${va.hairline}`, bgcolor: va.canvasSoft }}>
            <Box sx={{ fontFamily: va.mono, fontSize: 12, color: va.body }}>
              {rows.length ? `${current * perPage + 1}–${Math.min(rows.length, (current + 1) * perPage)} of ${rows.length}` : "0 of 0"}
            </Box>
            <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
              <Box sx={{ fontSize: 12, color: va.mute }}>Page {current + 1} of {pages}</Box>
              <Button variant="outlined" disabled={current === 0} onClick={() => setPage(current - 1)}>Prev</Button>
              <Button variant="outlined" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>Next</Button>
            </Box>
          </Box>
        </Box>
      )}
      <Box sx={{ display: "flex", flexDirection: "column", gap: 1, fontSize: 12, color: va.mute }}>
        <div>Sorted by: waiting for your decision first, then budget. Bar = 80% range, dot = estimate, tick = break-even 1.0.</div>
        <div>
          <Box component="span" sx={{ color: va.warning }}>shifted</Box>: {FLAG_HINT.shifted}{" "}
          <Box component="span" sx={{ color: va.body }}>uncertain</Box>: {FLAG_HINT.uncertain} Open a campaign for the full reasoning.
        </div>
      </Box>
    </>
  );
}
