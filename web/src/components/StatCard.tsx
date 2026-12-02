// A headline number: label, the value in mono, and an optional note.
import { Box, Paper } from "@mui/material";
import type { ReactNode } from "react";

import { va } from "../theme";

type Props = { label: string; value: ReactNode; note?: ReactNode; color?: string; size?: 20 | 24 };

export function StatCard({ label, value, note, color = va.inkStrong, size = 24 }: Props) {
  return (
    <Paper sx={{ px: 5, py: 4 }}>
      <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.mute }}>{label}</Box>
      <Box sx={{ fontFamily: va.mono, fontSize: size, lineHeight: size === 24 ? "32px" : "28px", color, mt: 1 }}>{value}</Box>
      {note && <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.body, mt: 1 }}>{note}</Box>}
    </Paper>
  );
}

/** Stat cards side by side, wrapping on narrow screens. */
export function StatGrid({ children, min = 210 }: { children: ReactNode; min?: number }) {
  return <Box sx={{ display: "grid", gridTemplateColumns: `repeat(auto-fit, minmax(${min}px, 1fr))`, gap: 4 }}>{children}</Box>;
}

/** "/day" after a money value, in the muted ink. */
export const perDay = <Box component="span" sx={{ fontSize: 14, color: va.mute }}>/day</Box>;
