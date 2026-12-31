# Frontend Architecture

## Stack

- Framework: React 18.
- Language: TypeScript strict mode.
- Build tool: Vite.
- Router: React Router.
- Data fetching/cache: TanStack Query.
- Forms: React Hook Form.
- Validation: Zod.
- Styling: Tailwind CSS with CSS variables.
- Icons: lucide-react.
- Tests: Vitest, React Testing Library, Playwright.

## Folder Structure

`frontend/src` is split by app shell, feature areas, shared components, API integration, hooks/lib utilities, styles, and tests.

- `app/`: route tree.
- `layouts/`: authenticated shell.
- `features/`: auth, chat, documents, admin, feedback, audit, system, profile.
- `components/ui`: buttons, fields, badges, panels, states, pagination.
- `components/motion`: controlled decorative motion primitives.
- `components/feedback`: toast and error boundary. Toasts sit at the bottom left as opaque cards whose text meets WCAG AA in both themes. There they cover neither a page title nor the chat's send button. On a phone they span the bottom and cover the composer until closed, or for 5 s (10 s with a button).
- `components/data`: reusable table wrapper.
- `api/`: typed client, standard error mapping, SSE parser/client, token storage.
- `lib/`: config, permissions, formatting.
- `styles/`: design tokens and global CSS.

## Page layout

The chat page fills the viewport and never scrolls as a whole. Only the session list, the messages and the citation panel scroll, each inside itself. The other pages scroll normally.

- `AppShell` gives the column beside the sidebar `h-[100dvh] overflow-hidden` on `/chat`. `main` takes what the mobile bar and the connection notice leave. Below `min-h-[22rem]` (400% zoom) the page scrolls instead of hiding the composer.
- **Every scroller needs `relative`.** `sr-only` text is absolutely positioned: in a scroller without `relative` it escapes and lengthens the page. That is what made the chat page scroll during the pilot (768 px of layout, 1555 px of page).
- Columns by width:

  | Viewport width | Session list | Citations |
  | --- | --- | --- |
  | 1280 px and up | column | column |
  | 768 to 1279 px (1366 px at 125% zoom is 1093) | column | drawer, "Trích dẫn (n)" or a citation number |
  | below 768 px | drawer | drawer |

- A long excerpt (over 180 characters) or title (over 70) is collapsed, with "Xem thêm" / "Thu gọn". The citation opened from an answer shows in full.

## Connection to the API

`AppShell` asks `/health/ready` every 30 s, and every 5 s while it fails. It also asks while the browser is offline (`networkMode: "always"`). On failure every user sees "Mất kết nối tới máy chủ. Hệ thống đang tự thử lại.", which goes away when the API answers. The status dot in the sidebar and the page `/system` are for Admin only; `/admin/system` refuses the other roles as well.

## API Client

The frontend uses one typed API client built on `fetch`. It supports:

- Base URL from `VITE_API_BASE_URL`.
- Bearer access token from session storage.
- JSON requests and multipart upload. The document upload goes through `XMLHttpRequest`, since `fetch` cannot report progress; headers, the one refresh on a 401 and error reading are the same. It gives up when nothing moves for 120 s, not after a fixed total.
- Abort signals and request timeouts.
- Safe standard error parsing into `ApiError`.
- Request id propagation from backend error envelope or `X-Request-ID` header.
- 401 session-expiry event without logging token values.

## SSE Client

Native `EventSource` is not used because the backend contract uses authenticated POST with JSON body. The client uses `fetch`, `ReadableStream`, `TextDecoder`, `AbortController`, and a line-based SSE parser.

The parser handles:

- Chunk boundaries.
- Multiple events per chunk.
- Repeated data lines.
- Comment heartbeats.
- UTF-8 text.
- Malformed JSON rejection.
- Terminal event stop.
- Unknown event names: skipped with a `console.debug` line, never an error, so a backend that adds an event does not break the answer (BR-17).

## Document upload

- The limit comes from `GET /documents/upload-limits` (BR-19, T05), asked once per session. Until it answers, or if it fails, the page uses `appConfig.maxUploadSizeMb` (25, the backend's default). A file over the limit is refused when chosen; a 413 names it too. The page takes PDF, PNG and JPEG by the server's rule (the extension and the MIME type must match); the list is in the page, so it does not read `file_types`.
- The page shows the share sent, then "Máy chủ đang kiểm tra tệp…" until the answer comes.
- The upload goes on when the user opens another page of the app; a toast then tells how it ended, with a button that opens the document. Closing or reloading the tab stops it. A logout aborts it (`runningAnswers.openReader()`).
- The document page asks `GET /documents/{id}/status` every 5 s until processing ends. That API has one status for extraction and embedding, so they are one step (BR-7).
- A failure shows a Vietnamese cause and what to do next, chosen by BR-7's `error_code` (#151): `ENCRYPTED_PDF`, `INVALID_PDF`, `PDF_NO_USABLE_TEXT`, `PDF_PAGE_LIMIT_EXCEEDED`, `DOCUMENT_PROCESSING_INTERRUPTED`; any other code gets the general text. A document that failed before the code existed has `error_code: null`, so its fixed English text is matched instead. The original text is in the tooltip.

## Background answers (BR-17)

Contract: `docs/ui/BR-17-contract.md`, `API_SPEC.md` section 8 ("BR-17 ..."). Since BR-17 the answer runs as a job on the server. The SSE connection only reads its events, so leaving the page no longer stops it.

### Status flow

- `POST .../messages/stream?include_status=true` stores the question and an empty answer as `PENDING` before it streams. The events are `stream.started` (with `message_id` and `user_message_id`), `status` (`PENDING`, `STREAMING`), heartbeats, then one `message.delta` with the whole validated answer, `citations.ready`, the last `status`, and one terminal event.
- The terminal event is `message.completed`, `stream.error` or `stream.cancelled`. While the answer runs there is no partial content, so the page shows one waiting line ("Đang tìm trong tài liệu…"), without the model's name.
- In `GET /chat/sessions/{id}` every message has `status` and `error_code`:
  - `PENDING`/`STREAMING`: the waiting line;
  - `FAILED`: an error with the Vietnamese text of `error_code` (`api/errors.ts`);
  - `CANCELLED`: "Đã dừng câu trả lời trước khi hoàn tất.";
  - `COMPLETED`, or no `status` from an older API: the answer card.

### State outside the routes

- `features/chat/runningAnswers.tsx` holds a `RunningAnswersStore` in a provider next to `QueryClientProvider` (`main.tsx`). It keys each running answer by `message_id`: status, last SSE id, session id and start time.
- The store also holds the open SSE readers' `AbortController`s and the session on screen.
- It is plain data read when needed. The badge and the toasts come from `GET /chat/active`, not from the store.
- A reload starts with an empty store and rebuilds everything from the API: `/chat/active`, then the session history.
- The chosen session is in the URL (`/chat?session=<id>`), so a reload and a toast's button open it. Login still lands on `/chat`, which selects the newest session.

### Leaving and coming back

- **Leaving** the chat page, or opening another session, aborts the fetch: only the reading stops, and the job goes on. The store keeps the last event id.
- **Dừng** is the only way to cancel: `POST /chat/messages/{id}/cancel`. It is enabled for the whole answer, retrieval included. Pressed before the answer has an id, it shows "Đang dừng…" and the cancel goes out, once, when the id comes from `stream.started` or from `/chat/active` (asked every second meanwhile). The status changes at once; the worker stops at its next step, so a question sent right after may wait a few seconds. The open stream then ends with `status CANCELLED` and `stream.cancelled`.
- **Coming back**, after a reload or on a session change, `ChatPage` takes the running answer of the session on screen from `GET /chat/active`. It resumes with `GET /chat/messages/{id}/events`, sending `Last-Event-ID` from the store; after a reload there is none, so the events start over.
- **Snapshot.** When the events have expired, the resume gets one `snapshot`, which is mapped like a terminal event (`streamState.ts`).
- **An answer that completed while the user was away** is read from `GET /chat/sessions/{id}`.
- **One rendering per answer.** The stream's state takes the place of the history's empty `PENDING`/`STREAMING` entry with the same id. Once the history holds that answer finished, it is drawn from the history only, so a refetch during the resume never shows it twice.
- **Highlights.** Citations come unchanged from `message.completed`, the `snapshot` or the history, so `evidence_spans` keep their code-point offsets (BR-15).

### Composer

- While an answer runs, in this session or another, the composer still takes text but Gửi is locked, with a short line under it. When the answer is in another session, that line has a button that opens it.
- A `409 CHAT_GENERATION_IN_PROGRESS` (from another tab, say) puts the question back in the composer and shows "Chưa gửi được câu hỏi" with the code's text, not a generic error.
- The session list shows "Đang trả lời…" on the session whose answer runs, and its delete button stays disabled until the answer ends.
- **Question length.** The limit is the backend's `RETRIEVAL_MAX_QUERY_CHARACTERS` (4000, SEC06-F2), the constant `MAX_QUESTION_CHARACTERS` in `ChatPage.tsx`; keep the two in step.
  - The draft is counted as the backend counts it: code points of the stripped text (`[...text.trim()].length`, like Python's `len()`), so an emoji counts 1, not 2.
  - Past 3,500 a counter shows under the composer ("3.812 / 4.000").
  - Past 4,000 the counter turns red (`text-danger`), Gửi and Ctrl + Enter are locked, and the hint line says why. The text stays editable.
  - A `422 VALIDATION_ERROR` the server still returns (a different limit there, say) is shown as before.

### Signals off the chat page: polling, not a background SSE

`useAnswerNotifications` (in `AppShell`, on every signed-in page) polls `GET /chat/active` every 4 s, and only while the list is not empty. It also looks again on each page change, which picks up a question sent just before the user left.

When an answer leaves the list:

- the chat caches are refreshed;
- if its session is not on screen, the hook reads how the answer ended from `GET /chat/messages/{id}/events`: the terminal event, or the `snapshot` once the events expired. It does not look the answer up in the session's history, whose first page (100 messages) may not hold it. Then it shows a toast:
  - "Đã có câu trả lời", or for `FAILED` "Không nhận được câu trả lời" with the code's text;
  - the toast has a "Mở cuộc trò chuyện" button that opens `/chat?session=<id>`;
- a cancelled answer gets no toast (the user stopped it).

Polling was chosen over a background SSE connection:

- One small JSON request every 4 s, only while an answer runs, is cheap. It needs no reader that outlives the page or has to be resumed after a drop.
- `/chat/active` is already the source of the badge and of the one-answer-per-user rule.
- A toast at most 4 s late is fine for an answer that takes 15-20 s.

### Logout or another user

`useSessionDataReset` clears the store together with `queryClient.clear()`:

- every SSE reader is aborted and the running answers are forgotten;
- the store's generation changes, so a status lookup that began for the previous user shows no toast;
- AppShell dismisses the answer toasts when it unmounts.

The next user sees no badge, toast or content of the previous one. The jobs go on server-side, so when the owner signs in again the answers are in their sessions.

### Known limits

- **Network drop.** If the network drops while an answer is being read, the reader ends with an error ("Không nhận được câu trả lời") and does not resume on its own. The answer still runs on the server. Opening another page and coming back, or reloading, resumes it or shows how it ended. The backend session tracks this in `TASKS.md`.
- **First page only.** The chat page reads the first 100 messages of a session (`message_page_size: 100`), as before BR-17. The toasts do not depend on it.

### Demo script

No step of `DEMO.md` ("Kịch bản 5-7 phút") breaks. Step 2, Q084 (15-19 s), can show BR-17: open Tài liệu while it runs, then wait for the toast "Đã có câu trả lời" and use its button. `DEMO.md` belongs to the backend session, so this is only a suggestion here.

## Auth and RBAC

- Authentication uses `/auth/login`, `/auth/me`, and `/auth/logout`.
- Access tokens are never placed in URLs.
- Role-aware navigation is implemented for usability only; backend authorization remains authoritative.
- Protected routes render access denied instead of calling restricted APIs unnecessarily.

## Production Data Policy

Production screens call real backend APIs. Tests use fake responses or isolated parser/state tests. If a backend endpoint is unavailable, the UI shows an unavailable/error state rather than fake success data.
## Known Dependency Advisory

React Router is pinned to `react-router-dom@7.18.2`. `npm audit --audit-level=high` reports an advisory for React Router RSC/action handling in this version range. The TASK-028 frontend uses SPA routing only and does not enable RSC, server actions, route actions, or SSR redirects. Reassess before enabling those modes or when a clean upstream release is available.

## Feedback page

- Admin: the report from `GET /feedback`, with the rating and department filters, as before.
- Manager: only the two counts of their Department from `GET /feedback/summary` (T06, #137), with the department name from `/auth/me`. `[]` shows 0 and 0. The page never asks a Manager's browser for `GET /feedback`, which answers them 403.

## Answer card: rating and refusal

- 👍 / 👎 sit right under the answer, before its sources. The choice shows at once and is taken back if saving fails.
  - **Size:** icons only (`ThumbsUp` / `ThumbsDown`, 16 px), each in a 32×32 px target.
  - **Accessibility:** named and titled "Hữu ích" / "Chưa hữu ích", with `aria-pressed`.
  - **Chosen:** the icon is filled and coloured: green (`success`, `emerald-400` in the dark theme) or red (`danger`, `rose-400` in the dark theme). The dark-theme tokens are under 3:1 on the dark card. Measured against the card: at least 5.3:1 in both themes, chosen or not.
  - **Press:** the icon bounces (scale 1 → 1.25 → 1, 300 ms; `.rating-pop` in `styles/index.css`) and six dots fly out (`.rating-burst`). A new React key replays it on every press; nothing moves on a reload.
  - **Reduced motion:** the global `prefers-reduced-motion` rule turns every animation off, and the dots rest invisible, so only the colour changes.
- 👎 is saved at once, then an optional note ("Câu trả lời chưa hữu ích ở điểm nào?", up to 1000 characters; labels in `lib/labels.ts` and the tooltips say "Hữu ích" / "Chưa hữu ích" too) goes with a second `PUT /messages/{id}/feedback` as `reason`. The calls run in order. The same rating is never sent again: it would change nothing (BR-18), and an API without BR-18 would erase the note.
- The note box says who reads the note: only an Admin (T06, #137).
- The history's `my_feedback` (BR-18) marks the button after a reload. Ratings given in this tab are kept in the query cache (`answer-ratings`), win over it, and go with the cache when the user changes. A failed save goes back to what was shown before.
- The note follows the server: pressed again, 👎 opens the saved note to edit ("Bỏ qua" sends nothing); another rating drops it, so 👎 then opens empty. Without `my_feedback` (an API before BR-18) no button is marked after a reload, as before.
- A refusal (`NO_ANSWER`) adds static hints for asking again. When the question has four words or more and no Vietnamese diacritic, it also suggests typing them. The check runs in the browser; nothing is sent.
- T10 (`suggestions`, API_SPEC §8): when a refusal has options, up to 4 buttons, "Bạn có muốn hỏi về một trong các mục này không?", replace the static hints; the diacritics hint stays. Each button reads "heading · document title" (`docs/design/clarifying-questions.md`), as plain text, with the heading cut at 80 characters.
  - Pressing one sends its `question` through the normal send path: it shows in the chat, and the draft stays in the composer. Focus moves to the composer, since the options are disabled while an answer runs.
  - The options come from wherever the answer came from: `message.completed`, the BR-17 `snapshot` or the history. The snapshot and the history check each option's document again, so the page shows their list as it is; with none, the static hints come back. There is no flag in the interface: without `RAG_CLARIFY_SUGGESTIONS_ENABLED` the field is `null`.
