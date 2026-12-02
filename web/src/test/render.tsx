// Render a page with the app's providers and a fake API: `routes` maps a path to its JSON.
import { ThemeProvider } from "@mui/material";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { vi } from "vitest";

import { CMProvider } from "../cm";
import { theme } from "../theme";

export function fakeApi(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(async (request: Request) => {
    const path = new URL(request.url).pathname;
    return path in routes ? Response.json(routes[path]) : new Response("not found", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export function renderAt(path: string, pattern: string, page: ReactNode) {
  localStorage.setItem("campopt.cm", "1");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider theme={theme}>
        <CMProvider>
          <MemoryRouter initialEntries={[path]}>
            <Routes>
              <Route path={pattern} element={page} />
            </Routes>
          </MemoryRouter>
        </CMProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}
