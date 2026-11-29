import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { apiClient } from "../../api/client";
import { errorText } from "../../api/errors";
import { useToast } from "../../components/feedback/ToastProvider";
import { useRunningAnswers } from "./runningAnswers";

/**
 * GET /chat/active is polled this often while an answer runs, and not at all otherwise
 * (docs/ui/FRONTEND_ARCHITECTURE.md, "Background answers": why polling, not a background SSE).
 */
export const ACTIVE_POLL_MS = 4_000;

export const activeAnswersQuery = queryOptions({
  queryKey: ["chat", "active"],
  queryFn: () => apiClient.chat.active(),
});

export function chatSessionQuery(sessionId: string) {
  return queryOptions({
    queryKey: ["chat", "session", sessionId],
    queryFn: () => apiClient.chat.session(sessionId, { message_page: 1, message_page_size: 100 }),
  });
}

/**
 * BR-17, in AppShell (every signed-in page): polls GET /chat/active while it lists an answer. When an
 * answer leaves the list, the chat caches are refreshed, and unless its session is on screen a toast
 * says how it ended, with a button that opens that session. The toasts go when AppShell unmounts
 * (logout), and one whose lookup outlives the user is never shown.
 */
export function useAnswerNotifications(): void {
  const runningAnswers = useRunningAnswers();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { pushToast, dismissToast } = useToast();
  const { data, refetch } = useQuery({
    ...activeAnswersQuery,
    refetchInterval: (query) => (query.state.data?.data.length ? ACTIVE_POLL_MS : false),
  });
  const listed = useRef(new Map<string, string>());
  const toastIds = useRef<string[]>([]);

  // A question sent just before leaving the chat page starts the poll from here.
  useEffect(() => {
    void refetch({ cancelRefetch: false });
  }, [pathname, refetch]);

  useEffect(() => {
    const ids = toastIds.current;
    return () => ids.forEach(dismissToast);
  }, [dismissToast]);

  useEffect(() => {
    if (!data) {
      return;
    }
    const ended = [...listed.current].filter(([messageId]) => !data.data.some((item) => item.message_id === messageId));
    listed.current = new Map(data.data.map((item) => [item.message_id, item.session_id]));

    const announce = async (messageId: string, sessionId: string) => {
      runningAnswers.remove(messageId);
      void queryClient.invalidateQueries({ queryKey: ["chat", "sessions"] });
      if (runningAnswers.viewingSession() === sessionId) {
        void queryClient.invalidateQueries({ queryKey: ["chat", "session", sessionId] });
        return; // the chat page shows how it ended
      }
      const generation = runningAnswers.generation();
      const detail = await queryClient.fetchQuery({ ...chatSessionQuery(sessionId), staleTime: 0 }).catch(() => null);
      if (!detail || generation !== runningAnswers.generation() || runningAnswers.viewingSession() === sessionId) {
        return;
      }
      const message = detail.data.messages.find((item) => item.id === messageId);
      const action = {
        label: "Mở cuộc trò chuyện",
        onClick: () => navigate(`/chat?session=${encodeURIComponent(sessionId)}`),
      };
      if (message?.status === "FAILED") {
        const reason = errorText(message.error_code ?? "CHAT_GENERATION_FAILED", "Không hoàn tất được câu trả lời.");
        toastIds.current.push(pushToast({ tone: "error", title: "Không nhận được câu trả lời", message: reason, action }));
      } else if ((message?.status ?? "COMPLETED") === "COMPLETED") {
        // shortcut: only the first 100 messages are read, so an answer past them counts as done; read its page when sessions get that long.
        toastIds.current.push(pushToast({ tone: "success", title: "Đã có câu trả lời", action }));
      }
    };
    for (const [messageId, sessionId] of ended) {
      void announce(messageId, sessionId);
    }
  }, [data, navigate, pushToast, queryClient, runningAnswers]);
}
