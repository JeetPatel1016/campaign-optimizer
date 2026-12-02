// The newest run at a glance: a status pill in the top bar, and a banner while a run is going.
import { Box } from "@mui/material";

import { useRuns } from "../api/queries";
import { va } from "../theme";
import { STATUS } from "../viz";

const COLOR: Record<string, string> = { done: STATUS.good, running: STATUS.running, queued: STATUS.idle, failed: STATUS.critical };

export function RunStatus({ pill = true }: { pill?: boolean }) {
  const runs = useRuns(1);
  const run = runs.data?.[0];
  const text = runs.isError
    ? "Run status unavailable"
    : !run
      ? runs.isLoading ? "Loading run status…" : "No runs yet"
      : `Run #${run.id} · ${run.as_of} · ${run.status}${run.status === "done" ? ` · ${run.campaigns} campaigns` : ""}`;
  const color = runs.isError ? STATUS.critical : run ? (COLOR[run.status] ?? STATUS.idle) : STATUS.idle;
  const hollow = run?.status === "queued";

  return (
    <Box
      aria-live="polite"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 2,
        minWidth: 0,
        fontFamily: va.mono,
        ...(pill
          ? { fontSize: 13, lineHeight: "20px", px: 3, py: 1, border: `1px solid ${runs.isError || run?.status === "failed" ? "rgba(250,56,62,0.45)" : va.hairline}`, borderRadius: 999, color: va.ink }
          : { fontSize: 12, lineHeight: "16px", color: va.body }),
      }}
    >
      <Box aria-hidden sx={{ width: 7, height: 7, flex: "none", borderRadius: "50%", ...(hollow ? { border: `1px solid ${color}` } : { bgcolor: color }) }} />
      <Box component="span" sx={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{text}</Box>
    </Box>
  );
}

/** Shown on top of a page while a newer run is queued or running. */
export function RunBanner() {
  const run = useRuns(1).data?.[0];
  if (!run || (run.status !== "running" && run.status !== "queued")) return null;
  return (
    <Box role="status" sx={{ border: `1px solid ${va.hairline}`, borderRadius: "8px", px: 5, py: 3.5 }}>
      <Box component="span" sx={{ color: va.inkStrong, fontWeight: 500 }}>Run #{run.id} is {run.status}.</Box>{" "}
      <Box component="span" sx={{ color: va.body }}>You're seeing the latest finished run until it's done. Decisions you make now still apply.</Box>
    </Box>
  );
}
