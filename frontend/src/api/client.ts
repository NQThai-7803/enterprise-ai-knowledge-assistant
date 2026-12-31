import { appConfig } from "../lib/config";
import { parseApiError } from "./errors";
import {
  clearStoredTokens,
  getAccessToken,
  getRefreshToken,
  setStoredTokens,
} from "./tokenStore";
import type {
  ActiveChatAnswer,
  AdminSystemResponse,
  AuditLogListResponse,
  AuthenticatedUser,
  ChatAnswerResponse,
  ChatCancelResult,
  ChatSessionDetail,
  ChatSessionSummary,
  DataResponse,
  Department,
  DocumentAccessScope,
  DocumentLifecycleStatus,
  DocumentItem,
  DocumentPermission,
  DocumentPermissionLevel,
  DocumentStatusResponse,
  Feedback,
  FeedbackRating,
  FeedbackReportItem,
  FeedbackSummaryItem,
  HealthLiveResponse,
  HealthReadyResponse,
  ListResponse,
  TokenPairData,
  UploadLimits,
  User,
  UserRole,
} from "./types";

type QueryPrimitive = string | number | boolean | null | undefined;
type QueryParams = Record<string, QueryPrimitive>;

interface ApiRequestOptions extends Omit<RequestInit, "body" | "headers"> {
  auth?: boolean;
  body?: unknown;
  formData?: FormData;
  headers?: HeadersInit;
  query?: QueryParams;
  skipRefresh?: boolean;
  timeoutMs?: number;
  /** Sends with XMLHttpRequest and reports the share of the body sent, 0 to 1. */
  onUploadProgress?: (sent: number) => void;
}

interface DownloadResponse {
  blob: Blob;
  filename: string | null;
}

let refreshPromise: Promise<TokenPairData> | null = null;
const ACCESS_TOKEN_REFRESH_SKEW_SECONDS = 30;

export const apiClient = {
  auth: {
    login(payload: { email: string; password: string }) {
      return request<DataResponse<TokenPairData>>("/auth/login", {
        method: "POST",
        auth: false,
        body: payload,
      });
    },
    refresh(refreshToken: string) {
      return request<DataResponse<TokenPairData>>("/auth/refresh", {
        method: "POST",
        auth: false,
        skipRefresh: true,
        body: { refresh_token: refreshToken },
      });
    },
    logout(refreshToken: string) {
      return request<void>("/auth/logout", {
        method: "POST",
        body: { refresh_token: refreshToken },
      });
    },
    me() {
      return request<DataResponse<AuthenticatedUser>>("/auth/me");
    },
  },
  users: {
    list(query: {
      page?: number;
      page_size?: number;
      search?: string;
      role?: UserRole;
      department_id?: string;
      is_active?: boolean;
    }) {
      return request<ListResponse<User>>("/users", { query });
    },
    create(payload: {
      email: string;
      full_name: string;
      password: string;
      role: UserRole;
      department_id?: string | null;
    }) {
      return request<DataResponse<User>>("/users", { method: "POST", body: payload });
    },
    update(
      userId: string,
      payload: Partial<{
        email: string;
        full_name: string;
        role: UserRole;
        department_id: string | null;
        is_active: boolean;
      }>,
    ) {
      return request<DataResponse<User>>(`/users/${userId}`, {
        method: "PATCH",
        body: payload,
      });
    },
    deactivate(userId: string) {
      return request<void>(`/users/${userId}`, { method: "DELETE" });
    },
  },
  departments: {
    list(query: { page?: number; page_size?: number; search?: string }) {
      return request<ListResponse<Department>>("/departments", { query });
    },
    create(payload: { name: string; code: string; description?: string | null }) {
      return request<DataResponse<Department>>("/departments", {
        method: "POST",
        body: payload,
      });
    },
    update(
      departmentId: string,
      payload: Partial<{ name: string; code: string; description: string | null }>,
    ) {
      return request<DataResponse<Department>>(`/departments/${departmentId}`, {
        method: "PATCH",
        body: payload,
      });
    },
    delete(departmentId: string) {
      return request<void>(`/departments/${departmentId}`, { method: "DELETE" });
    },
  },
  documents: {
    list(query: {
      page?: number;
      page_size?: number;
      search?: string;
      status?: string;
      access_scope?: DocumentAccessScope;
      department_id?: string;
    }) {
      return request<ListResponse<DocumentItem>>("/documents", { query });
    },
    detail(documentId: string) {
      return request<DataResponse<DocumentItem>>(`/documents/${documentId}`);
    },
    status(documentId: string) {
      return request<DataResponse<DocumentStatusResponse>>(`/documents/${documentId}/status`);
    },
    /** Only a FAILED document, and only for a caller whose status says `can_reprocess`. */
    reprocess(documentId: string) {
      return request<DataResponse<DocumentStatusResponse>>(`/documents/${documentId}/reprocess`, { method: "POST" });
    },
    /** BR-19 (T05): the limits the upload enforces. Admin and Manager only. */
    uploadLimits() {
      return request<DataResponse<UploadLimits>>("/documents/upload-limits");
    },
    upload(payload: {
      file: File;
      title: string;
      description?: string | null;
      access_scope: DocumentAccessScope;
      department_id?: string | null;
      /** BR-1 optional form fields (API_SPEC §7). */
      document_code?: string | null;
      document_version?: string | null;
      effective_from?: string | null;
      effective_to?: string | null;
      lifecycle_status?: DocumentLifecycleStatus | null;
      supersedes_document_id?: string | null;
      onProgress?: (sent: number) => void;
      signal?: AbortSignal;
    }) {
      const formData = new FormData();
      formData.append("file", payload.file);
      formData.append("title", payload.title);
      formData.append("access_scope", payload.access_scope);
      if (payload.description) {
        formData.append("description", payload.description);
      }
      if (payload.department_id) {
        formData.append("department_id", payload.department_id);
      }
      for (const field of [
        "document_code",
        "document_version",
        "effective_from",
        "effective_to",
        "lifecycle_status",
        "supersedes_document_id",
      ] as const) {
        const value = payload[field];
        if (value) {
          formData.append(field, value);
        }
      }
      return request<DataResponse<DocumentItem>>("/documents/upload", {
        method: "POST",
        formData,
        timeoutMs: 120_000,
        onUploadProgress: payload.onProgress ?? (() => undefined),
        signal: payload.signal,
      });
    },
    update(
      documentId: string,
      payload: Partial<{
        title: string;
        description: string | null;
        access_scope: DocumentAccessScope;
        department_id: string | null;
      }>,
    ) {
      return request<DataResponse<DocumentItem>>(`/documents/${documentId}`, {
        method: "PATCH",
        body: payload,
      });
    },
    delete(documentId: string) {
      return request<void>(`/documents/${documentId}`, { method: "DELETE" });
    },
    download(documentId: string) {
      return download(`/documents/${documentId}/download`);
    },
    /** BR-2: same bytes and access rules as download, served inline for the viewer. */
    preview(documentId: string) {
      return download(`/documents/${documentId}/preview`);
    },
    permissions(documentId: string) {
      return request<DataResponse<DocumentPermission[]>>(`/documents/${documentId}/permissions`);
    },
    grantPermission(
      documentId: string,
      payload: {
        user_id?: string | null;
        department_id?: string | null;
        permission: DocumentPermissionLevel;
      },
    ) {
      return request<DataResponse<DocumentPermission>>(`/documents/${documentId}/permissions`, {
        method: "POST",
        body: payload,
      });
    },
    updatePermission(
      documentId: string,
      permissionId: string,
      payload: { permission: DocumentPermissionLevel },
    ) {
      return request<DataResponse<DocumentPermission>>(
        `/documents/${documentId}/permissions/${permissionId}`,
        { method: "PATCH", body: payload },
      );
    },
    revokePermission(documentId: string, permissionId: string) {
      return request<void>(`/documents/${documentId}/permissions/${permissionId}`, {
        method: "DELETE",
      });
    },
  },
  chat: {
    listSessions(query: { page?: number; page_size?: number; include_archived?: boolean }) {
      return request<ListResponse<ChatSessionSummary>>("/chat/sessions", { query });
    },
    createSession(payload: { title?: string | null }) {
      return request<DataResponse<ChatSessionSummary>>("/chat/sessions", {
        method: "POST",
        body: payload,
      });
    },
    session(sessionId: string, query?: { message_page?: number; message_page_size?: number }) {
      return request<DataResponse<ChatSessionDetail>>(`/chat/sessions/${sessionId}`, { query });
    },
    deleteSession(sessionId: string) {
      return request<void>(`/chat/sessions/${sessionId}`, {
        method: "DELETE",
      });
    },
    sendMessage(sessionId: string, payload: { content: string }) {
      return request<DataResponse<ChatAnswerResponse>>(`/chat/sessions/${sessionId}/messages`, {
        method: "POST",
        body: payload,
        timeoutMs: 150_000,
      });
    },
    /** BR-17: the answer still running, if any (at most one per user). */
    active() {
      return request<{ data: ActiveChatAnswer[]; meta: null }>("/chat/active");
    },
    /** BR-17: the only way to stop an answer; idempotent. */
    cancel(messageId: string) {
      return request<DataResponse<ChatCancelResult>>(`/chat/messages/${messageId}/cancel`, { method: "POST" });
    },
  },
  feedback: {
    upsert(messageId: string, payload: { rating: FeedbackRating; reason?: string | null }) {
      return request<DataResponse<Feedback>>(`/messages/${messageId}/feedback`, {
        method: "PUT",
        body: payload,
      });
    },
    list(query: {
      page?: number;
      page_size?: number;
      rating?: FeedbackRating;
      department_id?: string;
      user_id?: string;
      date_from?: string;
      date_to?: string;
    }) {
      return request<ListResponse<FeedbackReportItem>>("/feedback", { query });
    },
    /** T06: counts per Department, the only feedback a Manager may read. */
    summary() {
      return request<{ data: FeedbackSummaryItem[]; meta: null }>("/feedback/summary");
    },
  },
  audit: {
    list(query: {
      page?: number;
      page_size?: number;
      event_type?: string;
      outcome?: "SUCCESS" | "FAILURE";
      actor_user_id?: string;
      target_type?: string;
      target_id?: string;
      request_id?: string;
      error_code?: string;
      date_from?: string;
      date_to?: string;
    }) {
      return request<AuditLogListResponse>("/audit-logs", { query });
    },
  },
  admin: {
    /** BR-8: Admin only (Manager and Staff get 403); version, health and providers in one call. */
    system() {
      return request<DataResponse<AdminSystemResponse>>("/admin/system");
    },
  },
  health: {
    live() {
      return request<HealthLiveResponse>("/health/live", { auth: false, apiPrefix: false });
    },
    ready() {
      return request<HealthReadyResponse>("/health/ready", { auth: false, apiPrefix: false });
    },
  },
};

async function request<T>(
  path: string,
  options: ApiRequestOptions & { apiPrefix?: boolean } = {},
): Promise<T> {
  const {
    auth = true,
    body,
    formData,
    headers,
    query,
    skipRefresh = false,
    timeoutMs = 30_000,
    apiPrefix = true,
    onUploadProgress,
    ...requestInit
  } = options;

  if (onUploadProgress && !skipRefresh) {
    await ensureFreshAccessToken(); // an expired token would cost sending the whole file twice
  }
  const url = buildUrl(path, query, apiPrefix);
  const init = {
    ...requestInit,
    headers: buildHeaders({ auth, headers, hasJsonBody: body !== undefined, hasFormData: !!formData }),
    body: formData ?? (body !== undefined ? JSON.stringify(body) : undefined),
    timeoutMs,
  };
  const response = await (onUploadProgress ? sendWithProgress(url, init, onUploadProgress) : fetchWithTimeout(url, init));

  if (response.ok) {
    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  }

  if (auth && response.status === 401 && !skipRefresh) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return request<T>(path, { ...options, skipRefresh: true });
    }
  }

  throw await parseApiError(response);
}

async function download(path: string): Promise<DownloadResponse> {
  await ensureFreshAccessToken();
  const response = await fetchWithTimeout(buildUrl(path, undefined, true), {
    method: "GET",
    headers: buildHeaders({ auth: true }),
    timeoutMs: 120_000,
  });
  if (!response.ok) {
    throw await parseApiError(response);
  }
  return {
    blob: await response.blob(),
    filename: filenameFromDisposition(response.headers.get("Content-Disposition")),
  };
}

export async function ensureFreshAccessToken(): Promise<boolean> {
  const accessToken = getAccessToken();
  if (accessToken && !isAccessTokenExpired(accessToken)) {
    return true;
  }
  return refreshAccessToken();
}

export async function refreshAccessToken(): Promise<boolean> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    clearStoredTokens();
    window.dispatchEvent(new CustomEvent("auth:expired"));
    return false;
  }

  refreshPromise ??= apiClient.auth
    .refresh(refreshToken)
    .then((response) => {
      // Compare-and-set: tokens cleared or replaced while this ran (a logout, another sign-in) stay
      // as they are, and these new tokens are dropped.
      if (getRefreshToken() === refreshToken) {
        setStoredTokens({
          accessToken: response.data.access_token,
          refreshToken: response.data.refresh_token,
        });
      }
      return response.data;
    })
    .finally(() => {
      refreshPromise = null;
    });

  try {
    const refreshed = await refreshPromise;
    return getRefreshToken() === refreshed.refresh_token;
  } catch {
    // Same rule on failure: only the session that sent this refresh ends, never a newer one.
    if (getRefreshToken() === refreshToken) {
      clearStoredTokens();
      window.dispatchEvent(new CustomEvent("auth:expired"));
    }
    return false;
  }
}

export function isAccessTokenExpired(
  token: string,
  nowSeconds = Math.floor(Date.now() / 1000),
  skewSeconds = ACCESS_TOKEN_REFRESH_SKEW_SECONDS,
): boolean {
  const payload = decodeJwtPayload(token);
  if (typeof payload?.exp !== "number") {
    return false;
  }
  return payload.exp <= nowSeconds + skewSeconds;
}

function decodeJwtPayload(token: string): { exp?: unknown } | null {
  const payload = token.split(".")[1];
  if (!payload) {
    return null;
  }
  try {
    return JSON.parse(base64UrlDecode(payload)) as { exp?: unknown };
  } catch {
    return null;
  }
}

function base64UrlDecode(value: string): string {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const padded = normalized.padEnd(
    normalized.length + ((4 - (normalized.length % 4)) % 4),
    "=",
  );
  return window.atob(padded);
}

function buildHeaders({
  auth,
  headers,
  hasJsonBody = false,
  hasFormData = false,
}: {
  auth: boolean;
  headers?: HeadersInit;
  hasJsonBody?: boolean;
  hasFormData?: boolean;
}): Headers {
  const built = new Headers(headers);
  built.set("Accept", built.get("Accept") ?? "application/json");
  if (hasJsonBody && !hasFormData) {
    built.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getAccessToken();
    if (token) {
      built.set("Authorization", `Bearer ${token}`);
    }
  }
  return built;
}

function buildUrl(path: string, query?: QueryParams, apiPrefix = true): string {
  // An empty base (same-origin build) means the page's own origin.
  const base = appConfig.apiBaseUrl || window.location.origin;
  const url = new URL(`${base}${apiPrefix ? appConfig.apiPrefix : ""}${path}`);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  }
  return url.toString();
}

async function fetchWithTimeout(
  url: string,
  options: RequestInit & { timeoutMs: number },
): Promise<Response> {
  const { timeoutMs, signal, ...requestOptions } = options;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort, { once: true });

  try {
    return await fetch(url, {
      ...requestOptions,
      signal: controller.signal,
    });
  } finally {
    window.clearTimeout(timeout);
    signal?.removeEventListener("abort", onAbort);
  }
}

/**
 * fetch cannot report upload progress; XMLHttpRequest can. Resolves to a Response, so the caller reads
 * the result and errors as it does for fetch. `timeoutMs` is how long nothing may move, not the whole
 * upload: a large file on a slow line takes longer than any fixed limit.
 */
function sendWithProgress(
  url: string,
  { method = "GET", headers, body, signal, timeoutMs }: RequestInit & { timeoutMs: number },
  onProgress: (sent: number) => void,
): Promise<Response> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    let timer = 0;
    const abort = () => xhr.abort();
    const keepWaiting = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        reject(new TypeError("The upload stalled."));
        abort();
      }, timeoutMs);
    };

    xhr.open(method, url);
    new Headers(headers).forEach((value, name) => xhr.setRequestHeader(name, value));
    xhr.upload.onprogress = (event) => {
      keepWaiting();
      if (event.lengthComputable) {
        onProgress(event.loaded / event.total);
      }
    };
    xhr.onload = () => {
      const responseHeaders = new Headers();
      for (const line of xhr.getAllResponseHeaders().trim().split(/[\r\n]+/).filter(Boolean)) {
        const colon = line.indexOf(":");
        responseHeaders.append(line.slice(0, colon), line.slice(colon + 1).trim());
      }
      resolve(new Response(xhr.responseText, { status: xhr.status, headers: responseHeaders }));
    };
    xhr.onerror = () => reject(new TypeError("Failed to send the request."));
    xhr.onabort = () => reject(new DOMException("The upload was aborted.", "AbortError"));
    xhr.onloadend = () => {
      window.clearTimeout(timer);
      signal?.removeEventListener("abort", abort);
    };

    if (signal?.aborted) {
      reject(new DOMException("The upload was aborted.", "AbortError"));
      return;
    }
    signal?.addEventListener("abort", abort, { once: true });
    keepWaiting();
    xhr.send(body as XMLHttpRequestBodyInit | null);
  });
}

function filenameFromDisposition(disposition: string | null): string | null {
  if (!disposition) {
    return null;
  }
  const match = /filename="([^"]+)"/i.exec(disposition);
  return match?.[1] ?? null;
}
