import "@testing-library/jest-dom/vitest";

// jsdom has no layout engine; charts measure their container with ResizeObserver.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

// nor media queries: render the wide (desktop) layout
window.matchMedia ??= (query: string) =>
  ({ matches: query.includes("min-width"), media: query, onchange: null, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false }) as MediaQueryList;
