import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { AuthenticatedUser, ChatMessageStatus, MyFeedback } from "../../api/types";
import { App } from "../../app/App";
import { ToastProvider } from "../../components/feedback/ToastProvider";
import { AuthProvider } from "../auth/AuthProvider";
import { RunningAnswersProvider, RunningAnswersStore } from "./runningAnswers";

// BR-17 on the chat page and around it, against a fake fetch that plays the backend's part.
const CREATED = "2026-11-29T08:00:00Z";
const QUESTION = "Một năm được nghỉ phép bao nhiêu ngày?";
const ANSWER = "Nhân viên được nghỉ 12 ngày phép năm.";
const EXCERPT = "Điều 7. Người lao động được nghỉ 12 ngày phép năm, hưởng nguyên lương.";
const EVIDENCE = "12 ngày";
const VERIFIED = "Đã xác minh nguồn"; // one per ANSWERED answer card

const users: Record<"admin" | "staff", AuthenticatedUser> = {
  admin: { id: "admin-1", email: "admin@example.test", full_name: "Quản trị", role: "ADMIN", department_id: null, department_name: null, is_active: true },
  staff: { id: "staff-1", email: "staff@example.test", full_name: "Nhân viên", role: "STAFF", department_id: "dept-1", department_name: "Kinh doanh", is_active: true },
};

const citation = {
  document_id: "d1",
  document_title: "Sổ tay nhân sự",
  chunk_id: "c1",
  page_number: 3,
  excerpt: EXCERPT,
  // Code points; all of EXCERPT is in the BMP, so the UTF-16 index is the same.
  evidence_spans: [{ start: EXCERPT.indexOf(EVIDENCE), end: EXCERPT.indexOf(EVIDENCE) + EVIDENCE.length }],
  relevance_score: null,
  citation_order: 1,
};
const segments = [{ kind: "verified", text: ANSWER, citation_ids: [1], break_after: "none" }];
const completedPayload = {
  message_id: "a1",
  session_id: "s1",
  content: `${ANSWER} [1]`,
  citations: [citation],
  grounding_status: "ANSWERED",
  retrieved_chunk_count: 1,
  segments,
};

function session(id: string, title: string) {
  return { id, title, is_archived: false, message_count: 2, created_at: CREATED, updated_at: CREATED };
}

function pair(status: ChatMessageStatus | null, errorCode: string | null = null) {
  if (status === null) {
    return [];
  }
  const done = status === "COMPLETED";
  return [
    { id: "u1", role: "USER", content: QUESTION, response_time_ms: null, citations: [], created_at: CREATED, grounding_status: null, status, error_code: null },
    {
      id: "a1",
      role: "ASSISTANT",
      content: done ? `${ANSWER} [1]` : "",
      response_time_ms: done ? 4210 : null,
      citations: done ? [citation] : [],
      segments: done ? segments : null,
      created_at: CREATED,
      grounding_status: done ? "ANSWERED" : null,
      status,
      error_code: errorCode,
    },
  ];
}

function detail(id: string, messages: unknown[]) {
  return { data: { ...session(id, "Phép năm"), messages, message_pagination: { page: 1, page_size: 100, total: messages.length, total_pages: 1 } }, meta: null };
}

const running = (messageId = "a1", sessionId = "s1") => ({
  data: [{ message_id: messageId, session_id: sessionId, status: "STREAMING", created_at: CREATED }],
  meta: null,
});
const noneRunning = { data: [], meta: null };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

function list(data: unknown[]) {
  return { data, meta: { page: 1, page_size: 50, total: data.length, total_pages: data.length ? 1 : 0 } };
}

function frame(name: string, data: unknown, id?: string) {
  return `event: ${name}\n${id ? `id: ${id}\n` : ""}data: ${JSON.stringify(data)}\n\n`;
}

function sse(frames: string[]) {
  return new Response(frames.join(""), { headers: { "Content-Type": "text/event-stream" } });
}

/** An SSE response the test writes to; aborting the request errors it, as a browser does. */
function liveStream(signal: AbortSignal | null | undefined) {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  signal?.addEventListener("abort", () => controller.error(new DOMException("Aborted", "AbortError")));
  return {
    response: new Response(body, { headers: { "Content-Type": "text/event-stream" } }),
    send: (name: string, data: unknown, id?: string) => controller.enqueue(new TextEncoder().encode(frame(name, data, id))),
    close: () => controller.close(),
    signal,
  };
}

const startedFrame = frame(
  "stream.started",
  { request_id: "r1", session_id: "s1", strategy: "buffer_after_validation", message_id: "a1", user_message_id: "u1" },
  "1-0",
);
const answerFrames = [
  frame("message.delta", { sequence: 1, content: `${ANSWER} [1]` }, "1-2"),
  frame("citations.ready", { citations: [citation] }, "1-3"),
  frame("status", { message_id: "a1", status: "COMPLETED" }, "1-4"),
  frame("message.completed", completedPayload, "1-5"),
];

type Route = (path: string, init: RequestInit | undefined, token: string | null) => Response | undefined | Promise<Response | undefined>;

function setup({ path, as, route, store = new RunningAnswersStore() }: { path: string; as: "admin" | "staff"; route: Route; store?: RunningAnswersStore }) {
  sessionStorage.setItem("enterprise_ai_access_token", `${as}-access`);
  sessionStorage.setItem("enterprise_ai_refresh_token", `${as}-refresh`);
  const calls: { path: string; init?: RequestInit }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url, "http://localhost");
      calls.push({ path: `${url.pathname}${url.search}`, init });
      const token = new Headers(init?.headers).get("Authorization")?.replace("Bearer ", "") ?? null;
      const routed = await route(url.pathname, init, token);
      if (routed) return routed;
      if (url.pathname === "/api/v1/auth/me") return json({ data: token?.startsWith("admin") ? users.admin : users.staff, meta: null });
      if (url.pathname === "/api/v1/auth/login") {
        const who = String(JSON.parse(String(init?.body)).email).startsWith("admin") ? "admin" : "staff";
        return json({ data: { access_token: `${who}-access`, refresh_token: `${who}-refresh`, token_type: "bearer", expires_in: 900, user: users[who] }, meta: null });
      }
      if (url.pathname === "/api/v1/auth/logout") return new Response(null, { status: 204 });
      if (url.pathname.startsWith("/health")) return json({ status: "ready", checks: {} });
      if (url.pathname === "/api/v1/documents") return json(list([]));
      return json({ error: { code: "RESOURCE_NOT_FOUND", message: "Not found.", details: null, request_id: "req-test" } }, 404);
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RunningAnswersProvider store={store}>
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
  return { user: userEvent.setup(), calls, store };
}

const headersOf = (init?: RequestInit) => (init?.headers ?? {}) as Record<string, string>;

async function ask(user: ReturnType<typeof userEvent.setup>, question = QUESTION) {
  await user.type(await screen.findByRole("textbox", { name: "Câu hỏi" }), question);
  await user.click(screen.getByRole("button", { name: "Gửi câu hỏi" }));
}

beforeAll(() => {
  // jsdom has no element scrolling; the chat column scrolls to its newest message.
  if (!Element.prototype.scrollTo) {
    Element.prototype.scrollTo = () => {};
  }
  Element.prototype.scrollIntoView ??= () => {};
  window.matchMedia ??= () => ({ matches: false }) as MediaQueryList;
});

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("BR-17 resume", () => {
  it("a reload finds the running answer, resumes its events and shows it once while the history catches up", async () => {
    let releaseHistory!: () => void;
    const historyGate = new Promise<void>((resolve) => (releaseHistory = resolve));
    let historyCalls = 0;
    let activeCalls = 0;
    const { user, calls } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: async (path) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(activeCalls++ === 0 ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") {
          if (historyCalls++ === 0) return json(detail("s1", pair("STREAMING")));
          await historyGate; // the refetch after the answer is held back
          return json(detail("s1", pair("COMPLETED")));
        }
        if (path === "/api/v1/chat/messages/a1/events") {
          return sse([startedFrame, frame("status", { message_id: "a1", status: "STREAMING" }, "1-1"), ...answerFrames]);
        }
        return undefined;
      },
    });

    expect(await screen.findByText(QUESTION)).toBeInTheDocument();
    expect(await screen.findByText(VERIFIED)).toBeInTheDocument();
    // While the history still says STREAMING, the streamed answer stands in its place: once.
    expect(screen.getAllByText(VERIFIED)).toHaveLength(1);
    expect(screen.queryByText("Đang tìm trong tài liệu…")).not.toBeInTheDocument();
    expect(historyCalls).toBeGreaterThan(1);
    const events = calls.find((call) => call.path === "/api/v1/chat/messages/a1/events");
    expect(Object.keys(headersOf(events?.init))).not.toContain("Last-Event-ID"); // nothing kept across a reload

    // The resumed citation highlights the same code points as the API's evidence_spans.
    await user.click(screen.getByRole("button", { name: "Mở trích dẫn 1" }));
    expect(document.querySelector("#citation-1 .citation-evidence")?.textContent).toBe(EVIDENCE);

    releaseHistory();
    await waitFor(() => expect(document.querySelector("article.fade-up")).toBeNull()); // the history's card, not the stream's
    expect(screen.getAllByText(VERIFIED)).toHaveLength(1);
    expect(document.querySelector("#citation-1 .citation-evidence")?.textContent).toBe(EVIDENCE);
  });

  it("leaving the chat page stops reading only; back on it, the events go on after the last id", async () => {
    let phase: "idle" | "running" | "done" = "idle";
    let post: ReturnType<typeof liveStream> | null = null;
    const { user, calls, store } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(phase === "running" ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") {
          return json(detail("s1", pair(phase === "idle" ? null : phase === "running" ? "PENDING" : "COMPLETED")));
        }
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          phase = "running";
          post = liveStream(init?.signal);
          post.send("stream.started", { request_id: "r1", session_id: "s1", strategy: "buffer_after_validation", message_id: "a1", user_message_id: "u1" }, "1-0");
          post.send("status", { message_id: "a1", status: "PENDING" }, "1-1");
          return post.response;
        }
        if (path === "/api/v1/chat/messages/a1/events") {
          phase = "done";
          return sse(answerFrames);
        }
        return undefined;
      },
    });

    await ask(user);
    await waitFor(() => expect(store.get("a1")?.lastEventId).toBe("1-1"));
    expect(await screen.findByText("Đang tìm trong tài liệu…")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Tài liệu" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Tài liệu" })).toBeInTheDocument();
    expect(post!.signal?.aborted).toBe(true);
    expect(calls.some((call) => call.path.endsWith("/cancel"))).toBe(false);
    expect(store.get("a1")).toMatchObject({ sessionId: "s1", status: "PENDING" });

    await user.click(screen.getByRole("link", { name: "Trò chuyện" }));
    expect(await screen.findByText(VERIFIED)).toBeInTheDocument();
    const events = calls.find((call) => call.path === "/api/v1/chat/messages/a1/events");
    expect(headersOf(events?.init)["Last-Event-ID"]).toBe("1-1");
    await waitFor(() => expect(store.get("a1")).toBeNull());
    expect(screen.getAllByText(VERIFIED)).toHaveLength(1);
    expect(screen.getAllByText(QUESTION)).toHaveLength(1);
  });
});

describe("BR-17 signals off the chat page", () => {
  // A session past 100 messages: the first page of its history does not hold the answer.
  const olderMessages = Array.from({ length: 100 }, (_, index) => ({
    id: `old-${index}`,
    role: "USER",
    content: `Tin cũ ${index}`,
    response_time_ms: null,
    citations: [],
    created_at: CREATED,
    grounding_status: null,
    status: "COMPLETED",
    error_code: null,
  }));
  const snapshotFrame = (status: ChatMessageStatus, code: string | null) =>
    frame("snapshot", { session_id: "s1", message: pair(status, code)[1] }, "1-9");

  it.each([
    {
      how: "COMPLETED (its events end with message.completed)",
      history: pair("COMPLETED"),
      events: [startedFrame, ...answerFrames],
      title: "Đã có câu trả lời",
      reason: null,
    },
    {
      how: "COMPLETED in a session past 100 messages (snapshot)",
      history: olderMessages,
      events: [snapshotFrame("COMPLETED", null)],
      title: "Đã có câu trả lời",
      reason: null,
    },
    {
      how: "FAILED in a session past 100 messages (snapshot), not reported as done",
      history: olderMessages,
      events: [snapshotFrame("FAILED", "CHAT_GENERATION_TIMEOUT")],
      title: "Không nhận được câu trả lời",
      reason: "Câu trả lời mất quá nhiều thời gian nên đã dừng. Hãy hỏi lại.",
    },
    {
      how: "FAILED (its events end with stream.error)",
      history: pair("FAILED", "CHAT_GENERATION_INTERRUPTED"),
      events: [startedFrame, frame("status", { message_id: "a1", status: "FAILED", error_code: "CHAT_GENERATION_INTERRUPTED" }, "1-1"), frame("stream.error", { code: "CHAT_GENERATION_INTERRUPTED", message: "Interrupted.", retryable: true }, "1-2")],
      title: "Không nhận được câu trả lời",
      reason: "Câu trả lời bị gián đoạn trên máy chủ. Hãy hỏi lại.",
    },
  ])("an answer ending $how away from its session gives a toast whose button opens that session", async ({ history, events, title, reason }) => {
    let activeCalls = 0;
    const { user, calls } = setup({
      path: "/documents",
      as: "staff",
      route: (path) => {
        // The newest session is another one, so the button has to pick s1.
        if (path === "/api/v1/chat/sessions") return json(list([session("s0", "Khác"), session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(activeCalls++ === 0 ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", history));
        if (path === "/api/v1/chat/sessions/s0") return json(detail("s0", []));
        if (path === "/api/v1/chat/messages/a1/events") return sse(events);
        return undefined;
      },
    });

    expect(await screen.findByRole("heading", { level: 1, name: "Tài liệu" })).toBeInTheDocument();
    await waitFor(() => expect(activeCalls).toBe(1));
    await user.click(screen.getByRole("link", { name: "Hồ sơ" })); // a page change looks at /chat/active again

    expect(await screen.findByText(title)).toBeInTheDocument();
    if (reason) {
      expect(screen.getByText(reason)).toBeInTheDocument();
    }
    expect(screen.queryAllByText(/^(Đã có câu trả lời|Không nhận được câu trả lời)$/)).toHaveLength(1);
    expect(calls.some((call) => call.path === "/api/v1/chat/messages/a1/events")).toBe(true);
    await user.click(screen.getByRole("button", { name: "Mở cuộc trò chuyện" }));
    expect(await screen.findByRole("button", { name: /Phép năm/, current: true })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mở cuộc trò chuyện" })).not.toBeInTheDocument();
  });

  it("no toast while the answer's session is on screen: the page shows it", async () => {
    let activeCalls = 0;
    setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(activeCalls++ === 0 ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", pair("COMPLETED")));
        if (path === "/api/v1/chat/messages/a1/events") return sse([startedFrame, ...answerFrames]);
        return undefined;
      },
    });

    expect(await screen.findByText(VERIFIED)).toBeInTheDocument();
    await waitFor(() => expect(activeCalls).toBeGreaterThan(1));
    expect(screen.queryByText("Đã có câu trả lời")).not.toBeInTheDocument();
  });
});

describe("BR-17 session boundary", () => {
  it("logout closes the readers and forgets the running answer; the next user sees no badge, toast or content", async () => {
    const MARK = "QUẢN-TRỊ-MẬT";
    let post: ReturnType<typeof liveStream> | null = null;
    let adminRunning = false;
    const { user, store } = setup({
      path: "/chat?session=s-admin",
      as: "admin",
      route: (path, init, token) => {
        if (token?.startsWith("staff")) {
          if (path === "/api/v1/chat/sessions") return json(list([]));
          if (path === "/api/v1/chat/active") return json(noneRunning);
          return undefined;
        }
        if (path === "/api/v1/chat/sessions") return json(list([session("s-admin", `Lương ${MARK}`)]));
        if (path === "/api/v1/chat/active") return json(adminRunning ? running("a1", "s-admin") : noneRunning);
        if (path === "/api/v1/chat/sessions/s-admin") return json(detail("s-admin", adminRunning ? pair("PENDING") : []));
        if (path === "/api/v1/chat/sessions/s-admin/messages/stream") {
          adminRunning = true;
          post = liveStream(init?.signal);
          post.send("stream.started", { request_id: "r1", session_id: "s-admin", strategy: "buffer_after_validation", message_id: "a1", user_message_id: "u1" }, "1-0");
          return post.response;
        }
        return undefined;
      },
    });

    await ask(user, `Bảng lương ${MARK}?`);
    expect(await screen.findByText("Đang trả lời…")).toBeInTheDocument();
    expect(store.get("a1")).not.toBeNull();

    await user.click(screen.getByRole("button", { name: "Đăng xuất" }));
    expect(await screen.findByRole("button", { name: "Đăng nhập" })).toBeInTheDocument();
    expect(store.list()).toEqual([]);
    expect(post!.signal?.aborted).toBe(true);

    await user.type(screen.getByLabelText("Email"), users.staff.email);
    await user.type(screen.getByLabelText("Mật khẩu"), "mat-khau-thu");
    await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
    expect(await screen.findByText("Chưa có cuộc trò chuyện nào.")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Tài liệu" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Tài liệu" })).toBeInTheDocument();
    expect(screen.queryByText("Đang trả lời…")).not.toBeInTheDocument();
    expect(screen.queryByText("Đã có câu trả lời")).not.toBeInTheDocument();
    expect(document.body.textContent).not.toContain(MARK);
  });
});

describe("BR-17 composer", () => {
  it("a user's very first question, which creates the session, keeps its bubble and the waiting line", async () => {
    let created = false;
    const { user } = setup({
      path: "/chat",
      as: "staff",
      route: async (path, init) => {
        if (path === "/api/v1/chat/sessions" && init?.method === "POST") {
          created = true;
          return json({ data: session("s1", "Phép năm"), meta: null }, 201);
        }
        if (path === "/api/v1/chat/sessions" && created) {
          // As on a network, the list refetch after the creation lets the page render the new session first.
          await new Promise((resolve) => setTimeout(resolve, 50));
          return json(list([session("s1", "Phép năm")]));
        }
        if (path === "/api/v1/chat/sessions") return json(list([]));
        if (path === "/api/v1/chat/active") return json(noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", [])); // the history has not caught up
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          const post = liveStream(init?.signal);
          post.send("stream.started", { request_id: "r1", session_id: "s1", provider: "ollama", model: "test-model:4b", strategy: "buffer_after_validation", message_id: "a1", user_message_id: "u1" }, "1-0");
          return post.response;
        }
        return undefined;
      },
    });

    expect(await screen.findByText("Chưa có cuộc trò chuyện nào.")).toBeInTheDocument();
    await ask(user);
    await waitFor(() => expect(screen.getByRole("button", { name: "Dừng" })).toBeEnabled());
    expect(screen.getByText(QUESTION, { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("Đang tìm trong tài liệu…")).toBeInTheDocument();
    expect(screen.queryByText(/test-model/)).not.toBeInTheDocument(); // which model answers is not the user's concern
  });

  it("409 CHAT_GENERATION_IN_PROGRESS gives the question back and says why, and Send stays locked", async () => {
    let refused = false;
    setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm"), session("s2", "Câu khác")]));
        // Another tab asked first: /chat/active lists its answer once the UI looks again.
        if (path === "/api/v1/chat/active") return json(refused ? running("a9", "s2") : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", []));
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          refused = true;
          return json(
            { error: { code: "CHAT_GENERATION_IN_PROGRESS", message: "Another answer is still being generated; wait for it or cancel it.", details: null, request_id: null } },
            409,
          );
        }
        return undefined;
      },
    });
    const user = userEvent.setup();

    await ask(user);
    expect(await screen.findByText("Chưa gửi được câu hỏi")).toBeInTheDocument();
    expect(screen.getByText("Câu hỏi trước vẫn đang được trả lời. Chờ câu đó xong hoặc bấm Dừng, rồi gửi lại.")).toBeInTheDocument();
    expect(screen.queryByText("Đã xảy ra lỗi không mong muốn.")).not.toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Câu hỏi" })).toHaveValue(QUESTION);
    expect(screen.queryByText(QUESTION, { selector: "p" })).not.toBeInTheDocument(); // no question bubble: nothing was stored
    expect(await screen.findByText(/Một câu ở cuộc trò chuyện khác đang được trả lời/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Gửi câu hỏi" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "Câu hỏi" })).toBeEnabled();
  });

  it("Dừng calls the cancel endpoint without aborting; the answer ends cancelled once and a new question can go", async () => {
    let phase: "idle" | "running" | "cancelled" = "idle";
    let post: ReturnType<typeof liveStream> | null = null;
    let abortedAtCancel: boolean | undefined;
    const { user, calls } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(phase === "running" ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", pair(phase === "idle" ? null : phase === "running" ? "STREAMING" : "CANCELLED")));
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          phase = "running";
          post = liveStream(init?.signal);
          post.send("stream.started", { request_id: "r1", session_id: "s1", strategy: "buffer_after_validation", message_id: "a1", user_message_id: "u1" }, "1-0");
          post.send("status", { message_id: "a1", status: "STREAMING" }, "1-1");
          return post.response;
        }
        if (path === "/api/v1/chat/messages/a1/cancel" && init?.method === "POST") {
          abortedAtCancel = post?.signal?.aborted;
          phase = "cancelled";
          post?.send("status", { message_id: "a1", status: "CANCELLED" }, "1-2");
          post?.send("stream.cancelled", { code: "CHAT_GENERATION_CANCELLED", message: "Cancelled.", retryable: false }, "1-3");
          post?.close();
          return json({ data: { message_id: "a1", session_id: "s1", status: "CANCELLED", error_code: null }, meta: null });
        }
        return undefined;
      },
    });

    await ask(user);
    expect(await screen.findByText("Đang tìm trong tài liệu…")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Dừng" })).toBeEnabled());
    await user.click(screen.getByRole("button", { name: "Dừng" }));

    expect(await screen.findByText("Đã dừng câu trả lời trước khi hoàn tất.")).toBeInTheDocument();
    expect(abortedAtCancel).toBe(false);
    expect(calls.filter((call) => call.path === "/api/v1/chat/messages/a1/cancel")).toHaveLength(1);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Dừng" })).not.toBeInTheDocument());
    expect(screen.getAllByText("Đã dừng câu trả lời trước khi hoàn tất.")).toHaveLength(1);

    await user.type(screen.getByRole("textbox", { name: "Câu hỏi" }), "Câu mới?");
    expect(screen.getByRole("button", { name: "Gửi câu hỏi" })).toBeEnabled();
  });

  it("Dừng works while the question is still being sent: the cancel goes out once the answer has an id", async () => {
    let phase: "idle" | "sending" | "running" | "cancelled" = "idle";
    let post: ReturnType<typeof liveStream> | null = null;
    const { user, calls } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(phase === "running" ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", pair(phase === "running" ? "PENDING" : phase === "cancelled" ? "CANCELLED" : null)));
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          phase = "sending";
          post = liveStream(init?.signal); // no stream.started yet
          return post.response;
        }
        if (path === "/api/v1/chat/messages/a1/cancel" && init?.method === "POST") {
          phase = "cancelled";
          post?.send("stream.cancelled", { code: "CHAT_GENERATION_CANCELLED", message: "Cancelled.", retryable: false }, "1-3");
          post?.close();
          return json({ data: { message_id: "a1", session_id: "s1", status: "CANCELLED", error_code: null }, meta: null });
        }
        return undefined;
      },
    });
    const cancels = () => calls.filter((call) => call.path.endsWith("/cancel"));

    await ask(user);
    const stop = await screen.findByRole("button", { name: "Dừng" });
    expect(stop).toBeEnabled();
    await user.click(stop);
    expect(screen.getByRole("button", { name: "Đang dừng…" })).toBeDisabled();
    expect(cancels()).toHaveLength(0);

    phase = "running"; // stored: /chat/active knows the id before any event reaches this tab
    expect(await screen.findByText("Đã dừng câu trả lời trước khi hoàn tất.", {}, { timeout: 4_000 })).toBeInTheDocument();
    expect(cancels()).toHaveLength(1);
    await waitFor(() => expect(screen.queryByRole("button", { name: /Dừng|Đang dừng/ })).not.toBeInTheDocument());
  });

  it("a stop asked for one question never reaches the next one", async () => {
    let posts = 0;
    let post: ReturnType<typeof liveStream> | null = null;
    const { user, calls } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", []));
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          posts += 1;
          post = liveStream(init?.signal);
          return post.response;
        }
        return undefined;
      },
    });

    await ask(user);
    await user.click(await screen.findByRole("button", { name: "Dừng" }));
    post!.send("stream.error", { code: "LLM_UNAVAILABLE", message: "x", retryable: true }); // failed before it had an id
    post!.close();
    await waitFor(() => expect(screen.queryByRole("button", { name: /Dừng|Đang dừng/ })).not.toBeInTheDocument());

    await ask(user, "Câu hai?");
    await waitFor(() => expect(posts).toBe(2));
    post!.send("stream.started", { request_id: "r2", session_id: "s1", strategy: "buffer_after_validation", message_id: "a2", user_message_id: "u2" }, "1-0");
    expect(await screen.findByRole("button", { name: "Dừng" })).toBeEnabled();
    expect(calls.filter((call) => call.path.endsWith("/cancel"))).toHaveLength(0);
  });
});

describe("answer feedback", () => {
  const open = (feedback: () => Response, saved: MyFeedback | null = null) => {
    const bodies: unknown[] = [];
    const [question, answer] = pair("COMPLETED");
    const messages = [question, { ...answer, my_feedback: saved }];
    const page = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", messages));
        if (path === "/api/v1/messages/a1/feedback" && init?.method === "PUT") {
          bodies.push(JSON.parse(String(init.body)));
          return feedback();
        }
        return undefined;
      },
    });
    return { ...page, bodies };
  };

  it("sends the rating, then the note with it; the choice outlives a visit to another page", async () => {
    const { user, bodies } = open(() => json({ data: { id: "f1" }, meta: null }));

    await user.click(await screen.findByRole("button", { name: "Câu trả lời chưa đúng" }));
    expect(await screen.findByText("Đã lưu đánh giá")).toBeInTheDocument();
    await user.type(screen.getByRole("textbox", { name: /Chưa đúng ở đâu\?/ }), "Sai số ngày");
    await user.click(screen.getByRole("button", { name: "Gửi góp ý" }));
    expect(await screen.findByText("Đã gửi góp ý")).toBeInTheDocument();
    expect(bodies).toEqual([{ rating: "NOT_HELPFUL" }, { rating: "NOT_HELPFUL", reason: "Sai số ngày" }]);

    await user.click(screen.getByRole("link", { name: "Hồ sơ" }));
    await user.click(await screen.findByRole("link", { name: "Trò chuyện" }));
    expect(await screen.findByRole("button", { name: "Câu trả lời chưa đúng" })).toHaveAttribute("aria-pressed", "true");

    // Another rating drops the note sent in this tab too (BR-18), so "Chưa đúng" opens empty after it.
    const noteBox = () => screen.queryByRole("textbox", { name: /Chưa đúng ở đâu\?/ });
    await user.click(screen.getByRole("button", { name: "Câu trả lời hữu ích" }));
    await user.click(screen.getByRole("button", { name: "Câu trả lời chưa đúng" }));
    await user.click(screen.getByRole("button", { name: "Bỏ qua" }));
    await user.click(screen.getByRole("button", { name: "Câu trả lời chưa đúng" }));
    expect(noteBox()).toHaveValue("");
  });

  it("takes the choice back when it could not be saved", async () => {
    const { user } = open(() => json({ error: { code: "INTERNAL_ERROR", message: "x" } }, 500));

    await user.click(await screen.findByRole("button", { name: "Câu trả lời hữu ích" }));
    expect(await screen.findByText("Lưu đánh giá thất bại")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Câu trả lời hữu ích" })).toHaveAttribute("aria-pressed", "false");
  });

  // BR-18: the history returns the viewer's own rating and note.
  it("shows the saved rating and note after a reload, and keeps the note as the server does", async () => {
    const { user, bodies } = open(() => json({ data: { id: "f1" }, meta: null }), { rating: "NOT_HELPFUL", reason: "Sai số ngày" });
    const notHelpful = await screen.findByRole("button", { name: "Câu trả lời chưa đúng" });
    const noteBox = () => screen.queryByRole("textbox", { name: /Chưa đúng ở đâu\?/ });
    expect(notHelpful).toHaveAttribute("aria-pressed", "true");

    await user.click(notHelpful); // the same rating: nothing to send, the saved note to edit
    expect(noteBox()).toHaveValue("Sai số ngày");
    await user.click(screen.getByRole("button", { name: "Bỏ qua" }));

    await user.click(screen.getByRole("button", { name: "Câu trả lời hữu ích" })); // another rating drops it
    expect(await screen.findByText("Đã lưu đánh giá")).toBeInTheDocument();
    await user.click(notHelpful);
    expect(noteBox()).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "Bỏ qua" }));
    await user.click(notHelpful); // still none: the page forgot the note when the server did
    expect(noteBox()).toHaveValue("");
    await waitFor(() => expect(bodies).toEqual([{ rating: "HELPFUL" }, { rating: "NOT_HELPFUL" }]));
  });

  it("goes back to the saved rating when a new one could not be saved", async () => {
    const { user } = open(() => json({ error: { code: "INTERNAL_ERROR", message: "x" } }, 500), { rating: "HELPFUL", reason: null });
    const helpful = await screen.findByRole("button", { name: "Câu trả lời hữu ích" });
    expect(helpful).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: "Câu trả lời chưa đúng" }));
    expect(await screen.findByText("Lưu đánh giá thất bại")).toBeInTheDocument();
    expect(helpful).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Câu trả lời chưa đúng" })).toHaveAttribute("aria-pressed", "false");
  });

  it("hints at missing diacritics from the question before the refusal", async () => {
    const refused = pair("COMPLETED");
    refused[0].content = "mot nam duoc nghi phep bao nhieu ngay";
    Object.assign(refused[1], { grounding_status: "NO_ANSWER", citations: [], segments: null, content: "Không tìm thấy đủ thông tin." });
    const { calls } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Phép năm")]));
        if (path === "/api/v1/chat/active") return json(noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", refused));
        return undefined;
      },
    });

    expect(await screen.findByText(/Câu hỏi có vẻ chưa gõ dấu/)).toBeInTheDocument();
    expect(calls.filter((call) => call.init?.method && call.init.method !== "GET")).toHaveLength(0); // nothing is sent for it
  });
});

// T10, with invented documents and headings: the options under a refusal on the chat page.
describe("T10 suggestions", () => {
  const GIA_HAN = { label: "Gia hạn thẻ", document_title: "Nội quy thư viện", question: "Thẻ thư viện: Gia hạn thẻ" };
  const CAP_LAI = { label: "Cấp lại thẻ", document_title: "Hướng dẫn bạn đọc", question: "Thẻ thư viện: Cấp lại thẻ" };
  const MUON_SACH = { label: "Mượn sách", document_title: "Quy chế mượn", question: "Thẻ thư viện: Mượn sách" };
  const refusal = (suggestions: unknown) => ({
    ...pair("COMPLETED")[1],
    content: "Không tìm thấy đủ thông tin.",
    citations: [],
    segments: null,
    grounding_status: "NO_ANSWER",
    suggestions,
  });
  const named = (option: typeof GIA_HAN) => `${option.label} · ${option.document_title}`;
  const offered = () =>
    within(screen.getByRole("region", { name: "Bạn có muốn hỏi về một trong các mục này không?" }))
      .getAllByRole("button")
      .map((button) => button.textContent);

  it("a pressed option is asked like a typed question: in the chat, sent as its question; the draft stays", async () => {
    let body: unknown;
    const { user } = setup({
      path: "/chat?session=s1",
      as: "staff",
      route: (path, init) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Thẻ thư viện")]));
        if (path === "/api/v1/chat/active") return json(noneRunning);
        if (path === "/api/v1/chat/sessions/s1") return json(detail("s1", [pair("COMPLETED")[0], refusal([GIA_HAN, CAP_LAI])]));
        if (path === "/api/v1/chat/sessions/s1/messages/stream") {
          body = JSON.parse(String(init?.body));
          const post = liveStream(init?.signal);
          post.send("stream.started", { request_id: "r2", session_id: "s1", strategy: "buffer_after_validation", message_id: "a2", user_message_id: "u2" }, "2-0");
          return post.response;
        }
        return undefined;
      },
    });

    const composer = await screen.findByRole("textbox", { name: "Câu hỏi" });
    await user.type(composer, "Câu đang gõ dở");
    (await screen.findByRole("button", { name: named(CAP_LAI) })).focus();
    await user.keyboard("{Enter}");

    expect(await screen.findByText(CAP_LAI.question, { selector: "p" })).toBeInTheDocument();
    await waitFor(() => expect(body).toEqual({ content: CAP_LAI.question }));
    expect(composer).toHaveValue("Câu đang gõ dở");
    expect(composer).toHaveFocus(); // the pressed button is disabled now; the keyboard goes on from here
    expect(screen.getByRole("button", { name: named(GIA_HAN) })).toBeDisabled(); // one answer at a time
  });

  it("follows the newest data: the snapshot's options, then none once the history drops one below two", async () => {
    let releaseHistory!: () => void;
    const historyGate = new Promise<void>((resolve) => (releaseHistory = resolve));
    let historyCalls = 0;
    let activeCalls = 0;
    setup({
      path: "/chat?session=s1",
      as: "staff",
      route: async (path) => {
        if (path === "/api/v1/chat/sessions") return json(list([session("s1", "Thẻ thư viện")]));
        if (path === "/api/v1/chat/active") return json(activeCalls++ === 0 ? running() : noneRunning);
        if (path === "/api/v1/chat/sessions/s1") {
          if (historyCalls++ === 0) return json(detail("s1", pair("STREAMING")));
          await historyGate;
          // The reader lost one of the documents: one option is left, so the server sends none.
          return json(detail("s1", [pair("COMPLETED")[0], refusal(null)]));
        }
        if (path === "/api/v1/chat/messages/a1/events") {
          // The events expired; the snapshot already left out an option whose document is gone.
          return sse([frame("snapshot", { session_id: "s1", message: refusal([GIA_HAN, MUON_SACH]) }, "1-9")]);
        }
        return undefined;
      },
    });

    await screen.findByRole("button", { name: named(MUON_SACH) });
    expect(offered()).toEqual([named(GIA_HAN), named(MUON_SACH)]);
    expect(screen.queryByText("Thử hỏi lại")).not.toBeInTheDocument();

    releaseHistory();
    expect(await screen.findByText("Thử hỏi lại")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /Bạn có muốn hỏi/ })).not.toBeInTheDocument();
  });
});
