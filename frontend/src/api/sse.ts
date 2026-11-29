import { appConfig } from "../lib/config";
import { ensureFreshAccessToken, refreshAccessToken } from "./client";
import { parseApiError } from "./errors";
import { getAccessToken } from "./tokenStore";
import type { StreamEvent, StreamEventName } from "./types";

export interface RawSseEvent {
  id?: string;
  event: string;
  data: string;
}

export class SseParser {
  private buffer = "";
  private eventName = "message";
  private eventId: string | undefined;
  private dataLines: string[] = [];

  feed(chunk: string): RawSseEvent[] {
    this.buffer += chunk;
    const events: RawSseEvent[] = [];
    let newlineIndex = this.findNewline();

    while (newlineIndex !== -1) {
      const line = this.buffer.slice(0, newlineIndex.lineEnd);
      this.buffer = this.buffer.slice(newlineIndex.nextStart);
      const event = this.consumeLine(line);
      if (event) {
        events.push(event);
      }
      newlineIndex = this.findNewline();
    }

    return events;
  }

  finish(): RawSseEvent[] {
    if (!this.buffer) {
      return [];
    }
    const event = this.consumeLine(this.buffer);
    this.buffer = "";
    if (event) {
      return [event];
    }
    const flushed = this.flushEvent();
    return flushed ? [flushed] : [];
  }

  private consumeLine(line: string): RawSseEvent | null {
    if (line === "") {
      return this.flushEvent();
    }
    if (line.startsWith(":")) {
      return null;
    }
    const colonIndex = line.indexOf(":");
    const field = colonIndex === -1 ? line : line.slice(0, colonIndex);
    const value = colonIndex === -1 ? "" : line.slice(colonIndex + 1).replace(/^ /, "");

    if (field === "event") {
      this.eventName = value;
    } else if (field === "id") {
      this.eventId = value;
    } else if (field === "data") {
      this.dataLines.push(value);
    }
    return null;
  }

  private flushEvent(): RawSseEvent | null {
    if (this.dataLines.length === 0 && this.eventName === "message" && !this.eventId) {
      this.resetEvent();
      return null;
    }
    const event: RawSseEvent = {
      event: this.eventName,
      data: this.dataLines.join("\n"),
    };
    if (this.eventId) {
      event.id = this.eventId;
    }
    this.resetEvent();
    return event;
  }

  private resetEvent(): void {
    this.eventName = "message";
    this.eventId = undefined;
    this.dataLines = [];
  }

  private findNewline(): { lineEnd: number; nextStart: number } | -1 {
    const lf = this.buffer.indexOf("\n");
    if (lf === -1) {
      return -1;
    }
    const lineEnd = lf > 0 && this.buffer[lf - 1] === "\r" ? lf - 1 : lf;
    return { lineEnd, nextStart: lf + 1 };
  }
}

/** Null for an event name this UI does not know: a newer backend may add events, so they are skipped. */
export function parseStreamEvent(raw: RawSseEvent): StreamEvent | null {
  if (!isKnownStreamEvent(raw.event)) {
    console.debug(`SSE: skipped unknown event "${raw.event}"`);
    return null;
  }
  let data: unknown;
  try {
    data = raw.data ? JSON.parse(raw.data) : {};
  } catch {
    throw new Error("Malformed stream event JSON.");
  }
  return { event: raw.event, id: raw.id, data } as StreamEvent;
}

export function isTerminalStreamEvent(event: StreamEvent): boolean {
  return (
    event.event === "message.completed" ||
    event.event === "stream.error" ||
    event.event === "stream.cancelled" ||
    event.event === "snapshot"
  );
}

export interface ChatStreamRequest {
  sessionId: string;
  content: string;
  signal: AbortSignal;
  onEvent: (event: StreamEvent) => void;
}

/** Asks a question. Aborting `signal` only stops reading: the answer keeps running on the server (BR-17). */
export async function streamChatMessage({ sessionId, content, signal, onEvent }: ChatStreamRequest): Promise<void> {
  const response = await fetchWithFreshToken(() =>
    fetch(`${appConfig.apiBaseUrl}${appConfig.apiPrefix}/chat/sessions/${sessionId}/messages/stream?include_status=true`, {
      method: "POST",
      headers: streamHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ content }),
      signal,
    }),
  );
  await readStreamEvents(response, onEvent);
}

export interface ChatEventsRequest {
  messageId: string;
  /** The last event id received; without it the events start from stream.started. */
  lastEventId: string | null;
  signal: AbortSignal;
  onEvent: (event: StreamEvent) => void;
}

/** BR-17: resumes a running answer's events after `lastEventId`, or gets its `snapshot` once they expired. */
export async function resumeChatEvents({ messageId, lastEventId, signal, onEvent }: ChatEventsRequest): Promise<void> {
  const response = await fetchWithFreshToken(() =>
    fetch(`${appConfig.apiBaseUrl}${appConfig.apiPrefix}/chat/messages/${messageId}/events`, {
      headers: streamHeaders(lastEventId ? { "Last-Event-ID": lastEventId } : {}),
      signal,
    }),
  );
  await readStreamEvents(response, onEvent);
}

async function fetchWithFreshToken(open: () => Promise<Response>): Promise<Response> {
  await ensureFreshAccessToken();
  let response = await open();
  if (response.status === 401) {
    await response.body?.cancel().catch(() => undefined);
    if (await refreshAccessToken()) {
      response = await open();
    }
  }
  return response;
}

async function readStreamEvents(response: Response, onEvent: (event: StreamEvent) => void): Promise<void> {
  if (!response.ok) {
    throw await parseApiError(response);
  }
  if (!response.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = new SseParser();
  let terminal = false;

  try {
    while (!terminal) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      const rawEvents = parser.feed(decoder.decode(value, { stream: true }));
      for (const rawEvent of rawEvents) {
        if (terminal) {
          continue;
        }
        const event = parseStreamEvent(rawEvent);
        if (!event) {
          continue;
        }
        onEvent(event);
        terminal = isTerminalStreamEvent(event);
      }
      if (terminal) {
        await reader.cancel().catch(() => undefined);
      }
    }

    if (!terminal) {
      for (const rawEvent of parser.finish()) {
        const event = parseStreamEvent(rawEvent);
        if (!event) {
          continue;
        }
        onEvent(event);
        if (isTerminalStreamEvent(event)) {
          break;
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

// The token is read on each call, so a retry after a refresh sends the new one.
function streamHeaders(extra: Record<string, string>): Record<string, string> {
  const token = getAccessToken();
  return { Accept: "text/event-stream", ...extra, ...(token ? { Authorization: `Bearer ${token}` } : {}) };
}

function isKnownStreamEvent(value: string): value is StreamEventName {
  return (
    value === "stream.started" ||
    value === "heartbeat" ||
    value === "status" ||
    value === "message.delta" ||
    value === "citations.ready" ||
    value === "message.completed" ||
    value === "stream.error" ||
    value === "stream.cancelled" ||
    value === "snapshot"
  );
}
