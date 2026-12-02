// VoltAgent design system, mapped onto MUI: one near-black canvas, one green accent, hairline
// borders instead of shadows, Inter for text and JetBrains Mono for numbers. Dark only (the
// design system has no light mode).
import { createTheme } from "@mui/material/styles";

/** Design tokens (tokens/colors.css, spacing.css, effects.css). */
export const va = {
  green: "#00d992",
  greenSoft: "#2fd6a1",
  greenDeep: "#10b981",
  onGreen: "#101010",
  canvas: "#101010",
  canvasSoft: "#1a1a1a",
  hairline: "#3d3a39",
  hairlineSoft: "#b8b3b0",
  dashed: "rgba(79,93,117,0.4)",
  ink: "#f2f2f2",
  inkStrong: "#ffffff",
  body: "#bdbdbd",
  mute: "#8b949e",
  danger: "#fa383e",
  warning: "#ffba00",
  info: "#54c7ec",
  mono: '"JetBrains Mono Variable", SFMono-Regular, Menlo, Consolas, monospace',
  sans: '"Inter Variable", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif',
  modalShadow: "0 20px 60px rgba(0,0,0,0.7), 0 0 0 1px rgba(148,163,184,0.1) inset",
};

/** The uppercase tracked label used for table heads and nav groups. */
export const eyebrow = {
  fontSize: 12,
  lineHeight: "16px",
  fontWeight: 600,
  letterSpacing: "2.16px",
  textTransform: "uppercase",
  color: va.mute,
} as const;

export const theme = createTheme({
  palette: {
    mode: "dark",
    primary: { main: va.green, light: va.greenSoft, dark: va.greenDeep, contrastText: va.onGreen },
    error: { main: va.danger },
    warning: { main: va.warning },
    info: { main: va.info },
    background: { default: va.canvas, paper: va.canvas },
    text: { primary: va.ink, secondary: va.body, disabled: va.mute },
    divider: va.hairline,
    action: { hover: "rgba(255,255,255,0.03)", selected: va.canvasSoft },
  },
  shape: { borderRadius: 6 },
  spacing: 4, // the design system's 4px base
  typography: {
    fontFamily: va.sans,
    fontSize: 14,
    h1: { fontSize: 30, lineHeight: "36px", fontWeight: 400, letterSpacing: "-0.6px", color: va.inkStrong },
    h2: { fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong },
    body1: { fontSize: 14, lineHeight: "20px" },
    body2: { fontSize: 12, lineHeight: "16px" },
    button: { textTransform: "none", fontWeight: 600, fontSize: 14, lineHeight: "20px" },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { WebkitFontSmoothing: "antialiased", fontFeatureSettings: '"calt", "rlig"' },
        "::selection": { background: "rgba(0,217,146,0.3)", color: va.inkStrong },
        a: { color: va.greenDeep, textDecoration: "none" },
        "a:hover": { color: va.inkStrong },
      },
    },
    MuiPaper: {
      defaultProps: { elevation: 0, variant: "outlined" },
      styleOverrides: { root: { backgroundImage: "none", borderColor: va.hairline }, rounded: { borderRadius: 8 } },
    },
    MuiButtonBase: { defaultProps: { disableRipple: true } },
    MuiLink: { defaultProps: { underline: "none" }, styleOverrides: { root: { color: va.greenDeep, "&:hover": { color: va.inkStrong } } } },
    MuiButton: {
      defaultProps: { disableElevation: true, size: "small" },
      styleOverrides: {
        root: { borderRadius: 6, border: "1px solid transparent", transition: "background 120ms, border-color 120ms, color 120ms" },
        sizeSmall: { padding: "5px 12px" },
        sizeMedium: { padding: "11px 16px", fontSize: 16, lineHeight: "24px" },
        contained: {
          backgroundColor: va.green,
          color: va.onGreen,
          "&:hover": { backgroundColor: va.greenSoft },
          "&.Mui-disabled": { backgroundColor: va.green, color: va.onGreen, opacity: 0.4 },
        },
        outlined: {
          backgroundColor: va.canvas,
          color: va.ink,
          borderColor: va.hairline,
          "&:hover": { backgroundColor: va.canvasSoft, borderColor: va.mute },
          "&.Mui-disabled": { color: va.ink, borderColor: va.hairline, opacity: 0.4 },
        },
        text: { color: va.greenSoft, "&:hover": { backgroundColor: va.canvasSoft } },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: va.canvasSoft,
          borderRadius: 6,
          "& .MuiOutlinedInput-notchedOutline": { borderColor: va.hairline },
          "&:hover .MuiOutlinedInput-notchedOutline": { borderColor: va.mute },
          "&.Mui-focused .MuiOutlinedInput-notchedOutline": { borderColor: va.greenSoft, borderWidth: 1, boxShadow: `0 0 0 1px ${va.greenSoft}` },
          "&.Mui-error .MuiOutlinedInput-notchedOutline": { borderColor: va.danger, boxShadow: "none" },
        },
        input: { padding: "11px 16px" },
      },
    },
    MuiFormHelperText: { styleOverrides: { root: { marginLeft: 0, fontSize: 12, lineHeight: "16px", color: va.mute } } },
    MuiTableCell: {
      styleOverrides: {
        root: { borderColor: va.hairline, padding: "12px 16px", fontSize: 14, lineHeight: "20px", color: va.body },
        head: { ...eyebrow, backgroundColor: va.canvasSoft, padding: "10px 16px", whiteSpace: "nowrap" },
      },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: { fontSize: 12, lineHeight: "16px", backgroundColor: va.canvasSoft, color: va.ink, border: `1px solid ${va.hairline}` },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: { backgroundColor: va.canvas, border: `1px solid ${va.hairline}`, borderRadius: 8, boxShadow: va.modalShadow },
      },
    },
    MuiBackdrop: { styleOverrides: { root: { backgroundColor: "rgba(0,0,0,0.6)" } } },
    MuiDrawer: { styleOverrides: { paper: { backgroundColor: va.canvas, borderColor: va.hairline, backgroundImage: "none" } } },
    MuiSkeleton: { styleOverrides: { root: { backgroundColor: va.canvasSoft } } },
  },
});
