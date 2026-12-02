// Segmented control: a hairline group of buttons, the selected one filled.
import { Box, ButtonBase } from "@mui/material";

import { va } from "../theme";

type Props<T extends string> = {
  label: string;
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  fill?: boolean; // stretch options to the full width
};

export function Segmented<T extends string>({ label, options, value, onChange, fill = false }: Props<T>) {
  return (
    <Box
      role="group"
      aria-label={label}
      sx={{ display: fill ? "flex" : "inline-flex", flexWrap: "wrap", gap: "2px", p: "2px", border: `1px solid ${va.hairline}`, borderRadius: "6px" }}
    >
      {options.map((o) => {
        const on = o.value === value;
        return (
          <ButtonBase
            key={o.value}
            aria-pressed={on}
            onClick={() => onChange(o.value)}
            sx={{
              flex: fill ? 1 : undefined,
              px: 2.5,
              py: 1,
              borderRadius: "4px",
              fontSize: 13,
              lineHeight: "20px",
              fontWeight: 500,
              bgcolor: on ? va.canvasSoft : "transparent",
              color: on ? va.inkStrong : va.mute,
              "&:hover": { color: va.inkStrong },
              "&.Mui-focusVisible": { outline: `1px solid ${va.greenSoft}` },
            }}
          >
            {o.label}
          </ButtonBase>
        );
      })}
    </Box>
  );
}

export const VIEW_OPTIONS = [
  { value: "chart", label: "Chart" },
  { value: "table", label: "Table" },
] as const;
export type View = (typeof VIEW_OPTIONS)[number]["value"];
