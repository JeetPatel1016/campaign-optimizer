// Strategy: pick a preset and set the target ROAS. Each preset's limits are shown in plain words.
import { Box, Button, Paper, TextField } from "@mui/material";
import { useState } from "react";

import type { Schemas } from "../api/client";
import { useMe, usePresets, useSaveStrategy } from "../api/queries";
import { useCM } from "../cm";
import { PageHeader } from "../components/PageHeader";
import { Panel } from "../components/Panel";
import { ErrorState, LoadingState } from "../components/States";
import { Switch } from "../components/Switch";
import { money, num } from "../format";
import { va } from "../theme";
import { useToast } from "../toast";

type Preset = Schemas["PresetOut"];

const ABOUT: Record<string, string> = {
  conservative: "Moves slowly and wants a clear margin before adding budget.",
  balanced: "Follows strong campaigns at a steady pace.",
  aggressive: "Chases winners fast. Needs more certainty, but only that ROAS beats target.",
};
const ORDER = ["conservative", "balanced", "aggressive"]; // slowest to fastest
const whole = (share: number) => `${Math.round(share * 100)}%`;
const title = (name: string) => name[0].toUpperCase() + name.slice(1);

function Row({ label, value, last = false }: { label: string; value: string; last?: boolean }) {
  return (
    <Box sx={{ display: "flex", justifyContent: "space-between", gap: 4, py: 2.5, borderBottom: last ? "none" : `1px solid ${va.hairline}` }}>
      <Box sx={{ color: va.mute }}>{label}</Box>
      <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.inkStrong, textAlign: "right" }}>{value}</Box>
    </Box>
  );
}

function PresetCard({ preset, target, selected, onPick }: { preset: Preset; target: number | null; selected: boolean; onPick: () => void }) {
  const bar = target === null ? "—" : num(target * (1 + preset.margin));
  return (
    <Paper
      component="button"
      type="button"
      onClick={onPick}
      aria-pressed={selected}
      sx={{
        display: "flex",
        flexDirection: "column",
        justifyContent: "flex-start", // a <button> centres its content by default
        textAlign: "left",
        font: "inherit",
        color: "inherit",
        cursor: "pointer",
        px: 6,
        py: 5,
        border: selected ? `2px solid ${va.green}` : `1px solid ${va.hairline}`,
        transition: "box-shadow 200ms, border-color 200ms",
        "&:hover": { boxShadow: "0 0 15px rgba(92,88,85,0.2)", borderColor: selected ? va.green : "#5c5855" },
        "&:focus-visible": { outline: `1px solid ${va.greenSoft}` },
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 2.5, mb: 2 }}>
        <Box aria-hidden sx={{ width: 16, height: 16, borderRadius: "50%", border: `1px solid ${selected ? va.green : "#5c5855"}`, display: "grid", placeItems: "center" }}>
          <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: selected ? va.green : "transparent" }} />
        </Box>
        <Box sx={{ fontSize: 18, lineHeight: "28px", fontWeight: 600, color: va.inkStrong }}>{title(preset.name)}</Box>
      </Box>
      <Box sx={{ color: va.body, mb: 4 }}>{ABOUT[preset.name] ?? ""}</Box>
      <Box sx={{ borderTop: `1px solid ${va.hairline}` }}>
        <Row label="Budget moves per day" value={`+${whole(preset.max_up)} / −${whole(preset.max_down)}`} />
        <Row label="Scales up when" value={`${whole(preset.p_up)} sure ROAS > ${bar}`} last />
        <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.mute, textAlign: "right" }}>
          {preset.margin ? `target + ${whole(preset.margin)}` : "the target itself"}
        </Box>
      </Box>
    </Paper>
  );
}

/** A fresh form per CM, so unsaved changes don't follow a switch to another CM. */
export function StrategyPage() {
  const { cmId } = useCM();
  return <StrategyForm key={cmId} cmId={cmId} />;
}

function StrategyForm({ cmId }: { cmId: number | null }) {
  const me = useMe(cmId);
  const presets = usePresets();
  const save = useSaveStrategy(cmId);
  const toast = useToast();
  const [draft, setDraft] = useState<{ preset: string; target: string; auto: boolean } | null>(null);
  const [savedFor, setSavedFor] = useState<number | null>(null);

  if (me.isError || presets.isError) {
    return (
      <>
        <PageHeader title="Strategy" />
        <ErrorState message={(me.error ?? presets.error)!.message} onRetry={() => { me.refetch(); presets.refetch(); }} />
      </>
    );
  }
  if (!me.data || !presets.data) return <LoadingState label="Loading strategy…" />;

  const saved = { preset: me.data.strategy.preset, target: num(me.data.strategy.target_roas), auto: me.data.strategy.auto_apply };
  const current = draft ?? saved;
  const target = Number(current.target);
  const valid = Number.isFinite(target) && target > 0.5 && target <= 5;
  const dirty = draft !== null && (draft.preset !== saved.preset || Number(draft.target) !== Number(saved.target) || draft.auto !== saved.auto);
  const chosen = presets.data.find((p) => p.name === current.preset) ?? presets.data[0];
  const status = dirty ? "Unsaved changes" : savedFor === cmId ? "Saved · applies from the next run" : `Current: ${title(saved.preset)}, target ${saved.target}, auto-apply ${saved.auto ? "on" : "off"}`;

  const onSave = () =>
    save.mutate(
      { preset: current.preset, target_roas: target, auto_apply: current.auto },
      { onSuccess: () => { setDraft(null); setSavedFor(cmId); toast("Strategy saved · applies from the next run"); } },
    );

  return (
    <>
      <PageHeader title="Strategy" description={`How hard the optimizer pushes ${me.data.name}'s campaigns. Changes apply from the next run.`} />
      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 4 }}>
        {[...presets.data].sort((a, b) => ORDER.indexOf(a.name) - ORDER.indexOf(b.name)).map((p) => (
          <PresetCard key={p.name} preset={p} target={valid ? target : null} selected={p.name === current.preset} onPick={() => setDraft({ ...current, preset: p.name })} />
        ))}
      </Box>
      <Box sx={{ display: "flex", flexWrap: "wrap", gap: 4, alignItems: "stretch" }}>
        <Panel title="Target ROAS" sx={{ flex: "1 1 280px" }}>
          <TextField
            value={current.target}
            onChange={(e) => setDraft({ ...current, target: e.target.value })}
            error={!valid}
            helperText={valid ? "Default 1.20. Break-even is 1.00." : "Enter a number above 0.50 and up to 5.00"}
            slotProps={{ htmlInput: { inputMode: "decimal", "aria-label": "Target ROAS", style: { fontFamily: va.mono } } }}
            fullWidth
          />
        </Panel>
        <Panel title={`${title(chosen.name)} also`} sx={{ flex: "2 1 420px" }}>
          <Row label="Pauses when this sure ROAS is under 0.85" value={`P(ROAS < 0.85) ≥ ${whole(chosen.p_pause)}`} />
          <Row label="Waits after a budget change before acting again" value={`${chosen.cooldown} day${chosen.cooldown === 1 ? "" : "s"}`} />
          <Row label="Needs this much weighted spend before acting at all" value={money(chosen.min_spend)} last />
        </Panel>
      </Box>
      <Panel>
        <Box sx={{ display: "flex", alignItems: "flex-start", gap: 4 }}>
          <Box sx={{ pt: "2px" }}>
            <Switch on={current.auto} label="Auto-apply recommendations" onClick={() => setDraft({ ...current, auto: !current.auto })} />
          </Box>
          <div>
            <Box sx={{ fontSize: 16, lineHeight: "24px", fontWeight: 600, color: va.inkStrong }}>Auto-apply recommendations</Box>
            <Box sx={{ color: va.body, maxWidth: 720 }}>
              {current.auto
                ? "On: each run's budget changes and pauses take effect straight away. You can still read every recommendation, and resume a paused campaign yourself."
                : "Off: recommendations wait for you to accept or reject them, and nothing changes until you do."}
            </Box>
          </div>
        </Box>
      </Panel>
      <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "flex-end", gap: 4, pt: 4, borderTop: `1px dashed ${va.dashed}` }}>
        {save.isError && <Box sx={{ color: va.danger, fontSize: 13 }}>{save.error.message}</Box>}
        <Box sx={{ fontSize: 13, color: va.mute }} role="status">{status}</Box>
        <Button variant="outlined" size="medium" disabled={!dirty} onClick={() => setDraft(null)}>Discard</Button>
        <Button variant="contained" size="medium" disabled={!dirty || !valid || save.isPending} onClick={onSave}>Save strategy</Button>
      </Box>
    </>
  );
}
