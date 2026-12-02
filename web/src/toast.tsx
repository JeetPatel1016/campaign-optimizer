// A short confirmation in the corner after an action ("Accepted · <campaign>").
import { Box, Snackbar } from "@mui/material";
import { createContext, useContext, useState, type ReactNode } from "react";

import { va } from "./theme";

const ToastContext = createContext<(text: string) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [text, setText] = useState<string | null>(null);
  return (
    <ToastContext.Provider value={setText}>
      {children}
      <Snackbar open={text !== null} autoHideDuration={3200} onClose={() => setText(null)} anchorOrigin={{ vertical: "bottom", horizontal: "right" }}>
        <Box
          role="status"
          sx={{ display: "flex", alignItems: "flex-start", gap: 3, width: 360, maxWidth: "100%", bgcolor: va.canvas, border: `1px solid ${va.hairline}`, borderRadius: "8px", px: 4, py: 3.5, boxShadow: "0 8px 24px rgba(0,0,0,0.5)" }}
        >
          <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: va.green, mt: 1.5, flex: "none" }} />
          <Box sx={{ fontWeight: 600, color: va.ink, minWidth: 0 }}>{text}</Box>
        </Box>
      </Snackbar>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
