// Chart colours from the Claude Design handoff (CO App.dc.html). Colour is always paired with a
// glyph, a text label or a legend, and every chart has a table view: several of these hues sit
// close for red-green colour-blind readers (validate_palette.js flags them).
import { va } from "./theme";

export const ACTIONS = ["scale_up", "scale_down", "hold", "pause"] as const;
export type Action = (typeof ACTIONS)[number];

export const ACTION_LABEL: Record<Action, string> = {
  scale_up: "Scale up",
  scale_down: "Scale down",
  hold: "Hold",
  pause: "Pause",
};

export const ACTION_GLYPH: Record<Action, string> = { scale_up: "↑", scale_down: "↓", hold: "=", pause: "‖" };

/** Action label text and border (the design's chip colours). */
export const ACTION_CHIP: Record<Action, { color: string; border: string }> = {
  scale_up: { color: va.green, border: "rgba(0,217,146,0.4)" },
  scale_down: { color: va.warning, border: "rgba(255,186,0,0.4)" },
  hold: { color: va.body, border: va.hairline },
  pause: { color: va.danger, border: "rgba(250,56,62,0.45)" },
};

export const viz = {
  action: { scale_up: va.green, scale_down: va.warning, hold: "#6e7681", pause: va.danger } satisfies Record<Action, string>,
  estimate: va.info,
  band: "rgba(84,199,236,0.18)",
  dot: va.body,
  dailyArea: "rgba(189,189,189,0.07)",
  arriving: va.warning,
  shift: va.warning,
  budget: va.ink,
  surface: va.canvas,
  ink: va.ink,
  inkSecondary: va.mute,
  grid: "#262423",
  axis: va.hairline,
  breakEven: va.hairlineSoft,
  target: va.greenDeep,
};

/** Run and campaign states, always shown with a text label. */
export const STATUS = { good: va.green, running: va.info, critical: va.danger, idle: va.mute };

/** Axis, tick and grid styling for MUI X charts. */
export const chartSx = {
  "& .MuiChartsAxis-tickLabel": { fill: viz.inkSecondary, fontFamily: va.mono, fontSize: 11 },
  "& .MuiChartsAxis-label": { fill: viz.inkSecondary },
  "& .MuiChartsAxis-line, & .MuiChartsAxis-tick": { stroke: viz.axis },
  "& .MuiChartsGrid-line": { stroke: viz.grid },
};
