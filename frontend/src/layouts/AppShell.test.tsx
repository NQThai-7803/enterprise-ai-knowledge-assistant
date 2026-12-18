import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { UserRole } from "../api/types";
import { App } from "../app/App";
import { ToastProvider } from "../components/feedback/ToastProvider";
import { AuthProvider } from "../features/auth/AuthProvider";
import { RunningAnswersProvider } from "../features/chat/runningAnswers";

const API_LOST = "Mất kết nối tới máy chủ. Hệ thống đang tự thử lại.";

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

/** Opens `path` signed in with `role`; `ready` answers GET /health/ready. */
function open(path: string, role: UserRole, ready: () => Response | Promise<Response> = () => json({ status: "ready", checks: {} })) {
  sessionStorage.setItem("enterprise_ai_access_token", "fake-access");
  sessionStorage.setItem("enterprise_ai_refresh_token", "fake-refresh");
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const { pathname } = new URL(String(input), "http://localhost");
      if (pathname === "/health/ready") return ready();
      if (pathname === "/health/live") return json({ status: "ok" });
      if (pathname === "/api/v1/auth/me") {
        return json({ data: { id: "u1", email: "u@example.test", full_name: "Trần An", role, department_id: null, department_name: null, is_active: true }, meta: null });
      }
      if (pathname === "/api/v1/chat/active") return json({ data: [], meta: null });
      if (pathname === "/api/v1/admin/system") return json({ error: { code: "INTERNAL_ERROR", message: "x" } }, 500);
      return json({ data: [], meta: { page: 1, page_size: 50, total: 0, total_pages: 0 } });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } })}>
      <RunningAnswersProvider>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter initialEntries={[path]}>
              <App />
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </RunningAnswersProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  Element.prototype.scrollTo ??= () => {};
});

afterEach(() => {
  onlineManager.setOnline(true);
  vi.useRealTimers();
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("system status is for an Admin only", () => {
  it.each(["STAFF", "MANAGER"] as const)("%s opening /system directly is refused", async (role) => {
    open("/system", role);
    expect(await screen.findByRole("heading", { name: "Bạn không có quyền xem trang này" })).toBeInTheDocument();
  });

  it("STAFF sees neither the menu item nor the API dot", async () => {
    open("/profile", "STAFF");
    expect(await screen.findByRole("link", { name: "Hồ sơ" })).toBeInTheDocument();
    await vi.waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([input]) => String(input).endsWith("/health/ready"))).toBe(true));
    expect(screen.queryByRole("link", { name: "Trạng thái hệ thống" })).not.toBeInTheDocument();
    expect(screen.queryByText(/API/)).not.toBeInTheDocument();
    expect(screen.queryByText(API_LOST)).not.toBeInTheDocument();
  });

  it("ADMIN keeps the menu item, the dot and the page", async () => {
    open("/system", "ADMIN");
    expect(await screen.findByRole("heading", { name: "Trạng thái hệ thống" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Trạng thái hệ thống" })).toBeInTheDocument();
    expect(await screen.findByText("API sẵn sàng")).toBeInTheDocument();
  });
});

describe("the API stops answering", () => {
  it("shows one notice, which goes once the API answers again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let down = true;
    open("/profile", "STAFF", () => {
      if (down) throw new TypeError("Failed to fetch");
      return json({ status: "ready", checks: {} });
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(API_LOST);

    down = false;
    await vi.advanceTimersByTimeAsync(5_000);
    await vi.waitFor(() => expect(screen.queryByText(API_LOST)).not.toBeInTheDocument());
  });

  it("notices it while the browser itself is offline", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    open("/profile", "STAFF", () => {
      if (!onlineManager.isOnline()) throw new TypeError("Failed to fetch");
      return json({ status: "ready", checks: {} });
    });
    expect(await screen.findByRole("link", { name: "Hồ sơ" })).toBeInTheDocument();
    onlineManager.setOnline(false);
    await vi.advanceTimersByTimeAsync(31_000);
    expect(await screen.findByRole("alert")).toHaveTextContent(API_LOST);
  });
});
