// Actions per run, stacked, with a legend, a hover tooltip, and a table view.
import { Box, Table, TableBody, TableCell, TableHead, TableRow } from "@mui/material";
import { BarChart } from "@mui/x-charts/BarChart";
import { useState } from "react";

import type { Schemas } from "../api/client";
import { va } from "../theme";
import { ACTION_LABEL, ACTIONS, chartSx, viz } from "../viz";
import { Panel } from "./Panel";
import { Segmented, VIEW_OPTIONS, type View } from "./Segmented";

type Run = Schemas["RunOut"];

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <Box sx={{ display: "flex", flexWrap: "wrap", gap: "8px 16px", mb: 3, fontSize: 12, lineHeight: "16px", color: va.body }}>
      {items.map((i) => (
        <Box component="span" key={i.label} sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}>
          <Box component="span" aria-hidden sx={{ width: 8, height: 8, borderRadius: "2px", bgcolor: i.color }} />
          {i.label}
        </Box>
      ))}
    </Box>
  );
}

export function ActionsChart({ runs }: { runs: Run[] }) {
  const [view, setView] = useState<View>("chart");
  const rows = runs
    .filter((r) => r.status === "done")
    .reverse() // oldest first, left to right
    .map((r) => ({ run: `#${r.id}`, date: r.as_of, ...Object.fromEntries(ACTIONS.map((a) => [a, Number(r.action_counts[a] ?? 0)])) }));

  return (
    <Panel
      title="Actions per run"
      description={`Last ${rows.length} runs · counts per action`}
      actions={<Segmented label="View" options={VIEW_OPTIONS} value={view} onChange={setView} />}
      sx={{ flex: "2 1 480px" }}
    >
      {view === "chart" ? (
        <>
          <Legend items={ACTIONS.map((a) => ({ label: ACTION_LABEL[a], color: viz.action[a] }))} />
          <Box sx={{ height: 220 }}>
            <BarChart
              dataset={rows}
              xAxis={[{ scaleType: "band", dataKey: "run", categoryGapRatio: 0.25, valueFormatter: (v: string, ctx) => (ctx.location === "tooltip" ? `Run ${v} · ${rows.find((r) => r.run === v)?.date}` : v) }]}
              yAxis={[{ width: 40 }]}
              series={ACTIONS.map((a) => ({ dataKey: a, label: ACTION_LABEL[a], stack: "actions", color: viz.action[a] }))}
              grid={{ horizontal: true }}
              hideLegend
              margin={{ left: 0, right: 0, top: 8, bottom: 0 }}
              sx={{ ...chartSx, "& .MuiBarChart-element": { stroke: viz.surface, strokeWidth: 1 } }}
            />
          </Box>
        </>
      ) : (
        <Box sx={{ maxHeight: 260, overflow: "auto", border: `1px solid ${va.hairline}`, borderRadius: "8px" }}>
          <Table size="small" stickyHeader aria-label="Actions per run">
            <TableHead>
              <TableRow>
                <TableCell>Run</TableCell>
                <TableCell>Date</TableCell>
                {ACTIONS.map((a) => (
                  <TableCell key={a} align="right">{ACTION_LABEL[a]}</TableCell>
                ))}
              </TableRow>
            </TableHead>
            <TableBody>
              {[...rows].reverse().map((row) => (
                <TableRow key={row.run}>
                  <TableCell sx={{ fontFamily: va.mono, fontSize: 13, color: va.ink }}>{row.run}</TableCell>
                  <TableCell sx={{ fontFamily: va.mono, fontSize: 13 }}>{row.date}</TableCell>
                  {ACTIONS.map((a) => (
                    <TableCell key={a} align="right" sx={{ fontFamily: va.mono, fontSize: 13 }}>{row[a as keyof typeof row]}</TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      )}
    </Panel>
  );
}
