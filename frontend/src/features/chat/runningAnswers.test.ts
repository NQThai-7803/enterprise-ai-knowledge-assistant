import { describe, expect, it } from "vitest";
import { RunningAnswersStore } from "./runningAnswers";

describe("RunningAnswersStore", () => {
  it("keeps each running answer's session, status and last event id, and drops it at its terminal event", () => {
    const store = new RunningAnswersStore();
    store.record("s1", "m1", { event: "stream.started", id: "1-0", data: { request_id: "r", session_id: "s1", strategy: "buffer_after_validation", message_id: "m1" } });
    store.record("s1", "m1", { event: "status", id: "1-1", data: { message_id: "m1", status: "STREAMING" } });
    store.record("s1", "m1", { event: "heartbeat", data: {} });

    expect(store.get("m1")).toMatchObject({ sessionId: "s1", status: "STREAMING", lastEventId: "1-1" });

    store.record("s1", "m1", { event: "stream.error", id: "1-2", data: { code: "CHAT_GENERATION_TIMEOUT", message: "x", retryable: true } });
    expect(store.get("m1")).toBeNull();
  });

  it("clear() closes every SSE reader, forgets the answers and the session on screen, and bumps the generation", () => {
    const store = new RunningAnswersStore();
    const first = store.openReader();
    const released = store.openReader();
    released.release();
    store.record("s1", "m1", { event: "status", id: "1-1", data: { message_id: "m1", status: "PENDING" } });
    store.setViewingSession("s1");
    const generation = store.generation();

    store.clear();

    expect(first.controller.signal.aborted).toBe(true);
    expect(released.controller.signal.aborted).toBe(false);
    expect(store.list()).toEqual([]);
    expect(store.viewingSession()).toBeNull();
    expect(store.generation()).not.toBe(generation);
  });
});
