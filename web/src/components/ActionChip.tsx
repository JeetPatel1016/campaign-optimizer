// An action as glyph + word in its colour, so colour is never the only signal.
import { Box, Tooltip } from "@mui/material";

import { va } from "../theme";
import { ACTION_CHIP, ACTION_GLYPH, ACTION_LABEL, type Action } from "../viz";

export function ActionChip({ action }: { action: Action }) {
  const { color, border } = ACTION_CHIP[action];
  return (
    <Box
      component="span"
      sx={{
        display: "inline-flex",
        alignItems: "center",
        gap: 1.5,
        px: 2,
        py: "1px",
        border: `1px solid ${border}`,
        borderRadius: "4px",
        color,
        fontSize: 12,
        lineHeight: "20px",
        fontWeight: 500,
        whiteSpace: "nowrap",
      }}
    >
      <Box component="span" aria-hidden sx={{ fontFamily: "monospace" }}>
        {ACTION_GLYPH[action]}
      </Box>
      {ACTION_LABEL[action]}
    </Box>
  );
}

/** A small tag beside a reason: "shifted", "LLM", "risk". */
export function Tag({ children, color, hint }: { children: string; color: string; hint?: string }) {
  const tag = (
    <Box
      component="span"
      tabIndex={hint ? 0 : undefined}
      sx={{ px: 1.5, borderRadius: "4px", border: `1px solid ${color}66`, color, fontSize: 12, lineHeight: "18px", fontWeight: 500, whiteSpace: "nowrap", cursor: hint ? "help" : undefined }}
    >
      {children}
    </Box>
  );
  return hint ? <Tooltip title={hint}>{tag}</Tooltip> : tag;
}

export const FLAG_HINT = {
  shifted: "Recent days look different from the weeks before, so older data counts for less.",
  uncertain: "Not confident enough to move the budget either way, so it holds. Worth a look.",
};

/** Why a recommendation needs attention: a detected shift, an uncertain estimate, or both. */
export function Flags({ shifted, uncertain }: { shifted: boolean; uncertain: boolean }) {
  return (
    <>
      {shifted && <Tag color={va.warning} hint={FLAG_HINT.shifted}>shifted</Tag>}
      {uncertain && <Tag color={va.body} hint={FLAG_HINT.uncertain}>uncertain</Tag>}
    </>
  );
}
