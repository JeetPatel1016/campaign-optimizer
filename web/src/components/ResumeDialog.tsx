// A CM revives a paused campaign at a budget they choose (the optimizer never does this).
import { Alert, Box, Button, ButtonBase, Dialog, TextField } from "@mui/material";
import { useState } from "react";

import { useResume } from "../api/queries";
import { money } from "../format";
import { va } from "../theme";
import { useToast } from "../toast";

type Props = { campaignId: string; name: string; launchBudget: number; open: boolean; onClose: () => void };

export function ResumeDialog({ campaignId, name, launchBudget, open, onClose }: Props) {
  const [budget, setBudget] = useState(launchBudget.toFixed(2));
  const resume = useResume();
  const toast = useToast();
  const value = Number(budget);
  const valid = Number.isFinite(value) && value >= 10;

  return (
    <Dialog open={open} onClose={onClose} aria-labelledby="resume-title" slotProps={{ paper: { sx: { width: 460, maxWidth: "100%", m: 4 } } }}>
      <Box sx={{ display: "flex", justifyContent: "space-between", alignItems: "center", px: 6, pt: 5 }}>
        <Box id="resume-title" sx={{ fontSize: 20, lineHeight: "28px", fontWeight: 600, color: va.inkStrong }}>Resume campaign</Box>
        <ButtonBase aria-label="Close" onClick={onClose} sx={{ color: va.mute, fontSize: 20, p: 1 }}>×</ButtonBase>
      </Box>
      <Box sx={{ px: 6, pt: 3, pb: 6, color: va.body, display: "flex", flexDirection: "column", gap: 4 }}>
        <div>
          {name} restarts from the next simulated day. From then on it's judged only on new data — the days before the pause won't count toward its estimate.
        </div>
        <Box component="label" sx={{ display: "flex", flexDirection: "column", gap: 1.5 }}>
          <Box component="span" sx={{ fontWeight: 500, color: va.ink }}>Daily budget ($)</Box>
          <TextField
            autoFocus
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            error={!valid}
            helperText={valid ? `Defaults to the launch budget (${money(launchBudget)}). Minimum $10.00.` : "Minimum daily budget is $10.00"}
            slotProps={{ htmlInput: { inputMode: "decimal", style: { fontFamily: va.mono } } }}
            fullWidth
          />
        </Box>
        {resume.isError && <Alert severity="error" variant="outlined">{resume.error.message}</Alert>}
        <Box sx={{ display: "flex", justifyContent: "flex-end", gap: 3, pt: 4, borderTop: `1px solid ${va.hairline}` }}>
          <Button variant="outlined" onClick={onClose}>Cancel</Button>
          <Button
            variant="contained"
            disabled={!valid || resume.isPending}
            onClick={() => resume.mutate({ campaignId, budget: value }, { onSuccess: () => { toast(`Resumes at ${money(value)}/day`); onClose(); } })}
          >
            Resume
          </Button>
        </Box>
      </Box>
    </Dialog>
  );
}
