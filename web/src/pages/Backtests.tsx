// Backtests: the latest `campopt backtest` results, so a visitor sees the evidence without running it.
import { Box, Paper, Table, TableBody, TableCell, TableHead, TableRow } from "@mui/material";

import { useBacktest } from "../api/queries";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { num } from "../format";
import { va } from "../theme";

const BASELINE: Record<string, string> = { static: "Static budgets", naive: "Naive 7-day windows", oracle: "Oracle (knows the truth)" };
const ORDER = ["static", "naive"]; // baselines first, then the model, oracle last

/** "balanced-tuned+llm" -> "Model, balanced (tuned) + LLM". */
function policyName(key: string) {
  if (BASELINE[key]) return BASELINE[key];
  const [base, llm] = key.split("+");
  const [preset, tuned] = base.split("-");
  return `Model, ${preset}${tuned ? " (tuned)" : ""}${llm ? " + LLM" : ""}`;
}
const rank = (key: string) => (key === "oracle" ? 99 : ORDER.includes(key) ? ORDER.indexOf(key) : 10);
const millions = (v: number) => `$${(v / 1e6).toFixed(2)}M`;
const share = (v: number) => (Math.abs(v - 100) < 0.05 ? "100%" : `${v.toFixed(1)}%`);
const mono = { fontFamily: va.mono, fontSize: 13 };

export function BacktestsPage() {
  const backtest = useBacktest();
  const header = (
    <PageHeader
      title="Backtests"
      description="Simulated runs on seeds the tuning never saw. Each policy faces the same campaigns; profit is shown as a share of what a policy that knows the truth would earn."
    />
  );

  if (backtest.isError) {
    return (
      <>
        {header}
        <ErrorState message={backtest.error.message} onRetry={() => backtest.refetch()} />
      </>
    );
  }
  if (backtest.isLoading) return <LoadingState label="Loading backtest results…" />;
  if (!backtest.data) {
    return (
      <>
        {header}
        <EmptyState
          title="No backtest yet"
          description={<>Run one with <Box component="code" sx={{ fontFamily: va.mono, color: va.ink }}>docker compose --profile tools run --rm tools backtest</Box> and refresh.</>}
        />
      </>
    );
  }

  const { seeds, days, results } = backtest.data;
  const rows = Object.entries(results).sort(([a], [b]) => rank(a) - rank(b));
  const maxSpend = Math.max(...rows.map(([, r]) => r.spend));
  const isModel = (key: string) => !BASELINE[key];

  return (
    <>
      {header}
      <Box sx={{ fontFamily: va.mono, fontSize: 12, color: va.mute, mt: -3 }}>
        seeds {seeds.join(", ")} · {days} days each · averages per seed
      </Box>
      <Box sx={{ border: `1px solid ${va.hairline}`, borderRadius: "8px", overflowX: "auto" }}>
        <Table size="small" aria-label="Backtest results">
          <TableHead>
            <TableRow>
              <TableCell>Policy</TableCell>
              <TableCell align="right">Profit, % of oracle</TableCell>
              <TableCell align="right">Profit</TableCell>
              <TableCell align="right">False kills / run</TableCell>
              <TableCell align="right">Pauses</TableCell>
              <TableCell align="right">Spend</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map(([key, r]) => (
              <TableRow key={key}>
                <TableCell sx={{ color: isModel(key) && key !== "oracle" ? va.inkStrong : va.ink, fontWeight: isModel(key) ? 500 : 400 }}>{policyName(key)}</TableCell>
                <TableCell align="right" sx={{ ...mono, color: va.inkStrong }}>{share(r.pct_of_oracle)}</TableCell>
                <TableCell align="right" sx={mono}>{millions(r.profit)}</TableCell>
                <TableCell align="right" sx={mono}>{num(r.false_kills)}</TableCell>
                <TableCell align="right" sx={mono}>{num(r.pauses)}</TableCell>
                <TableCell align="right" sx={mono}>{millions(r.spend)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Box>

      <Panel
        title="Profit next to spend"
        actions={
          <Box sx={{ display: "flex", gap: 4, fontSize: 12, color: va.body }}>
            <Box component="span" sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}><Box component="span" sx={{ width: 10, height: 10, borderRadius: "2px", bgcolor: va.greenDeep }} />Profit, % of oracle</Box>
            <Box component="span" sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}><Box component="span" sx={{ width: 10, height: 10, borderRadius: "2px", bgcolor: "#5c5855" }} />Spend</Box>
          </Box>
        }
      >
        {rows.map(([key, r]) => (
          <Box key={key} sx={{ display: "grid", gridTemplateColumns: "minmax(140px,220px) minmax(0,1fr)", gap: 4, alignItems: "center", py: 2, borderTop: `1px solid ${va.hairline}` }}>
            <Box sx={{ color: isModel(key) && key !== "oracle" ? va.inkStrong : va.body, fontWeight: isModel(key) && key !== "oracle" ? 500 : 400 }}>{policyName(key)}</Box>
            <Box sx={{ display: "flex", flexDirection: "column", gap: 1 }}>
              <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
                <Box sx={{ height: 8, borderRadius: "2px", bgcolor: va.greenDeep, width: `calc(${Math.max(r.pct_of_oracle, 0)}% - 60px)` }} />
                <Box sx={{ fontFamily: va.mono, fontSize: 12, color: va.inkStrong }}>{share(r.pct_of_oracle)}</Box>
              </Box>
              <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
                <Box sx={{ height: 8, borderRadius: "2px", bgcolor: "#5c5855", width: `calc(${(r.spend / maxSpend) * 100}% - 60px)` }} />
                <Box sx={{ fontFamily: va.mono, fontSize: 12, color: va.body }}>{millions(r.spend)}</Box>
              </Box>
            </Box>
          </Box>
        ))}
      </Panel>

      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 4 }}>
        <Paper sx={{ px: 6, py: 5 }}>
          <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong, mb: 1 }}>False kills</Box>
          <Box sx={{ color: va.body }}>Campaigns a policy paused that were actually profitable. Lower is better.</Box>
        </Paper>
        <Paper sx={{ px: 6, py: 5 }}>
          <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong, mb: 1 }}>Oracle</Box>
          <Box sx={{ color: va.body }}>Knows each campaign's true ROAS in advance. It's the best possible result and the yardstick for the profit column.</Box>
        </Paper>
      </Box>
    </>
  );
}
