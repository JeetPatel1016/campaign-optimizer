// A campaign's ROAS over time: daily ROAS as a line with a faint area under it (dashed while
// revenue is still arriving), the estimate with its 80% band on top, break-even and target lines,
// and a marker where a shift was detected.
import { Box } from "@mui/material";
import { ChartsAxisHighlight } from "@mui/x-charts/ChartsAxisHighlight";
import { ChartsContainer } from "@mui/x-charts/ChartsContainer";
import { ChartsGrid } from "@mui/x-charts/ChartsGrid";
import { ChartsReferenceLine } from "@mui/x-charts/ChartsReferenceLine";
import { ChartsTooltip } from "@mui/x-charts/ChartsTooltip";
import { ChartsXAxis } from "@mui/x-charts/ChartsXAxis";
import { ChartsYAxis } from "@mui/x-charts/ChartsYAxis";
import { AreaPlot, LinePlot } from "@mui/x-charts/LineChart";

import type { Schemas } from "../api/client";
import { num } from "../format";
import { va } from "../theme";
import { chartSx, viz } from "../viz";
import { day, isoDay, shortDate } from "./chartTime";

type Detail = Schemas["CampaignDetail"];

/** Tooltip ROAS values keep 3 decimals. */
const roas3 = (v: number) => v.toFixed(3);
const longDate = (d: Date) => d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });

/** The legend under the chart title: every mark the chart draws, by name. */
export function RoasLegend({ target }: { target?: number }) {
  const items: [React.ReactNode, string][] = [
    [<Box sx={{ width: 16, height: 2, bgcolor: viz.estimate }} />, "Estimate"],
    [<Box sx={{ width: 16, height: 10, bgcolor: viz.band }} />, "80% range"],
    [<Box sx={{ width: 16, height: 10, borderTop: `2px solid ${viz.dot}`, bgcolor: viz.dailyArea, boxSizing: "border-box" }} />, "Daily ROAS, final"],
    [<Box sx={{ width: 16, borderTop: `2px dashed ${viz.arriving}` }} />, "Daily ROAS, revenue still arriving"],
    [<Box sx={{ width: 16, borderTop: `1px dashed ${viz.breakEven}` }} />, "Break-even 1.00"],
    ...(target === undefined ? [] : ([[<Box sx={{ width: 16, borderTop: `1px dashed ${viz.target}` }} />, `Target ${num(target)}`]] as [React.ReactNode, string][])),
    [<Box sx={{ width: 2, height: 12, bgcolor: viz.shift }} />, "Shift detected"],
  ];
  return (
    <Box sx={{ display: "flex", flexWrap: "wrap", gap: "8px 18px", mb: 3.5, fontSize: 12, lineHeight: "16px", color: va.body }}>
      {items.map(([mark, label]) => (
        <Box component="span" key={label} sx={{ display: "inline-flex", alignItems: "center", gap: 1.5 }}>
          <Box component="span" aria-hidden sx={{ display: "inline-flex" }}>{mark}</Box>
          {label}
        </Box>
      ))}
    </Box>
  );
}

export function RoasChart({ detail, dates, target }: { detail: Detail; dates: Date[]; target?: number }) {
  const byDay = new Map(detail.estimates.map((e) => [e.as_of, e]));
  const at = (d: Date) => byDay.get(isoDay(d));
  const q10 = dates.map((d) => at(d)?.q10 ?? null);
  const q90 = dates.map((d) => at(d)?.q90 ?? null);

  // Daily ROAS on the shared date axis, split in two so the immature tail can be dashed.
  // The arriving series starts at the last final day so the two lines join up.
  const daily = dates.map((d) => detail.daily.find((p) => p.date === isoDay(d)));
  const roas = daily.map((p) => p?.roas ?? null);
  const firstArriving = daily.findIndex((p) => p !== undefined && !p.mature);
  const isFinal = (i: number) => daily[i]?.mature === true;
  const final = roas.map((v, i) => (isFinal(i) ? v : null));
  const arriving = roas.map((v, i) => (firstArriving >= 0 && i >= Math.max(firstArriving - 1, 0) ? v : null));
  const refLabel = { fill: viz.inkSecondary, fontSize: 11, fontFamily: va.mono };

  return (
    <Box
      sx={{
        height: 300,
        [`& .MuiLineChart-area[data-series="final"], & .MuiLineChart-area[data-series="arriving"]`]: { fill: `${viz.dailyArea} !important` },
        [`& .MuiLineChart-line[data-series="final"], & .MuiLineChart-line[data-series="arriving"]`]: { strokeWidth: 1.5 },
        [`& .MuiLineChart-line[data-series="arriving"]`]: { strokeDasharray: "4 3" },
      }}
    >
      <ChartsContainer
        xAxis={[{ id: "x", scaleType: "time", data: dates, valueFormatter: (d: Date, ctx) => (ctx.location === "tooltip" ? longDate(d) : shortDate(d)) }]}
        yAxis={[{ id: "y", min: 0, width: 40, valueFormatter: (v: number) => num(v) }]}
        series={[
          // drawn first, so the estimate and its band sit on top
          { type: "line", id: "final", label: "Daily ROAS, final", data: final, area: true, curve: "monotoneX", color: viz.dot, showMark: false, valueFormatter: (v) => (v === null ? null : roas3(v)) },
          {
            type: "line",
            id: "arriving",
            label: "Daily ROAS, revenue still arriving",
            data: arriving,
            area: true,
            curve: "monotoneX",
            color: viz.arriving,
            showMark: false,
            valueFormatter: (v, { dataIndex }) => (v === null || isFinal(dataIndex) ? null : roas3(v)),
          },
          { type: "line", id: "low", data: q10, stack: "band", color: "transparent", showMark: false, valueFormatter: () => null },
          {
            type: "line",
            id: "band",
            label: "80% range",
            data: q10.map((low, i) => (low === null || q90[i] === null ? null : (q90[i] as number) - low)),
            stack: "band",
            area: true,
            color: viz.band,
            showMark: false,
            valueFormatter: (_v, { dataIndex }) => (q10[dataIndex] === null ? null : `${roas3(q10[dataIndex]!)} – ${roas3(q90[dataIndex]!)}`),
          },
          {
            type: "line",
            id: "roas",
            label: "Estimate",
            data: dates.map((d) => at(d)?.roas ?? null),
            color: viz.estimate,
            showMark: false,
            connectNulls: true,
            valueFormatter: (v) => (v === null ? null : roas3(v)),
          },
        ]}
        margin={{ left: 0, right: 48, top: 16, bottom: 0 }}
        sx={chartSx}
      >
        <ChartsGrid horizontal />
        <AreaPlot />
        <LinePlot />
        <ChartsReferenceLine y={1} lineStyle={{ stroke: viz.breakEven, strokeDasharray: "4 4" }} />
        {target !== undefined && <ChartsReferenceLine y={target} lineStyle={{ stroke: viz.target, strokeDasharray: "2 4" }} />}
        {detail.estimates.map((e, i) =>
          e.shifted ? (
            // a shift usually stays flagged for several days: label only the first day
            <ChartsReferenceLine key={e.as_of} x={day(e.as_of)} label={detail.estimates[i - 1]?.shifted ? undefined : `shift ${e.as_of.slice(5)}`} labelAlign="start" lineStyle={{ stroke: viz.shift, strokeWidth: 1.5 }} labelStyle={{ ...refLabel, fill: viz.shift, textAnchor: "end" }} />
          ) : null,
        )}
        <ChartsXAxis />
        <ChartsYAxis />
        <ChartsAxisHighlight x="line" />
        <ChartsTooltip trigger="axis" />
      </ChartsContainer>
    </Box>
  );
}
