import { describe, expect, it } from "vitest";
import type { ChatMessage, StreamEvent } from "../../api/types";
import { applyChatStreamEvent, connectingChatStreamState, initialChatStreamState } from "./streamState";

const completedEvent: StreamEvent = {
  event: "message.completed",
  id: "evt-complete",
  data: {
    message_id: "m1",
    session_id: "s1",
    content: "Validated final answer",
    citations: [],
    grounding_status: "ANSWERED",
    retrieved_chunk_count: 2,
  },
};

describe("chat stream state machine", () => {
  it("starts with stream.started and captures safe metadata", () => {
    const state = applyChatStreamEvent(connectingChatStreamState(), {
      event: "stream.started",
      id: "evt-start",
      data: { request_id: "req-1", session_id: "s1", provider: "openai-compatible", model: "test", strategy: "buffer_after_validation" },
    });

    expect(state.status).toBe("started");
    expect(state.requestId).toBe("req-1");
    expect(state.strategy).toBe("buffer_after_validation");
    expect(state.terminal).toBe(false);
  });

  it("keeps delta sequence monotonic and ignores stale deltas", () => {
    const first = applyChatStreamEvent(initialChatStreamState, { event: "message.delta", id: "d1", data: { sequence: 1, content: "A" } });
    const stale = applyChatStreamEvent(first, { event: "message.delta", id: "d0", data: { sequence: 1, content: "B" } });

    expect(first.content).toBe("A");
    expect(stale.content).toBe("A");
    expect(stale.sequence).toBe(1);
  });

  it("uses completed content as the source of truth and emits terminal once", () => {
    const receiving = applyChatStreamEvent(initialChatStreamState, { event: "message.delta", id: "d1", data: { sequence: 1, content: "Partial" } });
    const completed = applyChatStreamEvent(receiving, completedEvent);
    const ignored = applyChatStreamEvent(completed, { event: "message.delta", id: "late", data: { sequence: 2, content: "late" } });

    expect(completed.status).toBe("completed");
    expect(completed.content).toBe("Validated final answer");
    expect(completed.terminal).toBe(true);
    expect(ignored).toBe(completed);
  });

  it("terminates on safe stream errors", () => {
    const state = applyChatStreamEvent(initialChatStreamState, { event: "stream.error", data: { code: "LLM_PROVIDER_TIMEOUT", message: "Timed out", retryable: true } });

    expect(state.status).toBe("error");
    expect(state.terminal).toBe(true);
    expect(state.error?.code).toBe("LLM_PROVIDER_TIMEOUT");
  });

  it("ends on stream.cancelled (BR-17: after the cancel endpoint) and ignores later events", () => {
    const cancelled = applyChatStreamEvent(connectingChatStreamState("m1"), {
      event: "stream.cancelled",
      data: { code: "CHAT_GENERATION_CANCELLED", message: "Cancelled.", retryable: false },
    });
    const ignored = applyChatStreamEvent(cancelled, completedEvent);

    expect(cancelled.status).toBe("cancelled");
    expect(cancelled.terminal).toBe(true);
    expect(ignored).toBe(cancelled);
  });
});

describe("BR-17 events", () => {
  const snapshotMessage: ChatMessage = {
    id: "m1",
    role: "ASSISTANT",
    status: "COMPLETED",
    error_code: null,
    content: "Nhân viên được nghỉ 12 ngày phép năm. [1]",
    grounding_status: "ANSWERED",
    segments: [{ kind: "verified", text: "Nhân viên được nghỉ 12 ngày phép năm.", citation_ids: [1], break_after: "none" }],
    citations: [
      {
        document_id: "d1",
        document_title: "Sổ tay",
        chunk_id: "c1",
        page_number: 3,
        excerpt: "…được nghỉ 12 ngày phép năm.",
        evidence_spans: [{ start: 11, end: 18 }],
        relevance_score: null,
        citation_order: 1,
      },
    ],
    response_time_ms: 4210,
    created_at: "2026-11-29T08:00:00Z",
  };
  const snapshot = (message: Partial<ChatMessage>): StreamEvent => ({
    event: "snapshot",
    id: "1795933294923-9",
    data: { session_id: "s1", message: { ...snapshotMessage, ...message } },
  });

  it("keeps the answer and question ids of stream.started, and status events change only the last id", () => {
    const started = applyChatStreamEvent(connectingChatStreamState(), {
      event: "stream.started",
      id: "1795933294923-0",
      data: { request_id: "r1", session_id: "s1", strategy: "buffer_after_validation", message_id: "m1", user_message_id: "u1" },
    });
    const streaming = applyChatStreamEvent(started, { event: "status", id: "1795933294923-1", data: { message_id: "m1", status: "STREAMING" } });

    expect([started.messageId, started.userMessageId]).toEqual(["m1", "u1"]);
    expect(streaming).toEqual({ ...started, lastEventId: "1795933294923-1" });
  });

  it("a COMPLETED snapshot is the whole answer: content, segments and citations with their evidence spans", () => {
    const state = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({}));

    expect(state).toMatchObject({ status: "completed", terminal: true, messageId: "m1", content: snapshotMessage.content, lastEventId: "1795933294923-9" });
    expect(state.completed).toEqual({ message_id: "m1", grounding_status: "ANSWERED", segments: snapshotMessage.segments });
    expect(state.citations).toBe(snapshotMessage.citations);
  });

  // T10: the snapshot checked each option's document again, so its list replaces the one shown.
  it("a refusal's suggestions come from the snapshot, or from message.completed", () => {
    const options = [
      { label: "Gia hạn thẻ", document_title: "Nội quy thư viện", question: "Thẻ thư viện: Gia hạn thẻ" },
      { label: "Cấp lại thẻ", document_title: "Hướng dẫn bạn đọc", question: "Thẻ thư viện: Cấp lại thẻ" },
    ];
    const refusal = { content: "Không tìm thấy.", citations: [], segments: null, grounding_status: "NO_ANSWER" as const };
    const fromSnapshot = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({ ...refusal, suggestions: options }));
    expect(fromSnapshot.completed?.suggestions).toEqual(options);
    const dropped = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({ ...refusal, suggestions: null }));
    expect(dropped.completed?.suggestions).toBeNull();

    const fromCompleted = applyChatStreamEvent(connectingChatStreamState("m1"), {
      event: "message.completed",
      data: { message_id: "m1", session_id: "s1", ...refusal, retrieved_chunk_count: 3, suggestions: options },
    });
    expect(fromCompleted.completed?.suggestions).toEqual(options);
  });

  it("a FAILED snapshot ends with its error code, a CANCELLED one as cancelled", () => {
    const failed = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({ status: "FAILED", error_code: "CHAT_GENERATION_TIMEOUT", content: "" }));
    const cancelled = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({ status: "CANCELLED", content: "" }));

    expect([failed.status, failed.error?.code, failed.terminal, failed.content]).toEqual(["error", "CHAT_GENERATION_TIMEOUT", true, ""]);
    expect([cancelled.status, cancelled.terminal]).toEqual(["cancelled", true]);
  });

  it("a snapshot of an answer still running keeps the page waiting", () => {
    const waiting = applyChatStreamEvent(connectingChatStreamState("m1"), snapshot({ status: "STREAMING", content: "" }));

    expect([waiting.status, waiting.terminal, waiting.content]).toEqual(["connecting", true, ""]);
  });
});
