// A card with an optional header (title, one-line description, actions on the right).
import { Box, Paper, Typography, type SxProps, type Theme } from "@mui/material";
import type { ReactNode } from "react";

import { va } from "../theme";

type Props = {
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  flush?: boolean; // body without padding, e.g. for a list of rows
  sx?: SxProps<Theme>;
};

export function Panel({ title, description, actions, children, flush = false, sx }: Props) {
  return (
    <Paper sx={{ minWidth: 0, display: "flex", flexDirection: "column", overflow: "hidden", ...sx }}>
      {(title || actions) && (
        <Box sx={{ display: "flex", alignItems: "flex-start", flexWrap: "wrap", gap: 3, px: 6, pt: 5, pb: 4 }}>
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            {title && <Typography variant="h2">{title}</Typography>}
            {description && <Typography variant="body2" sx={{ color: va.mute }}>{description}</Typography>}
          </Box>
          {actions}
        </Box>
      )}
      <Box sx={{ px: flush ? 0 : 6, pb: flush ? 0 : 5, pt: title || actions ? 0 : flush ? 0 : 5, flexGrow: 1 }}>{children}</Box>
    </Paper>
  );
}
