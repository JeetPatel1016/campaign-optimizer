// One recommendation per campaign: action, budget change, ROAS range, confidence, the CM decision,
// and the reason underneath. A table on wide screens, cards on narrow ones.
import { Box, Button, Link } from "@mui/material";
import type { ReactNode } from "react";
import { Link as RouterLink } from "react-router-dom";

import type { Schemas } from "../api/client";
import { money, pct } from "../format";
import { eyebrow, va } from "../theme";
import type { Action } from "../viz";
import { ActionChip, Flags, Tag } from "./ActionChip";
import { RangeBar } from "./RangeBar";

type Rec = Schemas["RecommendationOut"];
export type Decide = (rec: Rec, decision: "accepted" | "rejected") => void;

const COLS = ["auto", "116px", "176px", "196px", "92px", "172px"];
const mono = { fontFamily: va.mono, fontSize: 13, lineHeight: "20px" };

export function budgetChange(rec: Rec): { text: string; color: string } {
  if (rec.budget === 0) return { text: "stays paused", color: va.mute };
  const change = rec.new_budget / rec.budget - 1;
  if (Math.abs(change) < 0.00005) return { text: "no change", color: va.mute };
  return { text: `${change > 0 ? "+" : "−"}${pct(Math.abs(change))}`, color: change > 0 ? va.greenSoft : va.warning };
}

const time = (iso: string | null) => (iso ? iso.slice(11, 16) : "");

function DecisionCell({ rec, onDecide, busy, full = false }: { rec: Rec; onDecide: Decide; busy: boolean; full?: boolean }) {
  if (rec.decision === "pending") {
    return (
      <Box sx={{ display: full ? "grid" : "flex", gridTemplateColumns: "1fr 1fr", gap: 2 }}>
        <Button variant="contained" disabled={busy} onClick={() => onDecide(rec, "accepted")} sx={full ? { minHeight: 44 } : undefined}>Accept</Button>
        <Button variant="outlined" disabled={busy} onClick={() => onDecide(rec, "rejected")} sx={full ? { minHeight: 44 } : undefined}>Reject</Button>
      </Box>
    );
  }
  const label = { auto: "Auto-applied", accepted: "Accepted", rejected: "Rejected" }[rec.decision] ?? rec.decision;
  const meta = rec.decision === "auto" ? "optimizer" : time(rec.decided_at);
  return (
    <div>
      <Box sx={{ fontSize: 13, lineHeight: "20px", color: rec.decision === "accepted" ? va.greenDeep : rec.decision === "rejected" ? va.body : va.mute }}>{label}</Box>
      {meta && <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.mute }}>{meta}</Box>}
    </div>
  );
}

const hasNotes = (rec: Rec) => rec.shifted || rec.uncertain || !!rec.llm_note;

/** Flags under a row (shifted, uncertain) and the LLM's note. The full reasoning is on the campaign page. */
function Notes({ rec }: { rec: Rec }) {
  return (
    <Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "6px 12px", fontSize: 12, lineHeight: "18px" }}>
      <Flags shifted={rec.shifted} uncertain={rec.uncertain} />
      {rec.llm_note && (
        <Box component="span" sx={{ display: "inline-flex", alignItems: "center", gap: 1.5, color: va.body }}>
          <Tag color={va.info}>LLM</Tag>
          {rec.llm_note}
        </Box>
      )}
    </Box>
  );
}

function Name({ rec }: { rec: Rec }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Link component={RouterLink} to={`/campaigns/${rec.campaign_id}`} sx={{ display: "block", color: va.ink, fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", "&:hover": { color: va.inkStrong } }}>
        {rec.campaign_name}
      </Link>
      <Box sx={{ fontSize: 12, lineHeight: "16px", color: va.mute, mt: "2px" }}>{rec.topic} · {rec.country}</Box>
    </Box>
  );
}

function Budget({ rec }: { rec: Rec }) {
  const change = budgetChange(rec);
  return (
    <Box sx={mono}>
      <Box sx={{ color: va.body, whiteSpace: "nowrap" }}>
        {money(rec.budget)} <Box component="span" sx={{ color: va.mute }}>→</Box> <Box component="span" sx={{ color: va.inkStrong }}>{money(rec.new_budget)}</Box>
      </Box>
      <Box sx={{ fontSize: 12, lineHeight: "16px", color: change.color }}>{change.text}</Box>
    </Box>
  );
}

const cell = (children: ReactNode, extra: object = {}) => <Box component="td" sx={{ p: 0, pr: 4, verticalAlign: "top", ...extra }}>{children}</Box>;

type Props = { rows: Rec[]; onDecide: Decide; busy: boolean; pLabel: string };

export function RecommendationsTable({ rows, onDecide, busy, pLabel }: Props) {
  return (
    <Box sx={{ overflowX: "auto" }}>
      <Box component="table" aria-label="Recommendations" sx={{ width: "100%", minWidth: 1000, borderCollapse: "collapse", tableLayout: "fixed" }}>
        <colgroup>{COLS.map((w, i) => <col key={i} style={{ width: w }} />)}</colgroup>
        <thead>
          <Box component="tr" sx={{ bgcolor: va.canvasSoft }}>
            {["Campaign", "Action", "Budget / day", "ROAS · 80% range", pLabel, "Decision"].map((h) => (
              <Box component="th" key={h} sx={{ ...eyebrow, textAlign: "left", py: 2.5, pl: h === "Campaign" ? 4 : 0, pr: 4, whiteSpace: "nowrap" }}>{h}</Box>
            ))}
          </Box>
        </thead>
        {rows.map((rec) => {
          const bg = rec.decision === "pending" ? "rgba(255,255,255,0.025)" : "transparent";
          const notes = hasNotes(rec);
          const pb = notes ? 0 : 3.5;
          return (
            <Box component="tbody" key={rec.id} sx={{ bgcolor: bg, borderTop: `1px solid ${va.hairline}` }}>
              <tr>
                {cell(<Name rec={rec} />, { pl: 4, pt: 3.5, pb })}
                {cell(<ActionChip action={rec.action as Action} />, { pt: 3.5, pb })}
                {cell(<Budget rec={rec} />, { pt: 3.5, pb })}
                {cell(<RangeBar roas={rec.roas} q10={rec.q10} q90={rec.q90} />, { pt: 3.5, pb })}
                {cell(<Box sx={{ ...mono, color: va.ink }}>{pct(rec.p_above_target)}</Box>, { pt: 3.5, pb })}
                <Box component="td" rowSpan={notes ? 2 : 1} sx={{ p: 0, pt: 3.5, pr: 4, pb: 3.5, verticalAlign: "top" }}>
                  <DecisionCell rec={rec} onDecide={onDecide} busy={busy} />
                </Box>
              </tr>
              {notes && (
                <tr>
                  <Box component="td" colSpan={5} sx={{ p: 0, pl: 4, pr: 4, pt: 2, pb: 3.5 }}><Notes rec={rec} /></Box>
                </tr>
              )}
            </Box>
          );
        })}
      </Box>
    </Box>
  );
}

export function RecommendationCards({ rows, onDecide, busy, pLabel }: Props) {
  return (
    <Box component="ul" aria-label="Recommendations" sx={{ listStyle: "none", m: 0, p: 0 }}>
      {rows.map((rec) => {
        const change = budgetChange(rec);
        return (
          <Box component="li" key={rec.id} sx={{ px: 4, py: 3.5, borderTop: `1px solid ${va.hairline}`, display: "flex", flexDirection: "column", gap: 2.5, bgcolor: rec.decision === "pending" ? "rgba(255,255,255,0.025)" : "transparent" }}>
            <Box sx={{ display: "flex", justifyContent: "space-between", gap: 3, alignItems: "flex-start" }}>
              <Name rec={rec} />
              <ActionChip action={rec.action as Action} />
            </Box>
            <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 3, fontFamily: va.mono, fontSize: 12, lineHeight: "18px" }}>
              <div>
                <Box sx={{ fontFamily: va.sans, color: va.mute }}>Budget / day</Box>
                <Box sx={{ color: va.inkStrong }}>{money(rec.budget)} → {money(rec.new_budget)}</Box>
                <Box sx={{ color: change.color }}>{change.text}</Box>
              </div>
              <div>
                <Box sx={{ fontFamily: va.sans, color: va.mute }}>ROAS · {pLabel}</Box>
                <Box sx={{ color: va.inkStrong }}>{rec.roas.toFixed(2)} <Box component="span" sx={{ color: va.mute }}>{rec.q10.toFixed(2)}–{rec.q90.toFixed(2)}</Box></Box>
                <Box sx={{ color: va.body }}>{pct(rec.p_above_target)}</Box>
              </div>
            </Box>
            {hasNotes(rec) && <Notes rec={rec} />}
            <DecisionCell rec={rec} onDecide={onDecide} busy={busy} full />
          </Box>
        );
      })}
    </Box>
  );
}
