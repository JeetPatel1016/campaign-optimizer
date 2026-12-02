// App shell: a sidebar with grouped pages; a top bar with the run status and the CM switcher.
// Narrow screens get a Menu button that opens the same nav in a drawer.
import { Box, Button, ButtonBase, Drawer, useMediaQuery } from "@mui/material";
import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { useRecommendations } from "../api/queries";
import { useCM } from "../cm";
import { eyebrow, va } from "../theme";
import { CMPicker } from "./CMPicker";
import { RunStatus } from "./RunStatus";

const SECTIONS = [
  { label: "Workspace", pages: [{ to: "/", label: "Overview" }, { to: "/recommendations", label: "Recommendations" }] },
  { label: "Controls", pages: [{ to: "/strategy", label: "Strategy" }, { to: "/rules", label: "Hard rules" }] },
  { label: "Insights", pages: [{ to: "/llm", label: "LLM log" }, { to: "/backtests", label: "Backtests" }] },
];
const PAGES = SECTIONS.flatMap((s) => s.pages);

function pageTitle(path: string) {
  if (path.startsWith("/campaigns/")) return "Campaign";
  return PAGES.find((p) => p.to === path)?.label ?? "";
}

/** Recommendations waiting for the current CM's decision, for the nav badge. */
function usePendingCount() {
  const { cmId } = useCM();
  const recs = useRecommendations(cmId === null ? {} : { cm: cmId });
  return cmId === null ? undefined : recs.data?.filter((r) => r.decision === "pending").length;
}

function NavRow({ to, label, count, onNavigate }: { to: string; label: string; count?: number; onNavigate: () => void }) {
  const { pathname } = useLocation();
  const active = to === "/" ? pathname === "/" : pathname.startsWith(to) || (to === "/recommendations" && pathname.startsWith("/campaigns/"));
  return (
    <ButtonBase
      component={NavLink}
      to={to}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      sx={{
        position: "relative",
        display: "flex",
        justifyContent: "flex-start",
        gap: 2.5,
        width: "100%",
        minHeight: 36,
        px: 3,
        py: 2,
        borderRadius: "6px",
        fontSize: 14,
        lineHeight: "20px",
        fontWeight: active ? 500 : 400,
        color: active ? va.inkStrong : va.body,
        bgcolor: active ? va.canvasSoft : "transparent",
        "&:hover": { bgcolor: active ? va.canvasSoft : "rgba(255,255,255,0.03)", color: va.inkStrong },
        "&.Mui-focusVisible": { outline: `1px solid ${va.greenSoft}` },
      }}
    >
      {active && <Box aria-hidden sx={{ position: "absolute", left: 0, top: 8, bottom: 8, width: 2, borderRadius: "2px", bgcolor: va.green }} />}
      <Box component="span" sx={{ flex: 1, textAlign: "left" }}>{label}</Box>
      {count !== undefined && (
        <Box component="span" aria-label={`${count} waiting`} sx={{ fontFamily: va.mono, fontSize: 12, color: va.mute }}>
          {count}
        </Box>
      )}
    </ButtonBase>
  );
}

function Nav({ onNavigate }: { onNavigate: () => void }) {
  const pending = usePendingCount();
  return (
    <Box component="nav" aria-label="Pages">
      {SECTIONS.map((s) => (
        <Box key={s.label} sx={{ display: "flex", flexDirection: "column", gap: "2px", mb: 3 }}>
          <Box sx={{ ...eyebrow, px: 3, py: 2 }}>{s.label}</Box>
          {s.pages.map((p) => (
            <NavRow key={p.to} {...p} count={p.to === "/recommendations" ? pending : undefined} onNavigate={onNavigate} />
          ))}
        </Box>
      ))}
    </Box>
  );
}

const Brand = () => <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong }}>Campaign Optimizer</Box>;

export function Layout() {
  const wide = useMediaQuery("(min-width:900px)");
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const close = () => setOpen(false);

  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      {wide ? (
        <Box component="aside" sx={{ width: 232, flex: "none", borderRight: `1px solid ${va.hairline}`, px: 3, py: 5, position: "sticky", top: 0, height: "100vh", overflowY: "auto" }}>
          <Box sx={{ px: 3, pb: 4 }}><Brand /></Box>
          <Nav onNavigate={close} />
        </Box>
      ) : (
        <Drawer open={open} onClose={close} keepMounted slotProps={{ paper: { sx: { width: 280, maxWidth: "85%", px: 3, py: 4, display: "flex", flexDirection: "column" } } }}>
          <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", pl: 3, pb: 3 }}>
            <Brand />
            <ButtonBase aria-label="Close menu" onClick={close} sx={{ width: 44, height: 44, color: va.mute, fontSize: 22 }}>×</ButtonBase>
          </Box>
          <Nav onNavigate={close} />
          <Box sx={{ mt: "auto", p: 3, borderTop: `1px dashed ${va.dashed}`, display: "flex", flexDirection: "column", gap: 2 }}>
            <Box sx={{ fontSize: 12, color: va.mute }}>Campaign manager</Box>
            <CMPicker fill />
          </Box>
        </Drawer>
      )}

      <Box sx={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
        {wide ? (
          <Box component="header" sx={{ height: 60, flex: "none", borderBottom: `1px solid ${va.hairline}`, px: 8, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 4 }}>
            <RunStatus />
            <Box sx={{ display: "flex", alignItems: "center", gap: 3 }}>
              <Box sx={{ fontSize: 12, color: va.mute }}>Campaign manager</Box>
              <CMPicker />
            </Box>
          </Box>
        ) : (
          <Box component="header" sx={{ borderBottom: `1px solid ${va.hairline}`, px: 4, py: 3, display: "flex", flexDirection: "column", gap: 2.5 }}>
            <Box sx={{ display: "flex", alignItems: "center", gap: 3 }}>
              <Button variant="outlined" onClick={() => setOpen(true)}>Menu</Button>
              <Box sx={{ flex: 1, fontSize: 15, fontWeight: 600, color: va.inkStrong }}>{pageTitle(pathname)}</Box>
            </Box>
            <RunStatus pill={false} />
          </Box>
        )}
        <Box component="main" sx={{ p: wide ? 8 : "20px 16px", display: "flex", flexDirection: "column", gap: 6, minWidth: 0, maxWidth: 1440 }}>
          <Outlet />
        </Box>
      </Box>
    </Box>
  );
}
