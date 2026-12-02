// ROAS estimate (dot) on its 80% range (bar), with a tick at break-even 1.0. The colour says
// where the range sits against break-even, and the caption says it in words.
import { Box } from "@mui/material";

import { num } from "../format";
import { va } from "../theme";

const LO = 0.2;
const HI = 2.2; // scale 0.2-2.2; values outside are clipped at the edge
const pos = (v: number) => `${(Math.max(0, Math.min(1, (v - LO) / (HI - LO))) * 100).toFixed(2)}%`;

export function rangeVerdict(q10: number, q90: number) {
  if (q10 > 1) return { color: va.green, fill: "rgba(0,217,146,0.35)", text: "Whole range above break-even" };
  if (q90 < 1) return { color: va.danger, fill: "rgba(250,56,62,0.35)", text: "Whole range below break-even" };
  return { color: va.body, fill: "rgba(189,189,189,0.3)", text: "Range straddles break-even" };
}

export function RangeBar({ roas, q10, q90, size = 13 }: { roas: number; q10: number; q90: number; size?: 13 | 20 }) {
  const v = rangeVerdict(q10, q90);
  const label = `ROAS ${num(roas)}, 80% range ${num(q10)} to ${num(q90)}. ${v.text}.`;
  return (
    <Box role="img" aria-label={label} title={`${label} Tick = break-even 1.0.`}>
      <Box aria-hidden sx={{ display: "flex", alignItems: "baseline", gap: 2, fontFamily: va.mono }}>
        <Box component="span" sx={{ fontSize: size, lineHeight: size === 20 ? "28px" : "20px", color: va.inkStrong }}>{num(roas)}</Box>
        <Box component="span" sx={{ fontSize: 12, color: va.mute }}>{num(q10)}–{num(q90)}</Box>
      </Box>
      <Box aria-hidden sx={{ position: "relative", height: 12, mt: 1.5, minWidth: 120 }}>
        <Box sx={{ position: "absolute", left: 0, right: 0, top: 6, height: "1px", bgcolor: va.hairline }} />
        <Box sx={{ position: "absolute", left: pos(1), top: 0, bottom: 0, width: "1px", bgcolor: va.hairlineSoft }} />
        <Box sx={{ position: "absolute", left: pos(q10), width: `calc(${pos(q90)} - ${pos(q10)})`, top: 4, height: 5, borderRadius: "2px", bgcolor: v.fill }} />
        <Box sx={{ position: "absolute", left: pos(roas), top: 2, width: 9, height: 9, ml: "-5px", borderRadius: "50%", bgcolor: v.color, border: `1px solid ${va.canvas}` }} />
      </Box>
    </Box>
  );
}
