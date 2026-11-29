import { describe, expect, it, vi, afterEach } from "vitest";
import { parseStreamEvent, resumeChatEvents, SseParser, streamChatMessage } from "./sse";
import { setStoredTokens } from "./tokenStore";

describe("SseParser", () => {
  it("handles split chunks and parses event fields", () => {
    const parser = new SseParser();

    expect(parser.feed('event: message.delta\nid: evt-1\ndata: {"sequence":1,')).toEqual([]);
    const raw = parser.feed('"content":"Xin chao"}\n\n');

    expect(raw).toHaveLength(1);
    expect(raw[0]).toEqual({ event: "message.delta", id: "evt-1", data: '{"sequence":1,"content":"Xin chao"}' });
    expect(parseStreamEvent(raw[0])).toMatchObject({ event: "message.delta", data: { sequence: 1, content: "Xin chao" } });
  });

  it("handles multiple events in one chunk", () => {
    const parser = new SseParser();
    const raw = parser.feed([
      'event: stream.started',
      'data: {"request_id":"req-1","session_id":"s1","strategy":"buffer_after_validation"}',
      '',
      'event: message.delta',
      'data: {"sequence":1,"content":"Done"}',
      '',
      '',
    ].join("\n"));

    expect(raw.map((event) => event.event)).toEqual(["stream.started", "message.delta"]);
  });

  it("supports unicode and JSON newline escaping without raw SSE injection", () => {
    const parser = new SseParser();
    const raw = parser.feed('event: message.delta\ndata: {"sequence":1,"content":"Tieng Viet: xin chao\\nDong 2"}\n\n');
    const parsed = parseStreamEvent(raw[0]);

    expect(parsed).toMatchObject({ event: "message.delta", data: { content: "Tieng Viet: xin chao\nDong 2" } });
  });

  it("ignores comment heartbeat frames", () => {
    const parser = new SseParser();

    expect(parser.feed(': heartbeat\n\n')).toEqual([]);
  });

  it("flushes a final event without a trailing blank line", () => {
    const parser = new SseParser();

    expect(parser.feed('event: heartbeat\ndata: {}')).toEqual([]);
    expect(parser.finish()).toEqual([{ event: "heartbeat", data: "{}" }]);
  });

  it("skips unknown events with a debug line and rejects malformed JSON", () => {
    const debug = vi.spyOn(console, "debug").mockImplementation(() => undefined);
    expect(parseStreamEvent({ event: "provider.raw", data: "{}" })).toBeNull();
    expect(debug).toHaveBeenCalledWith('SSE: skipped unknown event "provider.raw"');
    debug.mockRestore();
    expect(() => parseStreamEvent({ event: "message.delta", data: "not json" })).toThrow("Malformed stream event JSON.");
  });
});

describe("streamChatMessage", () => {
  afterEach(() => {
    sessionStorage.clear();
    vi.unstubAllGlobals();
  });

  it("posts the stream request without putting tokens in the URL", async () => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('event: message.completed\ndata: {"message_id":"m1","session_id":"s1","content":"Final","citations":[],"grounding_status":"ANSWERED","retrieved_chunk_count":1}\n\n'));
        controller.close();
      },
    });
    const fetchMock = vi.fn(async () => new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } }));
    vi.stubGlobal("fetch", fetchMock);

    const events: string[] = [];
    await streamChatMessage({
      sessionId: "s1",
      content: "Question",
      signal: new AbortController().signal,
      onEvent: (event) => events.push(event.event),
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain("/chat/sessions/s1/messages/stream?include_status=true");
    expect(url).not.toContain("token=");
    expect(init.method).toBe("POST");
    expect((init.headers as Record<string, string>).Accept).toBe("text/event-stream");
    expect(events).toEqual(["message.completed"]);
  });


  it("refreshes an expired token before the streaming POST without duplicating the message", async () => {
    setStoredTokens({ accessToken: tokenWithExp(0), refreshToken: "refresh-token" });
    const body = completedStreamBody();
    const fetchMock = vi.fn(async (url: string | URL | Request) => {
      const requestUrl = String(url);
      if (requestUrl.includes("/auth/refresh")) {
        return jsonResponse({
          data: {
            access_token: tokenWithExp(4_102_444_800),
            refresh_token: "refresh-token-2",
            token_type: "bearer",
            expires_in: 3600,
            user: authUser(),
          },
        });
      }
      return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
    });
    vi.stubGlobal("fetch", fetchMock);

    await streamChatMessage({
      sessionId: "s1",
      content: "Question",
      signal: new AbortController().signal,
      onEvent: () => undefined,
    });

    const chatCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes("/messages/stream"));
    expect(chatCalls).toHaveLength(1);
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes("/auth/refresh"))).toBe(true);
    const [, init] = chatCalls[0] as unknown as [string, RequestInit];
    expect((init.headers as Record<string, string>).Authorization).toBe(`Bearer ${tokenWithExp(4_102_444_800)}`);
  });

  it("retries a streaming POST once after a 401 refresh", async () => {
    setStoredTokens({ accessToken: tokenWithExp(4_102_444_800), refreshToken: "refresh-token" });
    const fetchMock = vi.fn(async (url: string | URL | Request) => {
      const requestUrl = String(url);
      const chatCallCount = fetchMock.mock.calls.filter(([calledUrl]) => String(calledUrl).includes("/messages/stream")).length;
      if (requestUrl.includes("/messages/stream") && chatCallCount === 1) {
        return jsonResponse({ error: { code: "TOKEN_EXPIRED", message: "Access token has expired." } }, 401);
      }
      if (requestUrl.includes("/auth/refresh")) {
        return jsonResponse({
          data: {
            access_token: "fresh-token",
            refresh_token: "refresh-token-2",
            token_type: "bearer",
            expires_in: 3600,
            user: authUser(),
          },
        });
      }
      return new Response(completedStreamBody(), { status: 200, headers: { "Content-Type": "text/event-stream" } });
    });
    vi.stubGlobal("fetch", fetchMock);

    await streamChatMessage({
      sessionId: "s1",
      content: "Question",
      signal: new AbortController().signal,
      onEvent: () => undefined,
    });

    const chatCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes("/messages/stream"));
    expect(chatCalls).toHaveLength(2);
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/auth/refresh"))).toHaveLength(1);
    const [, retryInit] = chatCalls[1] as unknown as [string, RequestInit];
    expect((retryInit.headers as Record<string, string>).Authorization).toBe("Bearer fresh-token");
  });

  it("ignores events after the first terminal event", async () => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode([
          'event: message.completed',
          'data: {"message_id":"m1","session_id":"s1","content":"Final","citations":[],"grounding_status":"ANSWERED","retrieved_chunk_count":1}',
          '',
          'event: message.delta',
          'data: {"sequence":2,"content":"late"}',
          '',
          '',
        ].join("\n")));
        controller.close();
      },
    });
    vi.stubGlobal("fetch", vi.fn(async () => new Response(body, { status: 200 })));

    const events: string[] = [];
    await streamChatMessage({
      sessionId: "s1",
      content: "Question",
      signal: new AbortController().signal,
      onEvent: (event) => events.push(event.event),
    });

    expect(events).toEqual(["message.completed"]);
  });

  it("goes on past an event it does not know (a newer backend), without failing the answer", async () => {
    const debug = vi.spyOn(console, "debug").mockImplementation(() => undefined);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          streamOf([
            ["stream.started", { request_id: "r1", session_id: "s1", strategy: "buffer_after_validation", message_id: "m1" }],
            ["progress.stage", { stage: "retrieval" }],
            ["status", { message_id: "m1", status: "STREAMING" }],
            ["message.completed", { message_id: "m1", session_id: "s1", content: "Final", citations: [], grounding_status: "ANSWERED", retrieved_chunk_count: 1 }],
          ]),
          { status: 200 },
        ),
      ),
    );

    const events: string[] = [];
    await streamChatMessage({ sessionId: "s1", content: "Question", signal: new AbortController().signal, onEvent: (event) => events.push(event.event) });

    expect(events).toEqual(["stream.started", "status", "message.completed"]);
    expect(debug).toHaveBeenCalledTimes(1);
    debug.mockRestore();
  });
});

describe("resumeChatEvents", () => {
  afterEach(() => {
    sessionStorage.clear();
    vi.unstubAllGlobals();
  });

  it("asks for the events after Last-Event-ID with a GET, the token in a header only", async () => {
    setStoredTokens({ accessToken: tokenWithExp(4_102_444_800), refreshToken: "refresh-token" });
    const fetchMock = vi.fn(async () =>
      new Response(streamOf([["status", { message_id: "m1", status: "STREAMING" }], ["stream.cancelled", { code: "CHAT_GENERATION_CANCELLED", message: "Cancelled.", retryable: false }]]), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const events: string[] = [];
    await resumeChatEvents({ messageId: "m1", lastEventId: "1795933294923-0", signal: new AbortController().signal, onEvent: (event) => events.push(event.event) });

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/chat\/messages\/m1\/events$/);
    expect(init.method).toBeUndefined();
    const headers = init.headers as Record<string, string>;
    expect(headers["Last-Event-ID"]).toBe("1795933294923-0");
    expect(Object.keys(headers).sort()).toEqual(["Accept", "Authorization", "Last-Event-ID"]);
    expect(events).toEqual(["status", "stream.cancelled"]);
  });

  it("starts from the first event without an id, and stops at a snapshot", async () => {
    const fetchMock = vi.fn(async () =>
      new Response(
        streamOf([
          ["snapshot", { session_id: "s1", message: { id: "m1", role: "ASSISTANT", status: "COMPLETED", content: "Final", citations: [] } }],
          ["heartbeat", {}],
        ]),
        { status: 200 },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const events: string[] = [];
    await resumeChatEvents({ messageId: "m1", lastEventId: null, signal: new AbortController().signal, onEvent: (event) => events.push(event.event) });

    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(Object.keys(init.headers as Record<string, string>)).not.toContain("Last-Event-ID");
    expect(events).toEqual(["snapshot"]);
  });
});

function streamOf(events: [string, unknown][]): ReadableStream<Uint8Array> {
  const text = events.map(([name, data], index) => `event: ${name}
id: 1795933294923-${index}
data: ${JSON.stringify(data)}

`).join("");
  return new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(text));
      controller.close();
    },
  });
}


function completedStreamBody(): ReadableStream<Uint8Array> {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new TextEncoder().encode('event: message.completed\ndata: {"message_id":"m1","session_id":"s1","content":"Final","citations":[],"grounding_status":"ANSWERED","retrieved_chunk_count":1}\n\n'));
      controller.close();
    },
  });
}

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function tokenWithExp(exp: number): string {
  const payload = btoa(JSON.stringify({ exp })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `header.${payload}.signature`;
}

function authUser() {
  return {
    id: "u1",
    email: "user@example.test",
    full_name: "User Example",
    role: "STAFF",
    department_id: null,
    is_active: true,
  };
}
