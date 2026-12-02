// Daily budget as steps, on the same time axis as the ROAS chart above it.
import { Box } from "@mui/material";
import { LineChart } from "@mui/x-charts/LineChart";

import type { Schemas } from "../api/client";
import { money } from "../format";
import { va } from "../theme";
import { chartSx, viz } from "../viz";
import { day, shortDate } from "./chartTime";

type BudgetPoint = Schemas["BudgetPoint"];

/** The budget in force on each date: the latest entry effective on or before it. */
function inForce(budgets: BudgetPoint[], dates: Date[]): (number | null)[] {
  return dates.map((d) => {
    const current = budgets.filter((b) => day(b.effective_date) <= d).at(-1);
    return current ? current.budget : null;
  });
}

export function BudgetChart({ budgets, dates }: { budgets: BudgetPoint[]; dates: Date[] }) {
  return (
    <Box sx={{ mt: 5, pt: 4, borderTop: `1px dashed ${va.dashed}` }}>
      <Box sx={{ fontSize: 13, fontWeight: 600, color: va.inkStrong }}>Daily budget</Box>
      <Box sx={{ height: 140 }}>
        <LineChart
          xAxis={[{ scaleType: "time", data: dates, valueFormatter: shortDate }]}
          yAxis={[{ min: 0, width: 40, valueFormatter: (v: number) => `$${Math.round(v)}` }]}
          series={[
            {
              data: inForce(budgets, dates),
              label: "Budget",
              curve: "stepAfter",
              area: true,
              showMark: false,
              color: viz.budget,
              valueFormatter: (v) => (v === null ? null : money(v)),
            },
          ]}
          grid={{ horizontal: true }}
          hideLegend
          margin={{ left: 0, right: 48, top: 8, bottom: 0 }}
          sx={{ ...chartSx, "& .MuiLineChart-area": { fill: "rgba(242,242,242,0.06) !important" }, "& .MuiLineChart-line": { strokeWidth: 1.5 } }}
        />
      </Box>
    </Box>
  );
}
