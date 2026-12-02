// LLM log: how many candidates the gate sent per run, and every assessment the LLM gave.
import { Box, Paper, Table, TableBody, TableCell, TableHead, TableRow } from "@mui/material";

import type { Schemas } from "../api/client";
import { useAssessments, useLLMStats } from "../api/queries";
import { Tag } from "../components/ActionChip";
import { PageHeader } from "../components/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { cost, num } from "../format";
import { va } from "../theme";

type Assessment = Schemas["AssessmentOut"];
type Country = { country: string; demand_trend: string; seasonal_outlook: string; roas_multiplier: number; reason: string };
type Reply = { countries?: Country[]; risk_flags?: string[]; confidence?: number; summary?: string };

const TREND: Record<string, [string, string]> = {
  rising: ["↑", va.greenSoft], stable: ["→", va.body], declining: ["↓", va.warning],
  up: ["↑", va.greenSoft], flat: ["→", va.body], down: ["↓", va.warning],
};
const mono = { fontFamily: va.mono, fontSize: 13 };
const COLS = "44px 120px 110px 70px minmax(0,1fr)";

function Direction({ value }: { value: string }) {
  const [glyph, color] = TREND[value] ?? ["", va.body];
  return (
    <Box component="span" sx={{ fontSize: 13, color }}>
      <Box component="span" aria-hidden sx={{ fontFamily: va.mono }}>{glyph}</Box> {value}
    </Box>
  );
}

function AssessmentCard({ a }: { a: Assessment }) {
  const reply = a.reply as Reply;
  const on = a.mode === "on";
  return (
    <Paper>
      <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "8px 20px", px: 5, py: 4, borderBottom: `1px solid ${va.hairline}` }}>
        <Box sx={{ ...mono, color: va.mute }}>{a.as_of}</Box>
        <Box sx={{ fontFamily: va.mono, fontSize: 15, color: va.inkStrong }}>{a.topic}</Box>
        <Box sx={{ ...mono, color: va.body }}>{a.countries.join(", ")}</Box>
        <Tag color={on ? va.green : va.mute}>{on ? "on · adjusts decisions" : `${a.mode} · logged only`}</Tag>
        <Box sx={{ ml: "auto", display: "flex", flexWrap: "wrap", gap: 4, fontFamily: va.mono, fontSize: 12, color: va.body }}>
          {reply.confidence !== undefined && <span><Box component="span" sx={{ fontFamily: va.sans, color: va.mute }}>confidence </Box>{num(reply.confidence)}</span>}
          <span><Box component="span" sx={{ fontFamily: va.sans, color: va.mute }}>tokens </Box>{a.tokens_in.toLocaleString("en-US")} in / {a.tokens_out.toLocaleString("en-US")} out</span>
          <span><Box component="span" sx={{ fontFamily: va.sans, color: va.mute }}>cost </Box>{cost(a.cost)}</span>
        </Box>
      </Box>
      <Box sx={{ px: 5, pt: 1, pb: 2, overflowX: "auto" }}>
        <Box sx={{ minWidth: 560 }}>
          {(reply.countries ?? []).map((c) => (
            <Box key={c.country} sx={{ display: "grid", gridTemplateColumns: COLS, gap: 3, alignItems: "baseline", py: 2.5, borderBottom: `1px solid ${va.hairline}` }}>
              <Box sx={{ ...mono, color: va.inkStrong }}>{c.country}</Box>
              <Direction value={c.demand_trend} />
              <Direction value={c.seasonal_outlook} />
              <Box sx={{ ...mono, color: va.inkStrong }}>×{num(c.roas_multiplier)}</Box>
              <Box sx={{ color: va.body }}>{c.reason}</Box>
            </Box>
          ))}
          <Box sx={{ display: "grid", gridTemplateColumns: COLS, gap: 3, pt: 2, fontSize: 12, color: va.mute }}>
            <span /><span>Demand trend</span><span>Next 1–2 weeks</span><span>Multiplier</span><span />
          </Box>
        </Box>
      </Box>
      {(reply.risk_flags ?? []).length > 0 && (
        <Box sx={{ display: "flex", gap: 2.5, alignItems: "baseline", px: 5, py: 3, borderTop: `1px dashed ${va.dashed}` }}>
          <Tag color={va.warning}>risk</Tag>
          <Box sx={{ color: va.ink }}>{reply.risk_flags!.join(" · ")}</Box>
        </Box>
      )}
    </Paper>
  );
}

export function LLMLogPage() {
  const stats = useLLMStats();
  const assessments = useAssessments();
  const header = (
    <PageHeader
      title="LLM log"
      description={
        <>
          Search-demand assessments per topic and country. In <Box component="span" sx={{ fontFamily: va.mono, color: va.inkStrong }}>shadow</Box> mode they're logged only;{" "}
          <Box component="span" sx={{ fontFamily: va.mono, color: va.inkStrong }}>on</Box> mode multiplies the ROAS estimate before deciding.
        </>
      }
    />
  );

  if (stats.isError || assessments.isError) {
    return (
      <>
        {header}
        <ErrorState message={(stats.error ?? assessments.error)!.message} onRetry={() => { stats.refetch(); assessments.refetch(); }} />
      </>
    );
  }
  if (!stats.data || !assessments.data) return <LoadingState label="Loading the LLM log…" />;

  return (
    <>
      {header}
      <div>
        <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong, mb: 3 }}>Per run</Box>
        {stats.data.length === 0 ? (
          <EmptyState title="No runs yet" description="Each daily run records how many campaigns the gate considered and how many calls it made." />
        ) : (
          <Box sx={{ border: `1px solid ${va.hairline}`, borderRadius: "8px", overflowX: "auto" }}>
            <Table size="small" aria-label="LLM calls per run">
              <TableHead>
                <TableRow>
                  <TableCell>Date</TableCell>
                  <TableCell align="right">Sent to gate</TableCell>
                  <TableCell align="right">Calls made</TableCell>
                  <TableCell align="right">Cache hits</TableCell>
                  <TableCell align="right">Flat, not sent</TableCell>
                  <TableCell align="right">Skipped for budget</TableCell>
                  <TableCell align="right">Cost</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {stats.data.map((s) => (
                  <TableRow key={s.run_id}>
                    <TableCell sx={{ ...mono, color: va.ink }}>{s.as_of}</TableCell>
                    <TableCell align="right" sx={mono}>{s.candidates}</TableCell>
                    <TableCell align="right" sx={mono}>{s.calls}</TableCell>
                    <TableCell align="right" sx={mono}>{s.cache_hits}</TableCell>
                    <TableCell align="right" sx={mono}>{s.flat}</TableCell>
                    <TableCell align="right" sx={mono}>{s.skipped_budget}</TableCell>
                    <TableCell align="right" sx={mono}>{cost(s.cost)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        )}
      </div>
      <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
        <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong }}>Assessments</Box>
        {assessments.data.length === 0 ? (
          <EmptyState
            title="No assessments yet"
            description="The LLM is only called when LLM_MODE is shadow or on, and only for campaigns the gate picks out: shifted, uncertain, newly launched, or about to get a big budget increase, with at least $350 a week at stake."
          />
        ) : (
          assessments.data.map((a) => <AssessmentCard key={a.id} a={a} />)
        )}
      </Box>
    </>
  );
}
