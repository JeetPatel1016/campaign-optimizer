import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { CMProvider, useCM } from "../cm";
import { CMPicker } from "./CMPicker";

const CMS = [
  { id: 1, name: "Avery" },
  { id: 2, name: "Jordan" },
  { id: 3, name: "Riley" },
];
const fetchMock = vi.fn(async () => Response.json(CMS));

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockClear();
});

function CurrentCm() {
  return <output aria-label="current CM">{useCM().cmId}</output>;
}

function renderPicker() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <CMProvider>
        <CMPicker />
        <CurrentCm />
      </CMProvider>
    </QueryClientProvider>,
  );
}

test("defaults to the first CM, and a choice is shared and remembered", async () => {
  renderPicker();
  expect(await screen.findByRole("button", { name: "Avery", pressed: true })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Jordan" }));
  expect(screen.getByRole("button", { name: "Jordan", pressed: true })).toBeInTheDocument();
  expect(screen.getByLabelText("current CM")).toHaveTextContent("2");
  expect(localStorage.getItem("campopt.cm")).toBe("2");
});

test("says so when the API is down", async () => {
  fetchMock.mockImplementationOnce(async () => new Response("", { status: 502 }));
  renderPicker();
  expect(await screen.findByText("Campaign managers unavailable")).toBeInTheDocument();
});
