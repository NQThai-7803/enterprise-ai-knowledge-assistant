import { createContext, useContext, useState } from "react";
import type { ChatMessageStatus, StreamEvent } from "../../api/types";

export interface RunningAnswer {
  messageId: string;
  sessionId: string;
  status: ChatMessageStatus;
  /** The last SSE id received: a return to the chat page resumes after it (Last-Event-ID). */
  lastEventId: string | null;
  startedAt: number;
}

/**
 * BR-17: the signed-in user's answers still running, by message id. It lives above the routes, so
 * leaving the chat page keeps what a return needs; it is plain data read when needed (badges and
 * toasts come from GET /chat/active). A reload starts empty and rebuilds from the API.
 * clear() runs with queryClient.clear() when the user changes (useSessionDataReset).
 */
export class RunningAnswersStore {
  private readonly answers = new Map<string, RunningAnswer>();
  private readonly readers = new Set<AbortController>();
  private viewing: string | null = null;
  private epoch = 0;

  get(messageId: string): RunningAnswer | null {
    return this.answers.get(messageId) ?? null;
  }

  list(): RunningAnswer[] {
    return [...this.answers.values()];
  }

  /** Keeps what an SSE event says about its answer; a terminal event drops the answer. */
  record(sessionId: string, messageId: string, event: StreamEvent): void {
    if (["message.completed", "stream.error", "stream.cancelled", "snapshot"].includes(event.event)) {
      this.answers.delete(messageId);
      return;
    }
    const current = this.answers.get(messageId);
    this.answers.set(messageId, {
      messageId,
      sessionId,
      status: event.event === "status" ? event.data.status : (current?.status ?? "PENDING"),
      lastEventId: event.id ?? current?.lastEventId ?? null,
      startedAt: current?.startedAt ?? Date.now(),
    });
  }

  remove(messageId: string): void {
    this.answers.delete(messageId);
  }

  /** An AbortController for one SSE reader or file upload, aborted by clear(); call the returned release when done. */
  openReader(): { controller: AbortController; release: () => void } {
    const controller = new AbortController();
    this.readers.add(controller);
    return { controller, release: () => this.readers.delete(controller) };
  }

  /** The chat session on screen, null off the chat page: an answer ending elsewhere gets a toast. */
  setViewingSession(sessionId: string | null): void {
    this.viewing = sessionId;
  }

  viewingSession(): string | null {
    return this.viewing;
  }

  /** Changes on clear(): work begun for the previous user checks it before it shows anything. */
  generation(): number {
    return this.epoch;
  }

  /** The user changed: close every SSE reader and upload, and forget their answers (the jobs go on server-side). */
  clear(): void {
    for (const controller of this.readers) {
      controller.abort();
    }
    this.readers.clear();
    this.answers.clear();
    this.viewing = null;
    this.epoch += 1;
  }
}

const RunningAnswersContext = createContext<RunningAnswersStore | null>(null);

export function RunningAnswersProvider({
  children,
  store,
}: {
  children: React.ReactNode;
  /** Tests pass their own to look inside. */
  store?: RunningAnswersStore;
}) {
  const [value] = useState(() => store ?? new RunningAnswersStore());
  return <RunningAnswersContext.Provider value={value}>{children}</RunningAnswersContext.Provider>;
}

export function useRunningAnswers(): RunningAnswersStore {
  const store = useContext(RunningAnswersContext);
  if (!store) {
    throw new Error("useRunningAnswers must be used inside RunningAnswersProvider.");
  }
  return store;
}
