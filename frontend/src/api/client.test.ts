import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient, refreshAccessToken } from "./client";
import { ApiError } from "./errors";
import { clearStoredTokens, getStoredTokens, setStoredTokens } from "./tokenStore";

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

const newTokens = json({
  data: {
    access_token: "new-access",
    refresh_token: "new-refresh",
    token_type: "bearer",
    expires_in: 900,
    user: { id: "admin-1", email: "admin@example.test", full_name: "Admin", role: "ADMIN", department_id: null, department_name: null, is_active: true },
  },
  meta: null,
});

const refreshRefused = json(
  { error: { code: "REFRESH_TOKEN_INVALID", message: "Refresh token is invalid.", details: null, request_id: "req-1" } },
  401,
);

/** Holds POST /auth/refresh until the test answers it, so the session can change meanwhile. */
async function startHeldRefresh() {
  let answer!: (response: Response) => void;
  const fetchMock = vi.fn(() => new Promise<Response>((resolve) => (answer = resolve)));
  vi.stubGlobal("fetch", fetchMock);
  const refreshing = refreshAccessToken();
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  return { refreshing, answer: (response: Response) => answer(response) };
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("refreshAccessToken compare-and-set", () => {
  it("stores the new tokens when the session did not change", async () => {
    setStoredTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    const { refreshing, answer } = await startHeldRefresh();
    answer(newTokens.clone());

    expect(await refreshing).toBe(true);
    expect(getStoredTokens()).toEqual({ accessToken: "new-access", refreshToken: "new-refresh" });
  });

  it("drops tokens that arrive after a logout", async () => {
    setStoredTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    const { refreshing, answer } = await startHeldRefresh();
    clearStoredTokens(); // the logout, while the refresh runs
    answer(newTokens.clone());

    expect(await refreshing).toBe(false);
    expect(sessionStorage.length).toBe(0);
  });

  it("leaves a newer session alone when the old refresh fails", async () => {
    const expired = vi.fn();
    window.addEventListener("auth:expired", expired);
    setStoredTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    const { refreshing, answer } = await startHeldRefresh();
    setStoredTokens({ accessToken: "staff-access", refreshToken: "staff-refresh" }); // logout, then staff signs in
    answer(refreshRefused.clone());

    expect(await refreshing).toBe(false);
    expect(getStoredTokens()).toEqual({ accessToken: "staff-access", refreshToken: "staff-refresh" });
    expect(expired).not.toHaveBeenCalled();
    window.removeEventListener("auth:expired", expired);
  });

  it("still ends its own session when the refresh fails", async () => {
    const expired = vi.fn();
    window.addEventListener("auth:expired", expired);
    setStoredTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
    const { refreshing, answer } = await startHeldRefresh();
    answer(refreshRefused.clone());

    expect(await refreshing).toBe(false);
    expect(sessionStorage.length).toBe(0);
    expect(expired).toHaveBeenCalledTimes(1);
    window.removeEventListener("auth:expired", expired);
  });
});

describe("documents.download", () => {
  it("refreshes an expired token first: the viewer may have been open for a long time", async () => {
    const expired = `h.${btoa(JSON.stringify({ exp: 1 }))}.s`;
    setStoredTokens({ accessToken: expired, refreshToken: "old-refresh" });
    const sent: [string, string | null][] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init: RequestInit) => {
        sent.push([new URL(url).pathname, new Headers(init.headers).get("Authorization")]);
        return url.endsWith("/auth/refresh") ? newTokens.clone() : new Response("%PDF");
      }),
    );

    await apiClient.documents.download("doc-1");

    expect(sent.at(-1)).toEqual(["/api/v1/documents/doc-1/download", "Bearer new-access"]);
    expect(sent).toHaveLength(2);
  });
});

describe("documents.upload", () => {
  /** Plays the browser's part; the test answers each request through `sent`. */
  class FakeXhr {
    static sent: FakeXhr[] = [];
    upload: { onprogress?: (event: object) => void } = {};
    onload?: () => void;
    onerror?: () => void;
    onabort?: () => void;
    onloadend?: () => void;
    status = 0;
    responseText = "";
    responseHeaders = "";
    url = "";
    headers = new Headers();
    body: unknown;
    open(_method: string, url: string) {
      this.url = url;
    }
    setRequestHeader(name: string, value: string) {
      this.headers.set(name, value);
    }
    send(body: unknown) {
      this.body = body;
      FakeXhr.sent.push(this);
    }
    getAllResponseHeaders() {
      return this.responseHeaders;
    }
    abort() {
      this.onabort?.();
      this.onloadend?.();
    }
    progress(loaded: number, total: number) {
      this.upload.onprogress?.({ lengthComputable: true, loaded, total });
    }
    answer(status: number, body: string, headers = "") {
      Object.assign(this, { status, responseText: body, responseHeaders: headers });
      this.onload?.();
      this.onloadend?.();
    }
  }
  const file = new File(["pdf"], "a.pdf", { type: "application/pdf" });
  const start = (options: { onProgress?: (sent: number) => void; signal?: AbortSignal } = {}) =>
    apiClient.documents.upload({ file, title: "Quy định", access_scope: "PRIVATE", ...options });
  const request = async (index = 0) => {
    await vi.waitFor(() => expect(FakeXhr.sent.length).toBeGreaterThan(index));
    return FakeXhr.sent[index];
  };

  beforeEach(() => {
    FakeXhr.sent = [];
    vi.stubGlobal("XMLHttpRequest", FakeXhr);
    setStoredTokens({ accessToken: "old-access", refreshToken: "old-refresh" });
  });
  afterEach(() => vi.useRealTimers());

  it("posts the form signed in, reports progress and returns the document", async () => {
    const onProgress = vi.fn();
    const uploading = start({ onProgress });
    const xhr = await request();
    expect(xhr.url).toMatch(/\/api\/v1\/documents\/upload$/);
    expect(xhr.headers.has("Authorization")).toBe(true);
    expect(xhr.headers.has("Content-Type")).toBe(false); // the browser adds it, with the boundary
    expect((xhr.body as FormData).get("title")).toBe("Quy định");

    xhr.progress(1, 4);
    xhr.progress(4, 4);
    xhr.answer(202, JSON.stringify({ data: { id: "d1" }, meta: null }));
    expect((await uploading).data.id).toBe("d1");
    expect(onProgress.mock.calls).toEqual([[0.25], [1]]);
  });

  it("refreshes the session on a 401 and sends once more", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => newTokens.clone()));
    const uploading = start();
    (await request()).answer(401, JSON.stringify({ error: { code: "ACCESS_TOKEN_INVALID", message: "x" } }));
    (await request(1)).answer(202, JSON.stringify({ data: { id: "d1" }, meta: null }));

    expect((await uploading).data.id).toBe("d1");
    expect(FakeXhr.sent).toHaveLength(2);
  });

  it("reads errors as fetch does, a proxy's HTML 413 included", async () => {
    const limited = start();
    (await request()).answer(429, JSON.stringify({ error: { code: "RATE_LIMIT_EXCEEDED", message: "x" } }), "retry-after: 30\r\nx-request-id: r1\r\n");
    await expect(limited).rejects.toMatchObject({ status: 429, code: "RATE_LIMIT_EXCEEDED", retryAfterSeconds: 30 });

    const tooLarge = start();
    (await request(1)).answer(413, "<html>413 Request Entity Too Large</html>", "content-type: text/html\r\n");
    const error = await tooLarge.catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 413 });
  });

  it("stops when aborted, and gives up only when nothing moves for two minutes", async () => {
    const controller = new AbortController();
    const aborted = start({ signal: controller.signal });
    await request();
    controller.abort();
    await expect(aborted).rejects.toMatchObject({ name: "AbortError" });

    vi.useFakeTimers();
    const slow = start();
    const stalled = expect(slow).rejects.toBeInstanceOf(TypeError);
    const xhr = await request(1);
    await vi.advanceTimersByTimeAsync(119_000);
    xhr.progress(1, 4); // still moving: a slow line may take longer than two minutes in all
    await vi.advanceTimersByTimeAsync(119_000);
    xhr.progress(2, 4);
    const settled = vi.fn();
    void slow.catch(settled);
    await vi.advanceTimersByTimeAsync(119_000);
    expect(settled).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(2_000);
    await stalled;
  });
});
