// An on/off switch (role=switch), in the design system's green.
import { Box, ButtonBase } from "@mui/material";

import { va } from "../theme";

export function Switch({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) {
  return (
    <ButtonBase
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={onClick}
      sx={{ position: "relative", width: 34, height: 20, borderRadius: 999, border: `1px solid ${on ? va.green : va.hairline}`, bgcolor: on ? va.green : va.canvasSoft, "&.Mui-focusVisible": { outline: `1px solid ${va.greenSoft}` } }}
    >
      <Box sx={{ position: "absolute", top: 2, left: on ? 16 : 2, width: 14, height: 14, borderRadius: "50%", bgcolor: on ? va.canvas : va.mute, transition: "left 120ms" }} />
    </ButtonBase>
  );
}
