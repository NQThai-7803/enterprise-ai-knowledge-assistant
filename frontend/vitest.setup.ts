import "@testing-library/jest-dom/vitest";

// jsdom has no matchMedia. Nothing matches: a wide screen (the chat page asks for widths below a breakpoint).
if (typeof window !== "undefined") {
  window.matchMedia ??= () =>
    ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }) as unknown as MediaQueryList;
}
