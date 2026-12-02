import { Box, Typography } from "@mui/material";
import type { ReactNode } from "react";

import { va } from "../theme";

/** The page's single h1, a one-line description, and optional actions on the right. */
export function PageHeader({ title, description, actions }: { title: ReactNode; description?: ReactNode; actions?: ReactNode }) {
  return (
    <Box sx={{ display: "flex", alignItems: "flex-end", flexWrap: "wrap", gap: 4 }}>
      <Box sx={{ flexGrow: 1, minWidth: 0, maxWidth: 720, display: "flex", flexDirection: "column", gap: 1 }}>
        <Typography variant="h1">{title}</Typography>
        {description && <Box sx={{ color: va.body }}>{description}</Box>}
      </Box>
      {actions}
    </Box>
  );
}
