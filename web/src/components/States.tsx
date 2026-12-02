// Page states: loading blocks, an API error with a retry, and an empty state.
import { Box, Button, Skeleton } from "@mui/material";
import type { ReactNode } from "react";

import { va } from "../theme";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <Box aria-busy="true" aria-label={label} sx={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 4 }}>
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="rounded" height={108} />
        ))}
      </Box>
      <Skeleton variant="rounded" height={280} />
      <Box sx={{ fontSize: 12, color: va.mute }}>{label}</Box>
    </Box>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Box
      role="alert"
      sx={{ border: "1px solid rgba(250,56,62,0.45)", borderRadius: "8px", px: 6, py: 12, display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", gap: 3 }}
    >
      <Box sx={{ fontSize: 20, lineHeight: "28px", fontWeight: 600, color: va.inkStrong }}>Couldn't reach the API</Box>
      <Box sx={{ maxWidth: 420, color: va.body }}>Decisions you already made are saved. Try again, or check back in a minute.</Box>
      <Box sx={{ fontFamily: va.mono, fontSize: 12, color: va.mute }}>{message}</Box>
      {onRetry && (
        <Button variant="outlined" onClick={onRetry} sx={{ mt: 2 }}>
          Try again
        </Button>
      )}
    </Box>
  );
}

export function EmptyState({ title, description }: { title: string; description?: ReactNode }) {
  return (
    <Box
      role="status"
      sx={{ border: `1px dashed ${va.dashed}`, borderRadius: "8px", px: 6, py: 12, display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", gap: 3 }}
    >
      <Box sx={{ fontSize: 20, lineHeight: "28px", fontWeight: 600, color: va.inkStrong }}>{title}</Box>
      {description && <Box sx={{ maxWidth: 400, color: va.body }}>{description}</Box>}
    </Box>
  );
}
