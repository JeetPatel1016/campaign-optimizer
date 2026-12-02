// The current campaign manager: picked in the header, remembered in the browser.
import { createContext, useContext, useState, type ReactNode } from "react";

const STORAGE_KEY = "campopt.cm";

type CMState = { cmId: number | null; setCmId: (id: number) => void };

const CMContext = createContext<CMState | null>(null);

export function CMProvider({ children }: { children: ReactNode }) {
  const [cmId, setState] = useState<number | null>(() => {
    const value = localStorage.getItem(STORAGE_KEY);
    return value ? Number(value) : null;
  });

  function setCmId(id: number) {
    localStorage.setItem(STORAGE_KEY, String(id));
    setState(id);
  }

  return <CMContext.Provider value={{ cmId, setCmId }}>{children}</CMContext.Provider>;
}

export function useCM(): CMState {
  const state = useContext(CMContext);
  if (state === null) throw new Error("useCM must be used inside <CMProvider>");
  return state;
}
