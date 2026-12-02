// Hard rules: kill switches checked before the model. View, switch on/off, edit inline, add, delete.
import { Box, Button, ButtonBase, MenuItem, TextField } from "@mui/material";
import { useState } from "react";

import type { Schemas } from "../api/client";
import { useRuleChange, useRules } from "../api/queries";
import { useCM } from "../cm";
import { PageHeader } from "../components/PageHeader";
import { Segmented } from "../components/Segmented";
import { ErrorState, LoadingState } from "../components/States";
import { money, num } from "../format";
import { eyebrow, va } from "../theme";
import { useToast } from "../toast";

type Rule = Schemas["RuleOut"];
type Patch = Schemas["RulePatch"];
type Draft = {
  name: string;
  metric: NonNullable<Patch["metric"]>;
  window_days: NonNullable<Patch["window_days"]>;
  op: NonNullable<Patch["op"]>;
  threshold: string;
  min_spend: string;
};

const COLS = "64px minmax(160px,1fr) minmax(220px,1.4fr) 170px 140px";
const OPS: Record<string, string> = { "<": "<", "<=": "≤", ">": ">", ">=": "≥" };
const NEW: Draft = { name: "", metric: "roas", window_days: 3, op: "<", threshold: "0.60", min_spend: "100" };

const condition = (r: { metric: string; op: string; threshold: number; window_days: number }) =>
  `${r.metric === "roas" ? "ROAS" : "Revenue"} ${OPS[r.op] ?? r.op} ${r.metric === "roas" ? num(r.threshold) : money(r.threshold)} over ${r.window_days} days`;

function problem(d: Draft): string {
  if (!d.name.trim()) return "Give the rule a name.";
  if (!Number.isFinite(Number(d.threshold)) || d.threshold.trim() === "") return "Threshold must be a number.";
  if (!Number.isFinite(Number(d.min_spend)) || Number(d.min_spend) < 0) return "Minimum spend must be $0 or more.";
  return "";
}

function Switch({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) {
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

const field = { "& .MuiOutlinedInput-root": { bgcolor: va.canvas }, "& input, & .MuiSelect-select": { fontFamily: va.mono, fontSize: 13 } };

function Editor({ initial, busy, onCancel, onSave }: { initial: Draft; busy: boolean; onCancel: () => void; onSave: (d: Draft) => void }) {
  const [d, setD] = useState(initial);
  const [error, setError] = useState("");
  const set = (key: keyof Draft) => (e: { target: { value: string } }) => setD({ ...d, [key]: e.target.value });
  const preview = Number.isFinite(Number(d.threshold))
    ? `Pauses when ${condition({ ...d, threshold: Number(d.threshold) })}, after ${money(Number(d.min_spend) || 0)} spend`
    : "";
  const label = (text: string) => <Box component="span" sx={{ fontWeight: 500, color: va.ink }}>{text}</Box>;

  return (
    <Box sx={{ p: 4, borderTop: `1px solid ${va.hairline}`, bgcolor: va.canvasSoft, display: "flex", flexDirection: "column", gap: 3.5 }}>
      <Box sx={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 3, alignItems: "end" }}>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label("Name")}
          <TextField value={d.name} onChange={set("name")} placeholder="e.g. Weekend crash" sx={{ ...field, "& input": { fontFamily: va.sans } }} />
        </Box>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label("Metric")}
          <TextField select value={d.metric} onChange={set("metric")} sx={field}>
            <MenuItem value="roas">Corrected ROAS</MenuItem>
            <MenuItem value="revenue">Corrected revenue</MenuItem>
          </TextField>
        </Box>
        <Box sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label("Window")}
          <Segmented label="Window" fill options={[{ value: "3", label: "3 days" }, { value: "7", label: "7 days" }]} value={String(d.window_days)} onChange={(v) => setD({ ...d, window_days: v === "7" ? 7 : 3 })} />
        </Box>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label("Operator")}
          <TextField select value={d.op} onChange={set("op")} sx={field}>
            {Object.entries(OPS).map(([value, text]) => <MenuItem key={value} value={value}>{text}</MenuItem>)}
          </TextField>
        </Box>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label(d.metric === "revenue" ? "Threshold ($)" : "Threshold")}
          <TextField value={d.threshold} onChange={set("threshold")} slotProps={{ htmlInput: { inputMode: "decimal" } }} sx={field} />
        </Box>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          {label("Min. spend ($)")}
          <TextField value={d.min_spend} onChange={set("min_spend")} slotProps={{ htmlInput: { inputMode: "decimal" } }} sx={field} />
        </Box>
      </Box>
      <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 3 }}>
        <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.body }}>{preview}</Box>
        {error && <Box role="alert" sx={{ fontSize: 13, color: va.danger }}>{error}</Box>}
        <Box sx={{ ml: "auto", display: "flex", gap: 2 }}>
          <Button variant="outlined" onClick={onCancel}>Cancel</Button>
          <Button
            variant="contained"
            disabled={busy}
            onClick={() => {
              const why = problem(d);
              setError(why);
              if (!why) onSave(d);
            }}
          >
            Save rule
          </Button>
        </Box>
      </Box>
    </Box>
  );
}

/** A fresh editor state per CM, so an open edit doesn't follow a switch to another CM. */
export function RulesPage() {
  const { cmId } = useCM();
  return <RulesList key={cmId} cmId={cmId} />;
}

function RulesList({ cmId }: { cmId: number | null }) {
  const rules = useRules(cmId);
  const change = useRuleChange(cmId);
  const toast = useToast();
  const [editing, setEditing] = useState<number | "new" | null>(null);

  if (rules.isError) {
    return (
      <>
        <PageHeader title="Hard rules" />
        <ErrorState message={rules.error.message} onRetry={() => rules.refetch()} />
      </>
    );
  }
  if (!rules.data) return <LoadingState label="Loading rules…" />;

  const save = (id: number | undefined, d: Draft, enabled = true) =>
    change.mutate(
      {
        id,
        body: { name: d.name.trim(), metric: d.metric, window_days: d.window_days, op: d.op, threshold: Number(d.threshold), min_spend: Number(d.min_spend), ...(id === undefined && { enabled }) },
      },
      { onSuccess: () => { setEditing(null); toast("Rule saved · takes effect at the next run"); } },
    );
  // the API only stores the values RulePatch allows, so the casts hold
  const toDraft = (r: Rule): Draft => ({
    name: r.name,
    metric: r.metric as Draft["metric"],
    window_days: r.window_days as Draft["window_days"],
    op: r.op as Draft["op"],
    threshold: String(r.threshold),
    min_spend: String(r.min_spend),
  });

  return (
    <>
      <PageHeader
        title="Hard rules"
        description="Kill switches for your campaigns. They're checked before the model, and a match pauses the campaign immediately. Changes take effect at the next daily run."
        actions={<Button variant="contained" size="medium" disabled={editing !== null} onClick={() => setEditing("new")}>Add rule</Button>}
      />
      {change.isError && <Box role="alert" sx={{ color: va.danger, fontSize: 13 }}>{change.error.message}</Box>}
      <Box sx={{ border: `1px solid ${va.hairline}`, borderRadius: "8px", overflowX: "auto" }}>
        <Box sx={{ minWidth: 760 }}>
          <Box sx={{ ...eyebrow, display: "grid", gridTemplateColumns: COLS, gap: 4, px: 4, py: 2.5, bgcolor: va.canvasSoft }}>
            <span>On</span><span>Name</span><span>Pauses when</span><span>Min. spend</span><span />
          </Box>
          {rules.data.map((r) =>
            editing === r.id ? (
              <Editor key={r.id} initial={toDraft(r)} busy={change.isPending} onCancel={() => setEditing(null)} onSave={(d) => save(r.id, d)} />
            ) : (
              <Box key={r.id} sx={{ display: "grid", gridTemplateColumns: COLS, gap: 4, alignItems: "center", px: 4, py: 3.5, borderTop: `1px solid ${va.hairline}` }}>
                <Switch on={r.enabled} label={`${r.name}: ${r.enabled ? "on" : "off"}`} onClick={() => change.mutate({ id: r.id, body: { enabled: !r.enabled } })} />
                <Box sx={{ color: va.inkStrong, fontWeight: 500, opacity: r.enabled ? 1 : 0.5 }}>{r.name}</Box>
                <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.body, opacity: r.enabled ? 1 : 0.5 }}>{condition(r)}</Box>
                <Box sx={{ fontFamily: va.mono, fontSize: 13, color: va.body, opacity: r.enabled ? 1 : 0.5 }}>after {money(r.min_spend)}</Box>
                <Box sx={{ display: "flex", gap: 1, justifyContent: "flex-end" }}>
                  <Button variant="text" disabled={editing !== null} onClick={() => setEditing(r.id)}>Edit</Button>
                  <Button
                    variant="text"
                    disabled={editing !== null || change.isPending}
                    sx={{ color: va.danger }}
                    onClick={() => change.mutate({ id: r.id, remove: true }, { onSuccess: () => toast(`Deleted “${r.name}”`) })}
                  >
                    Delete
                  </Button>
                </Box>
              </Box>
            ),
          )}
          {editing === "new" && <Editor initial={NEW} busy={change.isPending} onCancel={() => setEditing(null)} onSave={(d) => save(undefined, d)} />}
          {rules.data.length === 0 && editing !== "new" && (
            <Box role="status" sx={{ py: 8, px: 4, textAlign: "center", color: va.body, borderTop: `1px solid ${va.hairline}` }}>No hard rules. Campaigns are only paused by the model.</Box>
          )}
        </Box>
      </Box>
      <Box sx={{ fontSize: 12, color: va.mute }}>
        ROAS and revenue are corrected for revenue still arriving. A rule only fires once the campaign has spent at least the minimum in the window.
      </Box>
    </>
  );
}
