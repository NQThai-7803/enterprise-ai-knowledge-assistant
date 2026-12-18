import { skipToken, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ArrowRight, MessagesSquare, Plus, Square, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { apiClient } from "../../api/client";
import { ApiError, errorText, safeErrorMessage } from "../../api/errors";
import { resumeChatEvents, streamChatMessage } from "../../api/sse";
import type {
  ChatMessage,
  ChatMessageStatus,
  ChatSessionSummary,
  FeedbackRating,
  ListResponse,
  MyFeedback,
  StreamEvent,
} from "../../api/types";
import { useToast } from "../../components/feedback/ToastProvider";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Drawer } from "../../components/ui/Drawer";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/State";
import { useMediaQuery } from "../../lib/useMediaQuery";
import { AnswerCard } from "./AnswerCard";
import type { SendFeedback } from "./AnswerCard";
import { activeAnswersQuery, chatSessionQuery } from "./backgroundAnswers";
import { CitationList, CitationPanel, type ConversationCitation } from "./CitationPanel";
import { useRunningAnswers } from "./runningAnswers";
import { applyChatStreamEvent, connectingChatStreamState, initialChatStreamState } from "./streamState";

const UNTITLED_SESSION = "Cuộc trò chuyện chưa đặt tên";
const CANCELLED_NOTE = "Đã dừng câu trả lời trước khi hoàn tất.";
// The backend's RETRIEVAL_MAX_QUERY_CHARACTERS (ENVIRONMENT_VARIABLES.md, SEC06-F2): a longer question
// gets 422 VALIDATION_ERROR (content, TOO_LONG). Keep the two in step.
const MAX_QUESTION_CHARACTERS = 4_000;
const COUNTER_FROM = 3_500;
// Ratings given in this tab, by message id, newer than the history's my_feedback (BR-18). In the query
// cache: kept while other pages are open, cleared with the rest when the user changes.
const RATINGS_KEY = ["answer-ratings"];
type Ratings = Record<string, MyFeedback>;
// As the backend measures it: Python len() of the stripped text counts code points, so an emoji
// is 1 here, where .length would count its two UTF-16 units.
const questionLength = (text: string) => [...text.trim()].length;
const formatCount = (count: number) => count.toLocaleString("vi-VN");

const isRunning = (status: ChatMessageStatus | undefined) => status === "PENDING" || status === "STREAMING";

type OpenStream = (signal: AbortSignal, onEvent: (event: StreamEvent) => void) => Promise<void>;

export function ChatPage() {
  const queryClient = useQueryClient();
  const { pushToast } = useToast();
  const runningAnswers = useRunningAnswers();
  // The chosen session is in the URL (?session=), so a reload or a toast's button opens it.
  const [searchParams, setSearchParams] = useSearchParams();
  const activeSessionId = searchParams.get("session");
  const setActiveSessionId = useCallback(
    (sessionId: string | null) => setSearchParams(sessionId ? { session: sessionId } : {}, { replace: true }),
    [setSearchParams],
  );
  const [draft, setDraft] = useState("");
  const [pendingUserMessage, setPendingUserMessage] = useState<string | null>(null);
  const [streamState, setStreamState] = useState(initialChatStreamState);
  // The SSE reader open on this page. Aborting it only stops reading: the answer runs on (BR-17).
  const readerRef = useRef<{ controller: AbortController; sessionId: string } | null>(null);
  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  const [autoFollowConversation, setAutoFollowConversation] = useState(true);
  const [selectedCitation, setSelectedCitation] = useState<{ sessionId: string | null; order: number } | null>(
    null,
  );
  const [sessionToDelete, setSessionToDelete] = useState<ChatSessionSummary | null>(null);
  // Where a column has no room (the complements of Tailwind's xl and md), a button opens it in a drawer.
  const citationsInDrawer = useMediaQuery("not all and (min-width: 1280px)");
  const sessionsInDrawer = useMediaQuery("not all and (min-width: 768px)");
  const [drawer, setDrawer] = useState<"sessions" | "citations" | null>(null);

  const stopReading = useCallback(() => {
    readerRef.current?.controller.abort();
    readerRef.current = null;
  }, []);

  // Leaving the page closes the reader only; a return resumes from /chat/active.
  useEffect(() => stopReading, [stopReading]);

  // Dừng was pressed: cancelled as soon as the answer's id is known.
  const [stopRequested, setStopRequested] = useState(false);
  // One cancel per press: query data can render again before setStopRequested(false) does.
  const stopUnsentRef = useRef(false);
  // While a stop waits for the answer's id, /chat/active may give it before a slow stream.started does.
  const activeAnswer =
    useQuery({ ...activeAnswersQuery, refetchInterval: stopRequested ? 1_000 : false }).data?.data[0] ?? null;

  const sessionsQuery = useQuery({
    queryKey: ["chat", "sessions"],
    queryFn: () => apiClient.chat.listSessions({ page: 1, page_size: 50 }),
  });

  const sessions = sessionsQuery.data?.data ?? [];
  const selectedSessionId = activeSessionId ?? sessions[0]?.id ?? null;

  const sessionQuery = useQuery({
    ...chatSessionQuery(selectedSessionId as string),
    enabled: Boolean(selectedSessionId),
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.code === "CHAT_SESSION_NOT_FOUND") {
        return false;
      }

      return failureCount < 2;
    },
  });

  const createSessionMutation = useMutation({
    mutationFn: (title: string | null) => apiClient.chat.createSession({ title }),
    onSuccess: async (response) => {
      setActiveSessionId(response.data.id);
      await queryClient.invalidateQueries({ queryKey: ["chat", "sessions"] });
    },
  });

  const { data: ratings = {} } = useQuery<Ratings>({ queryKey: RATINGS_KEY, queryFn: skipToken, gcTime: Infinity });
  const { mutateAsync: saveFeedback } = useMutation({
    scope: { id: "feedback" }, // in the order given: a late rating would erase the note sent after it
    mutationFn: ({ messageId, rating, note }: { messageId: string; rating: FeedbackRating; note?: string }) =>
      apiClient.feedback.upsert(messageId, { rating, reason: note }),
    onMutate: ({ messageId, rating, note }) => {
      const previous = queryClient.getQueryData<Ratings>(RATINGS_KEY)?.[messageId];
      // A rating goes without a note only when it changes, and then the server drops the old note (BR-18).
      queryClient.setQueryData<Ratings>(RATINGS_KEY, (current) => ({
        ...current,
        [messageId]: { rating, reason: note || null },
      }));
      return previous;
    },
    onSuccess: (_, { note }) => pushToast({ tone: "success", title: note ? "Đã gửi góp ý" : "Đã lưu đánh giá" }),
    onError: (error, { messageId }, previous) => {
      // Back to what was shown before: this tab's earlier rating, or else the history's.
      queryClient.setQueryData<Ratings>(RATINGS_KEY, (current) => {
        const restored = { ...current };
        if (previous) restored[messageId] = previous;
        else delete restored[messageId];
        return restored;
      });
      pushToast({ tone: "error", title: "Lưu đánh giá thất bại", message: safeErrorMessage(error) });
    },
  });
  const feedbackOn =
    (messageId: string): SendFeedback =>
    (rating, note) =>
      saveFeedback({ messageId, rating, note }).then(
        () => true,
        () => false, // onError has said so
      );

  const { mutate: cancelAnswer, isPending: cancelling } = useMutation({
    mutationFn: (messageId: string) => apiClient.chat.cancel(messageId),
    onSuccess: (response) => {
      if (response.data.status === "CANCELLED") {
        pushToast({ tone: "info", title: "Đã dừng câu trả lời" });
      }
      void queryClient.invalidateQueries({ queryKey: ["chat"] });
    },
    onError: (error) => pushToast({ tone: "error", title: "Chưa dừng được câu trả lời", message: safeErrorMessage(error) }),
  });

  const deleteSessionMutation = useMutation({
    mutationFn: (sessionId: string) => apiClient.chat.deleteSession(sessionId),

    onSuccess: async (_, deletedSessionId) => {
      queryClient.setQueryData<ListResponse<ChatSessionSummary>>(["chat", "sessions"], (current) => {
        if (!current) {
          return current;
        }

        const nextData = current.data.filter((session) => session.id !== deletedSessionId);

        const nextTotal = Math.max(0, current.meta.total - 1);

        return {
          ...current,
          data: nextData,
          meta: {
            ...current.meta,
            total: nextTotal,
            total_pages: nextTotal === 0 ? 0 : Math.ceil(nextTotal / current.meta.page_size),
          },
        };
      });

      queryClient.removeQueries({
        queryKey: ["chat", "session", deletedSessionId],
        exact: true,
      });

      if (selectedSessionId === deletedSessionId) {
        setActiveSessionId(null);
        setPendingUserMessage(null);
        setStreamState(initialChatStreamState);
        setAutoFollowConversation(true);
      }

      setSessionToDelete(null);
      pushToast({
        tone: "success",
        title: "Đã xóa cuộc trò chuyện",
      });

      await queryClient.invalidateQueries({
        queryKey: ["chat", "sessions"],
      });
    },

    onError: (error, deletedSessionId) => {
      setSessionToDelete(null);
      if (error instanceof ApiError && error.code === "CHAT_SESSION_NOT_FOUND") {
        queryClient.setQueryData<ListResponse<ChatSessionSummary>>(["chat", "sessions"], (current) => {
          if (!current) {
            return current;
          }

          const nextData = current.data.filter((session) => session.id !== deletedSessionId);

          const removed = nextData.length !== current.data.length;

          if (!removed) {
            return current;
          }

          const nextTotal = Math.max(0, current.meta.total - 1);

          return {
            ...current,
            data: nextData,
            meta: {
              ...current.meta,
              total: nextTotal,
              total_pages: nextTotal === 0 ? 0 : Math.ceil(nextTotal / current.meta.page_size),
            },
          };
        });

        queryClient.removeQueries({
          queryKey: ["chat", "session", deletedSessionId],
          exact: true,
        });

        if (activeSessionId === deletedSessionId || selectedSessionId === deletedSessionId) {
          setActiveSessionId(null);
          setPendingUserMessage(null);
          setStreamState(initialChatStreamState);
          setAutoFollowConversation(true);
        }

        pushToast({
          tone: "info",
          title: "Cuộc trò chuyện đã được xóa trước đó",
        });

        void queryClient.invalidateQueries({
          queryKey: ["chat", "sessions"],
        });

        return;
      }

      pushToast({
        tone: "error",
        title: "Xóa thất bại",
        message: safeErrorMessage(error),
      });
    },
  });

  const messages = useMemo(() => sessionQuery.data?.data.messages ?? [], [sessionQuery.data]);
  // One rendering per answer: the stream's state stands in for the history's empty PENDING/STREAMING
  // entry of the same id, and once the history holds that answer finished it shows from there only.
  const streamMessageId = streamState.messageId;
  const streamInHistory =
    streamMessageId !== null && messages.some((message) => message.id === streamMessageId && !isRunning(message.status));
  // Global citation numbers restart per conversation, so a selection only counts for its own session.
  const selectedOrder = selectedCitation?.sessionId === selectedSessionId ? selectedCitation.order : null;

  const focusCitation = (globalOrder: number) => {
    setSelectedCitation({ sessionId: selectedSessionId, order: globalOrder });
    if (citationsInDrawer) {
      setDrawer("citations");
    }

    window.requestAnimationFrame(() => {
      document.getElementById(`citation-${globalOrder}`)?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        block: "center",
      });
    });
  };

  const citationView = useMemo(() => {
    const items: ConversationCitation[] = [];
    const byMessage = new Map<string, Map<number, number>>();
    const streamMap = new Map<number, number>();

    let nextGlobalOrder = 1;

    for (const message of messages) {
      if (message.role !== "ASSISTANT" || message.citations.length === 0) {
        continue;
      }

      const localMap = new Map<number, number>();

      const orderedCitations = [...message.citations].sort(
        (left, right) => left.citation_order - right.citation_order,
      );

      for (const citation of orderedCitations) {
        const globalOrder = nextGlobalOrder++;

        localMap.set(citation.citation_order, globalOrder);

        items.push({
          ...citation,
          globalOrder,
          messageId: message.id,
        });
      }

      byMessage.set(message.id, localMap);
    }

    const completedMessageId = streamState.completed?.message_id ?? null;

    if (!streamInHistory && streamState.citations.length > 0) {
      const orderedStreamCitations = [...streamState.citations].sort(
        (left, right) => left.citation_order - right.citation_order,
      );

      for (const citation of orderedStreamCitations) {
        const globalOrder = nextGlobalOrder++;

        streamMap.set(citation.citation_order, globalOrder);

        items.push({
          ...citation,
          globalOrder,
          messageId: completedMessageId,
        });
      }
    }

    return {
      items,
      byMessage,
      streamMap,
    };
  }, [messages, streamInHistory, streamState.citations, streamState.completed?.message_id]);

  const startNewSession = async () => {
    const response = await createSessionMutation.mutateAsync("Cuộc trò chuyện mới");
    setActiveSessionId(response.data.id);
    setDrawer(null);
  };

  // Reads one answer's events into the page (a question's POST, or a resume) and keeps the store in step.
  const readAnswer = useCallback(
    async (sessionId: string, knownMessageId: string | null, open: OpenStream): Promise<unknown> => {
      readerRef.current?.controller.abort();
      const { controller, release } = runningAnswers.openReader();
      readerRef.current = { controller, sessionId };
      let messageId = knownMessageId;
      try {
        await open(controller.signal, (event) => {
          if (controller.signal.aborted) {
            return;
          }
          if (event.event === "stream.started" && event.data.message_id && !messageId) {
            messageId = event.data.message_id;
            // The pair is stored now: the list, the history and /chat/active (badge, poll) show it.
            void queryClient.invalidateQueries({ queryKey: ["chat"] });
          }
          if (messageId) {
            runningAnswers.record(sessionId, messageId, event);
          }
          setStreamState((current) => applyChatStreamEvent(current, event));
        });
        if (!controller.signal.aborted) {
          await queryClient.invalidateQueries({ queryKey: ["chat"] });
        }
        return null;
      } catch (error) {
        if (controller.signal.aborted) {
          return null; // only the reading stopped: the page was left, another session opened, or a logout
        }
        setStreamState((current) => ({
          ...current,
          status: "error",
          error:
            error instanceof ApiError
              ? { code: error.code, message: error.message, retryable: error.retryable }
              : { code: "STREAM_INTERNAL_ERROR", message: safeErrorMessage(error), retryable: false },
          terminal: true,
        }));
        return error;
      } finally {
        release();
        if (readerRef.current?.controller === controller) {
          readerRef.current = null;
        }
      }
    },
    [queryClient, runningAnswers],
  );

  const streamingActive = !streamInHistory && ["connecting", "started", "receiving"].includes(streamState.status);
  // One answer at a time per user (BR-17), in this session or another one.
  const answerRunning = streamingActive || activeAnswer !== null;
  const draftLength = questionLength(draft);
  const questionTooLong = draftLength > MAX_QUESTION_CHARACTERS;
  const runningElsewhere = activeAnswer !== null && activeAnswer.session_id !== selectedSessionId;
  const stopTarget =
    (streamingActive ? streamState.messageId : null) ??
    (activeAnswer?.session_id === selectedSessionId ? activeAnswer.message_id : null);
  useEffect(() => {
    if (!stopRequested || (streamingActive && !stopTarget)) {
      return;
    }
    setStopRequested(false);
    if (stopTarget && stopUnsentRef.current) {
      stopUnsentRef.current = false;
      cancelAnswer(stopTarget);
    }
  }, [cancelAnswer, stopRequested, stopTarget, streamingActive]);

  // text: a T10 suggestion's question, sent as it is; the draft stays in the composer.
  const sendMessage = async (text?: string) => {
    const content = (text ?? draft).trim();
    if (!content || answerRunning || questionLength(content) > MAX_QUESTION_CHARACTERS) {
      return;
    }

    if (text === undefined) {
      setDraft("");
    }
    setAutoFollowConversation(true);
    setPendingUserMessage(content);
    setStreamState(connectingChatStreamState());

    let sessionId = selectedSessionId;
    if (!sessionId) {
      try {
        const created = await createSessionMutation.mutateAsync(content.slice(0, 80));
        sessionId = created.data.id;
        setActiveSessionId(sessionId);
      } catch (error) {
        setStreamState((current) => ({
          ...current,
          status: "error",
          error: {
            code: error instanceof ApiError ? error.code : "STREAM_INTERNAL_ERROR",
            message: safeErrorMessage(error),
            retryable: false,
          },
          terminal: true,
        }));
        return;
      }
    }

    const target = sessionId;
    const failure = await readAnswer(target, null, (signal, onEvent) =>
      streamChatMessage({ sessionId: target, content, signal, onEvent }),
    );
    if (failure instanceof ApiError && failure.code === "CHAT_GENERATION_IN_PROGRESS") {
      // Nothing was stored: the question goes back to the composer, and the running answer shows up.
      setDraft(content);
      setPendingUserMessage(null);
      void queryClient.invalidateQueries({ queryKey: ["chat", "active"] });
      return;
    }
    if (!failure) {
      setPendingUserMessage(null);
    }
  };

  // T10: a suggestion's question goes out as typed, and the draft stays. Focus goes to the composer,
  // since the pressed button is disabled while the answer runs.
  const askSuggestion = answerRunning
    ? undefined
    : (question: string) => {
        composerRef.current?.focus();
        void sendMessage(question);
      };

  // BR-17: a return, a reload or a session change finds the answer still running and reads on from
  // the last event this tab got (none after a reload: the events start over, or a snapshot comes).
  const resumeTarget = activeAnswer?.session_id === selectedSessionId ? activeAnswer.message_id : null;
  useEffect(() => {
    if (
      !resumeTarget ||
      !selectedSessionId ||
      readerRef.current ||
      (streamState.messageId === resumeTarget && streamState.terminal)
    ) {
      return;
    }
    setStreamState(connectingChatStreamState(resumeTarget));
    const lastEventId = runningAnswers.get(resumeTarget)?.lastEventId ?? null;
    void readAnswer(selectedSessionId, resumeTarget, (signal, onEvent) =>
      resumeChatEvents({ messageId: resumeTarget, lastEventId, signal, onEvent }),
    );
  }, [readAnswer, resumeTarget, runningAnswers, selectedSessionId, streamState.messageId, streamState.terminal]);

  // Another session on screen (a click, the URL, a toast's button): stop reading the previous one.
  const shownSessionRef = useRef(selectedSessionId);
  useEffect(() => {
    runningAnswers.setViewingSession(selectedSessionId);
    const previous = shownSessionRef.current;
    shownSessionRef.current = selectedSessionId;
    // From no session to one (the list loading, or the first question creating it) there is nothing
    // to reset; nor when this session's answer is already being read (a resume in the same render).
    if (previous === selectedSessionId || previous === null || readerRef.current?.sessionId === selectedSessionId) {
      return;
    }
    stopReading();
    setStreamState(initialChatStreamState);
    setPendingUserMessage(null);
    setAutoFollowConversation(true);
  }, [runningAnswers, selectedSessionId, stopReading]);
  useEffect(() => () => runningAnswers.setViewingSession(null), [runningAnswers]);
  const sessionNotFound =
    (sessionQuery.error instanceof ApiError && sessionQuery.error.code === "CHAT_SESSION_NOT_FOUND") ||
    streamState.error?.code === "CHAT_SESSION_NOT_FOUND";

  useEffect(() => {
    if (!selectedSessionId || !sessionNotFound) {
      return;
    }

    const staleSessionId = selectedSessionId;

    queryClient.setQueryData<ListResponse<ChatSessionSummary>>(["chat", "sessions"], (current) => {
      if (!current) {
        return current;
      }

      const nextData = current.data.filter((session) => session.id !== staleSessionId);

      if (nextData.length === current.data.length) {
        return current;
      }

      const nextTotal = Math.max(0, current.meta.total - 1);

      return {
        ...current,
        data: nextData,
        meta: {
          ...current.meta,
          total: nextTotal,
          total_pages: nextTotal === 0 ? 0 : Math.ceil(nextTotal / current.meta.page_size),
        },
      };
    });

    queryClient.removeQueries({
      queryKey: ["chat", "session", staleSessionId],
      exact: true,
    });

    if (activeSessionId === staleSessionId) {
      setActiveSessionId(null);
    }

    setPendingUserMessage(null);
    setStreamState(initialChatStreamState);
    setAutoFollowConversation(true);

    void queryClient.invalidateQueries({
      queryKey: ["chat", "sessions"],
    });
  }, [activeSessionId, queryClient, selectedSessionId, sessionNotFound, setActiveSessionId]);

  useEffect(() => {
    const container = messagesContainerRef.current;

    if (!container || !autoFollowConversation) {
      return;
    }

    const frameId = window.requestAnimationFrame(() => {
      container.scrollTo({
        top: container.scrollHeight,
        behavior: "auto",
      });
    });

    return () => {
      window.cancelAnimationFrame(frameId);
    };
  }, [
    autoFollowConversation,
    messages.length,
    pendingUserMessage,
    selectedSessionId,
    streamState.content,
    streamState.status,
  ]);

  const completed = streamState.completed;
  const streamQuestion =
    pendingUserMessage ?? messages[messages.findIndex((message) => message.id === streamMessageId) - 1]?.content;
  // buffer_after_validation: the answer only appears once message.completed arrives, in one piece.
  const streamBlock = (
    <>
      {streamingActive ? <WaitingLine /> : null}
      {streamState.status === "completed" && completed !== null ? (
        <AnswerCard
          animate
          content={streamState.content}
          question={streamQuestion}
          citations={streamState.citations}
          citationMap={citationView.streamMap}
          groundingStatus={completed.grounding_status}
          segments={completed.segments ?? null}
          suggestions={completed.suggestions ?? null}
          onAsk={askSuggestion}
          onCitationClick={focusCitation}
          feedback={ratings[completed.message_id] ?? null}
          onFeedback={feedbackOn(completed.message_id)}
        />
      ) : null}
      {streamState.status === "error" && streamState.error && selectedSessionId && !sessionNotFound ? (
        <ErrorState
          title={
            streamState.error.code === "CHAT_GENERATION_IN_PROGRESS"
              ? "Chưa gửi được câu hỏi"
              : "Không nhận được câu trả lời"
          }
          message={errorText(streamState.error.code, streamState.error.message)}
        />
      ) : null}
      {streamState.status === "cancelled" ? <p className="text-center text-xs text-muted">{CANCELLED_NOTE}</p> : null}
    </>
  );
  const streamInPlace = streamMessageId !== null && messages.some((message) => message.id === streamMessageId);
  const showPendingQuestion =
    pendingUserMessage !== null && !messages.some((message) => message.id === streamState.userMessageId);
  const sessionTitle = selectedSessionId
    ? (sessions.find((session) => session.id === selectedSessionId)?.title ?? UNTITLED_SESSION)
    : "Cuộc trò chuyện mới";

  const sessionList = (
    <>
      {sessionsQuery.isLoading ? <LoadingState label="Đang tải danh sách" /> : null}
      {sessionsQuery.isError ? (
        <ErrorState
          title="Không tải được danh sách"
          error={sessionsQuery.error}
          onRetry={() => void sessionsQuery.refetch()}
        />
      ) : null}
      {!sessionsQuery.isLoading && !sessionsQuery.isError && sessions.length === 0 ? (
        <p className="px-2 py-4 text-[13px] text-muted">Chưa có cuộc trò chuyện nào.</p>
      ) : null}
      {sessions.map((session) => {
        const isSelected = selectedSessionId === session.id;
        const title = session.title ?? UNTITLED_SESSION;
        const answering = activeAnswer?.session_id === session.id || (streamingActive && isSelected);
        const deleteDisabled = deleteSessionMutation.isPending || answering;

        return (
          <div
            key={session.id}
            className={clsx(
              "mb-0.5 flex items-stretch rounded-token text-sm transition",
              isSelected ? "bg-accent/10" : "hover:bg-canvas",
            )}
          >
            <button
              type="button"
              className="min-w-0 flex-1 px-2.5 py-2 text-left"
              aria-current={isSelected ? "true" : undefined}
              onClick={() => {
                setActiveSessionId(session.id);
                setDrawer(null);
              }}
            >
              <span
                className={clsx(
                  "block truncate",
                  isSelected ? "font-medium text-accent-strong" : "text-ink/80",
                )}
              >
                {title}
              </span>
              <span className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
                {session.message_count} tin nhắn
                {answering ? <Badge tone="accent">Đang trả lời…</Badge> : null}
              </span>
            </button>

            <button
              type="button"
              className="flex w-9 shrink-0 items-center justify-center rounded-token text-muted transition hover:text-danger disabled:cursor-not-allowed disabled:opacity-40"
              disabled={deleteDisabled}
              title={
                answering
                  ? "Dừng câu trả lời đang chạy trước khi xóa cuộc trò chuyện này"
                  : "Xóa cuộc trò chuyện"
              }
              aria-label={`Xóa ${title}`}
              onClick={() => {
                setDrawer(null); // the modal drawer would cover the confirmation
                setSessionToDelete(session);
              }}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </>
  );

  return (
    <div className="grid h-full grid-cols-1 grid-rows-[minmax(0,1fr)] md:grid-cols-[14rem_minmax(0,1fr)] xl:grid-cols-[14rem_minmax(0,1fr)_20rem]">
      <h1 className="sr-only">Trò chuyện</h1>

      {sessionsInDrawer ? null : (
        <section
          aria-label="Danh sách cuộc trò chuyện"
          className="flex min-h-0 flex-col border-r border-border/70 bg-surface"
        >
          <div className="flex items-center justify-between gap-2 px-4 py-4">
            <h2 className="text-sm font-semibold">Cuộc trò chuyện</h2>
            <button
              type="button"
              className="flex h-8 w-8 items-center justify-center rounded-token border border-border/70 text-ink transition hover:bg-canvas disabled:opacity-50"
              onClick={() => void startNewSession()}
              disabled={createSessionMutation.isPending}
              aria-label="Cuộc trò chuyện mới"
              title="Cuộc trò chuyện mới"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div className="app-scrollbar relative min-h-0 flex-1 overflow-y-auto px-2 pb-3">{sessionList}</div>
        </section>
      )}

      <section
        aria-label="Cuộc trò chuyện"
        className="flex min-h-0 min-w-0 flex-col overflow-hidden bg-canvas"
      >
        <header className="flex shrink-0 items-center gap-3 border-b border-border/70 bg-surface px-5 py-3 sm:px-7 md:py-4">
          {sessionsInDrawer ? (
            <button
              type="button"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-token border border-border/70 text-ink transition hover:bg-canvas"
              onClick={() => setDrawer("sessions")}
              aria-haspopup="dialog"
              aria-label="Danh sách cuộc trò chuyện"
              title="Danh sách cuộc trò chuyện"
            >
              <MessagesSquare className="h-4 w-4" aria-hidden="true" />
            </button>
          ) : null}
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-[15px] font-semibold">{sessionTitle}</h2>
            <p className="truncate text-xs text-muted">Chỉ trả lời từ tài liệu bạn được phép xem</p>
          </div>
          {citationsInDrawer ? (
            <button
              type="button"
              className="flex h-10 shrink-0 items-center rounded-token border border-border/70 px-3 text-[13px] font-medium text-ink transition hover:bg-canvas"
              onClick={() => setDrawer("citations")}
              aria-haspopup="dialog"
            >
              Trích dẫn ({citationView.items.length})
            </button>
          ) : null}
        </header>

        <div
          ref={messagesContainerRef}
          className="app-scrollbar relative min-h-0 flex-1 overflow-y-auto overscroll-contain"
          aria-live="polite"
          onScroll={(event) => {
            const container = event.currentTarget;
            const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight;
            setAutoFollowConversation(distanceFromBottom <= 96);
          }}
        >
          <div className="mx-auto flex w-full max-w-[760px] flex-col gap-5 px-5 py-7 sm:px-7">
            {sessionQuery.isLoading && selectedSessionId ? <LoadingState label="Đang tải tin nhắn" /> : null}
            {sessionQuery.isError && selectedSessionId && !sessionNotFound ? (
              <ErrorState
                title="Không tải được cuộc trò chuyện"
                error={sessionQuery.error}
                onRetry={() => void sessionQuery.refetch()}
              />
            ) : null}
            {!sessionQuery.isLoading && !selectedSessionId && !pendingUserMessage ? (
              <EmptyState
                title="Bắt đầu cuộc trò chuyện"
                description="Đặt câu hỏi về chính sách, quy trình nội bộ trong tài liệu bạn được phép xem."
              />
            ) : null}
            {!sessionQuery.isLoading &&
            selectedSessionId &&
            messages.length === 0 &&
            !pendingUserMessage &&
            streamState.status === "idle" ? (
              <EmptyState title="Chưa có tin nhắn" description="Hỏi về tài liệu bạn được phép xem." />
            ) : null}

            {messages.map((message, index) =>
              message.role === "USER" ? (
                <UserBubble key={message.id} content={message.content} />
              ) : message.id === streamMessageId && isRunning(message.status) ? (
                <div key={message.id} className="contents">
                  {streamBlock}
                </div>
              ) : (
                <HistoryAnswer
                  key={message.id}
                  message={message}
                  question={messages[index - 1]?.content}
                  citationMap={citationView.byMessage.get(message.id)}
                  onAsk={askSuggestion}
                  onCitationClick={focusCitation}
                  feedback={ratings[message.id] ?? message.my_feedback ?? null}
                  onFeedback={feedbackOn(message.id)}
                />
              ),
            )}
            {showPendingQuestion ? <UserBubble content={pendingUserMessage} /> : null}
            {streamInPlace ? null : streamBlock}
          </div>
        </div>

        <form
          className="shrink-0 px-5 pb-5 pt-3 sm:px-7"
          onSubmit={(event) => {
            event.preventDefault();
            void sendMessage();
          }}
        >
          <div className="mx-auto flex w-full max-w-[760px] items-end gap-2 rounded-xl border border-border bg-surface p-2 pl-4 transition focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/15">
            <label htmlFor="chat-composer" className="sr-only">
              Câu hỏi
            </label>
            <textarea
              ref={composerRef}
              id="chat-composer"
              rows={1}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Hỏi về chính sách, quy trình nội bộ…"
              aria-describedby={draftLength > COUNTER_FROM ? "chat-composer-count" : undefined}
              aria-invalid={questionTooLong || undefined}
              onKeyDown={(event) => {
                if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
                  event.preventDefault();
                  void sendMessage();
                }
              }}
              className="max-h-40 min-h-10 flex-1 resize-none self-center bg-transparent py-2 text-sm text-ink outline-none [field-sizing:content] placeholder:text-muted focus-visible:outline-none disabled:opacity-60"
            />
            {streamingActive || stopTarget ? (
              <button
                type="button"
                className="flex h-10 shrink-0 items-center gap-2 rounded-token border border-border px-3 text-sm text-ink transition hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-50"
                // BR-17: the only way to stop an answer, at any stage of it.
                disabled={stopRequested || cancelling}
                onClick={() => {
                  stopUnsentRef.current = true;
                  setStopRequested(true);
                }}
              >
                <Square className="h-4 w-4" aria-hidden="true" />
                {stopRequested || cancelling ? "Đang dừng…" : "Dừng"}
              </button>
            ) : null}
            <button
              type="submit"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-token bg-accent text-accent-contrast transition hover:bg-accent-strong disabled:cursor-not-allowed disabled:opacity-40"
              disabled={!draft.trim() || answerRunning || questionTooLong}
              aria-label="Gửi câu hỏi"
              aria-describedby="chat-composer-hint"
              title="Gửi câu hỏi"
            >
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <div className="mx-auto mt-2 flex w-full max-w-[760px] items-start justify-between gap-3 text-xs">
            <p id="chat-composer-hint" className={questionTooLong ? "text-danger" : "text-muted"}>
              {questionTooLong ? (
                `Câu hỏi dài hơn ${formatCount(MAX_QUESTION_CHARACTERS)} ký tự, mức tối đa máy chủ tìm được trong tài liệu. Hãy rút gọn rồi gửi.`
              ) : runningElsewhere ? (
                <>
                  Một câu ở cuộc trò chuyện khác đang được trả lời. Gửi được khi câu đó xong.{" "}
                  <button
                    type="button"
                    className="font-medium text-accent underline-offset-2 hover:underline"
                    onClick={() => setActiveSessionId(activeAnswer.session_id)}
                  >
                    Mở cuộc trò chuyện đó
                  </button>
                </>
              ) : answerRunning ? (
                "Đang trả lời câu trước. Gửi được khi câu đó xong hoặc sau khi bấm Dừng."
              ) : (
                "Ctrl + Enter để gửi. Câu trả lời chỉ hiện sau khi đã kiểm tra nguồn."
              )}
            </p>
            {draftLength > COUNTER_FROM ? (
              <span
                id="chat-composer-count"
                className={clsx("shrink-0 tabular-nums", questionTooLong ? "font-semibold text-danger" : "text-muted")}
              >
                {formatCount(draftLength)} / {formatCount(MAX_QUESTION_CHARACTERS)}
              </span>
            ) : null}
          </div>
        </form>
      </section>

      {citationsInDrawer ? null : <CitationPanel items={citationView.items} selectedOrder={selectedOrder} />}

      <Drawer open={sessionsInDrawer && drawer === "sessions"} title="Cuộc trò chuyện" onClose={() => setDrawer(null)}>
        <Button
          type="button"
          variant="secondary"
          className="mb-3 w-full"
          loading={createSessionMutation.isPending}
          onClick={() => void startNewSession()}
          icon={<Plus className="h-4 w-4" aria-hidden="true" />}
        >
          Cuộc trò chuyện mới
        </Button>
        {sessionList}
      </Drawer>
      <Drawer open={citationsInDrawer && drawer === "citations"} title="Trích dẫn" onClose={() => setDrawer(null)}>
        <div className="flex flex-col gap-3.5">
          <CitationList items={citationView.items} selectedOrder={selectedOrder} />
        </div>
      </Drawer>

      <ConfirmDialog
        open={sessionToDelete !== null}
        title="Xóa cuộc trò chuyện?"
        message={`"${sessionToDelete?.title ?? UNTITLED_SESSION}" và toàn bộ tin nhắn của nó sẽ bị xóa vĩnh viễn.`}
        confirmLabel="Xóa"
        loading={deleteSessionMutation.isPending}
        onCancel={() => setSessionToDelete(null)}
        onConfirm={() => sessionToDelete && deleteSessionMutation.mutate(sessionToDelete.id)}
      />
    </div>
  );
}

function UserBubble({ content }: { content: string }) {
  return (
    <p className="max-w-[80%] self-end whitespace-pre-wrap rounded-[12px_12px_4px_12px] bg-ink px-4 py-3 text-sm leading-6 text-surface">
      {content}
    </p>
  );
}

/** An answer from the session's history, by its BR-17 status. */
function HistoryAnswer({
  message,
  question,
  citationMap,
  onAsk,
  onCitationClick,
  feedback,
  onFeedback,
}: {
  message: ChatMessage;
  question: string | undefined;
  citationMap: Map<number, number> | undefined;
  onAsk: ((question: string) => void) | undefined;
  onCitationClick: (globalOrder: number) => void;
  feedback: MyFeedback | null;
  onFeedback: SendFeedback;
}) {
  if (isRunning(message.status)) {
    return <WaitingLine />;
  }
  if (message.status === "FAILED") {
    const reason = errorText(message.error_code ?? "CHAT_GENERATION_FAILED", "Không hoàn tất được câu trả lời.");
    return <ErrorState title="Không nhận được câu trả lời" message={reason} />;
  }
  if (message.status === "CANCELLED") {
    return <p className="text-center text-xs text-muted">{CANCELLED_NOTE}</p>;
  }
  return (
    <AnswerCard
      content={message.content}
      question={question}
      citations={message.citations}
      citationMap={citationMap}
      groundingStatus={message.grounding_status ?? null}
      segments={message.segments ?? null}
      suggestions={message.suggestions ?? null}
      onAsk={onAsk}
      createdAt={message.created_at}
      onCitationClick={onCitationClick}
      feedback={feedback}
      onFeedback={onFeedback}
    />
  );
}

function WaitingLine() {
  // BR-17: while it works the server sends only status events, no partial content: one status line.
  return (
    <div
      role="status"
      className="fade-up flex max-w-[520px] items-center gap-3 rounded-xl border border-border/70 bg-surface px-4 py-3.5"
    >
      <span
        className="h-3.5 w-3.5 shrink-0 animate-spin rounded-full border-2 border-border border-t-accent"
        aria-hidden="true"
      />
      <span className="text-sm font-medium">Đang tìm trong tài liệu…</span>
    </div>
  );
}
