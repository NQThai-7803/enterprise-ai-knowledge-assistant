import type { Citation, MessageCompletedPayload, StreamErrorPayload, StreamEvent } from "../../api/types";

/** What the page needs of a finished answer: from message.completed, or from a BR-17 snapshot. */
export type CompletedAnswer = Pick<MessageCompletedPayload, "message_id" | "segments" | "suggestions"> & {
  grounding_status: MessageCompletedPayload["grounding_status"] | null;
};

export type ChatStreamStatus =
  | "idle"
  | "connecting"
  | "started"
  | "receiving"
  | "completed"
  | "error"
  | "cancelled";

export interface ChatStreamState {
  status: ChatStreamStatus;
  requestId: string | null;
  provider: string | null;
  model: string | null;
  strategy: "buffer_after_validation" | null;
  content: string;
  citations: Citation[];
  completed: CompletedAnswer | null;
  error: StreamErrorPayload | null;
  /** BR-17: the answer's id (stream.started, or the one resumed): the key for events and cancel. */
  messageId: string | null;
  userMessageId: string | null;
  lastEventId: string | null;
  sequence: number;
  terminal: boolean;
}

export const initialChatStreamState: ChatStreamState = {
  status: "idle",
  requestId: null,
  provider: null,
  model: null,
  strategy: null,
  content: "",
  citations: [],
  completed: null,
  error: null,
  messageId: null,
  userMessageId: null,
  lastEventId: null,
  sequence: 0,
  terminal: false,
};

export function connectingChatStreamState(messageId: string | null = null): ChatStreamState {
  return { ...initialChatStreamState, status: "connecting", messageId };
}

export function applyChatStreamEvent(
  state: ChatStreamState,
  event: StreamEvent,
): ChatStreamState {
  if (state.terminal) {
    return state;
  }

  if (event.event === "stream.started") {
    return {
      ...state,
      status: "started",
      requestId: event.data.request_id,
      provider: event.data.provider ?? null,
      model: event.data.model ?? null,
      strategy: event.data.strategy,
      messageId: event.data.message_id ?? state.messageId,
      userMessageId: event.data.user_message_id ?? state.userMessageId,
      lastEventId: event.id ?? state.lastEventId,
    };
  }

  // BR-17 status: the terminal event that follows carries the outcome.
  if (event.event === "heartbeat" || event.event === "status") {
    return {
      ...state,
      lastEventId: event.id ?? state.lastEventId,
    };
  }

  if (event.event === "message.delta") {
    if (event.data.sequence <= state.sequence) {
      return {
        ...state,
        lastEventId: event.id ?? state.lastEventId,
      };
    }
    return {
      ...state,
      status: "receiving",
      sequence: event.data.sequence,
      content: state.content + event.data.content,
      lastEventId: event.id ?? state.lastEventId,
    };
  }

  if (event.event === "citations.ready") {
    return {
      ...state,
      citations: event.data.citations,
      lastEventId: event.id ?? state.lastEventId,
    };
  }

  if (event.event === "message.completed") {
    return {
      ...state,
      status: "completed",
      content: event.data.content,
      citations: event.data.citations,
      completed: event.data,
      messageId: event.data.message_id,
      lastEventId: event.id ?? state.lastEventId,
      terminal: true,
    };
  }

  if (event.event === "snapshot") {
    const { message } = event.data;
    const ended = { ...state, messageId: message.id, lastEventId: event.id ?? state.lastEventId, terminal: true };
    if (message.status === "COMPLETED") {
      return {
        ...ended,
        status: "completed",
        content: message.content,
        citations: message.citations,
        completed: {
          message_id: message.id,
          grounding_status: message.grounding_status,
          segments: message.segments,
          suggestions: message.suggestions, // T10: the snapshot checks each option's document again
        },
      };
    }
    if (message.status === "CANCELLED") {
      return { ...ended, status: "cancelled", error: { code: "CHAT_GENERATION_CANCELLED", message: "", retryable: false } };
    }
    if (message.status === "FAILED") {
      const code = message.error_code ?? "CHAT_GENERATION_FAILED";
      return { ...ended, status: "error", error: { code, message: "Không hoàn tất được câu trả lời.", retryable: false } };
    }
    // Still running (not expected after a snapshot): keep waiting; the page follows it from /chat/active.
    return ended;
  }

  if (event.event === "stream.error") {
    return {
      ...state,
      status: "error",
      error: event.data,
      lastEventId: event.id ?? state.lastEventId,
      terminal: true,
    };
  }

  return {
    ...state,
    status: "cancelled",
    error: event.data,
    lastEventId: event.id ?? state.lastEventId,
    terminal: true,
  };
}
