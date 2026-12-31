# Frontend Testing

## Commands

```bash
npm install
npm run lint
npm run typecheck
npm run test
npm run test:e2e
npm run build
```

## Current Coverage

Unit and component tests cover:

- API error parser and safe fallback messages.
- Permission helpers.
- SSE parser split chunks, multiple events, unicode JSON escaping, comment heartbeat, terminal flush, malformed JSON rejection; an unknown event is skipped with a debug line and the stream goes on (BR-17).
- POST SSE transport request shape (`?include_status=true`) and terminal event handling; the BR-17 resume `GET /chat/messages/{id}/events` with `Last-Event-ID` in a header (none after a reload), ending at a `snapshot`.
- Chat stream state machine terminal behavior and stale delta handling; BR-17 `stream.started` ids, `status` events and `snapshot` (COMPLETED with segments and evidence spans, FAILED with its code, CANCELLED, still running).
- BR-17 on the page (`features/chat/backgroundAnswers.test.tsx`, fake `fetch`, run through `App`):
  - **Reload.** A reload resumes the running answer and shows it exactly once while the history refetch is held back, and the citation keeps its highlight.
  - **Leaving the page.** Leaving aborts the read but calls no cancel. Coming back resumes after the stored `Last-Event-ID`.
  - **Toasts.** An answer that ends off its session gives a toast whose button opens that session: COMPLETED, or FAILED with the code's text. The outcome is read from the answer's events (terminal event or `snapshot`), including in a session past 100 messages whose first page does not hold the answer. There is no toast while that session is on screen.
  - **Logout.** Logout aborts the readers and empties the store, and the next user sees no badge, toast or content.
  - **409.** `409 CHAT_GENERATION_IN_PROGRESS` gives the question back with the code's text and keeps Gửi locked.
  - **Dừng.** Dừng calls the cancel endpoint without aborting. Pressed before the answer has an id, it sends one cancel when the id is known, and none to the next question if the first one failed.
  - **First question.** A user's first question, which creates the session, keeps its bubble.
  - **Store.** `runningAnswers.test.ts` covers the store itself.
- Question length in the composer (`features/chat/ChatPage.composer.test.tsx`):
  - exactly 4,000 characters can be sent, with surrounding spaces not counted;
  - 4,001 turns the counter red and locks Gửi and Ctrl + Enter, with the reason;
  - an emoji and a character outside the BMP count once;
  - a long pasted text shows the counter only past 3,500, and Gửi comes back once the text is cut to 4,000.

  Each check failed against a mutant: `.length` instead of code points, no strip, Gửi not locked, Ctrl + Enter not guarded.
  - Each of these checks was run against a mutant of the code it guards, and the mutant failed it.
- Answer rating (`AnswerCard.test.tsx`, `backgroundAnswers.test.tsx`): icons only with names and tooltips, a 32×32 target, `aria-pressed`, Enter and Space, the bounce replayed on each press, no second send of the same rating, the optional note (kept when it could not be sent), the choice after visiting another page and after a failed save; BR-18: the saved rating after a reload, the saved note offered when 👎 is pressed again, no note after another rating (from the history or sent in this tab), and a failed save going back to the saved rating.
- Rating icons in a browser (`app.mocked.spec.ts`, Playwright), run with and without reduced motion:
  - 32×32 targets around icons of at most 16 px, the tooltips, Tab, Enter and Space;
  - the bounce and dots run, or with reduced motion do not, and the dots stay invisible;
  - the chosen icon is filled;
  - 4.5:1 or more against the card for both icons, chosen or not, in both themes.
- Refusal hints (`AnswerCard.test.tsx`): under a refusal only; the diacritics hint for four or more unaccented words, not for `đ`, one accented word or NFD text.
- T10 options, with invented documents:
  - `AnswerCard.test.tsx`: they replace the static hints and keep the diacritics hint; at most 4; a label cut at 80 characters; markup shown as text; mouse, Enter and Space; disabled while an answer runs.
  - `streamState.test.ts`: the options of `message.completed` and of a snapshot, including `null`.
  - `backgroundAnswers.test.tsx`: a press sends the option's question, shows it in the chat, keeps the draft and focuses the composer. After a resume, the buttons follow the snapshot's list, then the history's, which drops them below two.
  - `app.mocked.spec.ts` (Playwright): Tab order, a visible focus ring, Enter to send, and AA contrast of the heading and title in both themes.
- Feedback page by role (`FeedbackPage.test.tsx`): Admin keeps the report and filters and never asks for the summary; a Manager sees only the two counts (also 0 and 0 for `[]`), never asks for the rows, and is told why when they have no Department.
- Upload limit (`DocumentUploadPage.test.tsx`): the limit and the size check follow `GET /documents/upload-limits`, and fall back to 25 MB when it fails.
- Shared loading, empty, and error state components.
- The shell by role (`layouts/AppShell.test.tsx`): `/system`, its menu item and the API dot are for Admin only; one notice while the API does not answer, also when the browser is offline, gone once it answers.
- Citation cards (`features/chat/CitationPanel.test.tsx`): long excerpts and titles collapse and expand.

Playwright smoke tests cover:

- Unauthenticated protected-route redirect to login.
- Document upload (`src/test/e2e/upload.mocked.spec.ts`): the browser's own multipart request, no request for a file over the limit, and the processing steps up to "Sẵn sàng". The unit tests (`api/client.test.ts`, `DocumentUploadPage.test.tsx`, `DocumentDetailPage.test.tsx`) cover progress, the 401 refresh, a stalled or aborted upload, leaving the page, a logout, and the causes of a processing failure: by BR-7's `error_code`, which wins over the words, and by the English text when a document has no code.
- Login form client validation before network submission.
- Toasts (`accessibility.qualification.spec.ts`, `layout.mocked.spec.ts`): an opaque card, title and message at 4.5:1 or more in the light and dark themes, clear of the page's `h1`; in the chat at 1366x768, 125% zoom and 1920x1080, clear of the send button and the session title. Checked against the old toast (it covered the title), a translucent one and one at the bottom right (it covered the send button).
- The fixed chat layout (`src/test/e2e/layout.mocked.spec.ts`, long content): at 1366x768, 1920x1080, both at 125% zoom, and a phone, neither the page nor `main` is longer or wider than what it shows, each column scrolls, the composer is on screen and an expanded excerpt does not change that. Also the two drawers (focus, delete confirmation), the connection notice, and a viewport of 341x192 px (400% zoom).

Two rules keep the mocked specs steady on a slow runner:

- **A running answer is a held request.** A mocked SSE that ends with no terminal event is a finished read, so the page drops the waiting question.
  - Keep the route unfulfilled while the test checks the running state, then fulfil it with a terminal event (`message.completed`).
  - Read the request from the held route, not from a list the handler fills.
  - The T10 keyboard test once failed on CI this way.
- **Sizes are layout sizes.** `boundingBox()` includes transforms, such as a card's entry animation, and once gave 31.99998 for a 32 px button. For a target size, use `offsetWidth`/`offsetHeight`, or a computed width for an SVG.

`npm run typecheck` (run by Frontend CI) also type-checks the live specs under `tests/e2e-live` (`tsconfig.e2e-live.json`: Node plus the DOM, for the code they run in the page).

## Backend-Safe Testing

Frontend tests must not call live external LLM providers. Tests use deterministic local streams and fake fetch responses. Browser E2E smoke tests do not require a backend token.

## Secrets in Tests

A failing assertion prints both its received and its expected value: to the terminal, to CI logs and into Playwright's `error-context.md`. So:

- **Never assert on the value of a token, password, secret or cookie**, neither as what `expect()` receives nor as the expected value. Compare only key names (which storage keys exist), a length, or presence: `expect(Boolean(token)).toBe(true)`, `expect(token !== null).toBe(true)`, `expect(token.length).toBeGreaterThan(20)`. Presence matchers do not help on their own: `expect(token).toBeNull()` still prints the token when it fails.
- **Scope:** every test that touches real credentials, that is everything under `frontend/tests/` (live runs against a real backend) and any test that reads a password from the environment. Unit tests under `src/` may compare fixed fake values written in the test itself (e.g. `"new-access"`), because those are not secrets.
- **Enforced by ESLint** for `tests/**` (`no-restricted-syntax` in `frontend/eslint.config.js`; `npm run lint`, which Frontend CI runs). An `expect()` whose subject or expected value is a variable, property, call or storage key named like token, password, secret or cookie fails the lint, awaited or not. The check goes by names, so name a helper after what it returns (`storedAuthKeys()` returns key names, not tokens). `src/test/secretAssertionRule.test.ts` keeps the rule working.
- Live specs keep traces, failure screenshots and videos off. Delete `frontend/test-results/` after a local live run. It is ignored by git and never uploaded: Frontend CI uploads only five summary text files.
- **If a secret was printed anyway:**
  1. Delete the output files.
  2. Revoke the token: `POST /api/v1/auth/logout` with it.
  3. Check that it is now refused.
  4. Report it.

## Future Expansion

When a seeded test backend is available, add E2E coverage for admin user management, manager document permission flow, staff document upload and chat, SSE success/error, citation display, logout/expired session, unauthorized direct route access, and mobile layout checks.
## Live UAT Suite

`npm run test:e2e:live` runs Playwright against a real frontend and backend. It requires `E2E_LIVE=true`, seeded UAT account passwords in environment variables, Docker Compose with `compose.uat.yaml`, PostgreSQL, Redis, API, worker, frontend, and the local deterministic UAT LLM provider.

The suite must not route/intercept API calls to fake responses. It may use backend API requests only for setup verification, ID lookup, and polling asynchronous document processing status.

`tests/e2e-live/smoke.spec.ts` is the redesign's smoke against a real backend, one test per role (staff: answered and refused questions, the opened citation highlights exactly the excerpt's text at the API's `evidence_spans` (BR-15), preview from a citation, no uploader names; manager: upload limited to PRIVATE or the own department, other scopes refused by the API; admin: names, audit filtered by `event_type`, system status), plus a session-boundary test: in one tab, without a reload, a manager loads a PRIVATE document and a chat, logs out, staff signs in, and a MutationObserver checks that no manager text is ever shown, transient frames included. A second session test covers a token refresh racing a logout: staff signs in, the browser clock is set 10 s before the access token's `exp` so the next question starts a real refresh, the server's answer is held until after Đăng xuất, and a reload must open the sign-in page with no `/auth/me` request. Token assertions compare key names only, so a failure never prints a token. `tests/e2e-live/deploy.spec.ts` checks what only shows behind a production build and its reverse proxy (DEMO.md): signing in works from the other loopback host name (`localhost` for a `127.0.0.1` base URL and the reverse) with every API request on the page's own origin (BR-13), SSE events arrive one by one and the stream closes (`stream.started` well before `message.completed`), a token refresh through the proxy keeps the session, the citation excerpts hold no Private Use Area code point (Symbol-font bullets drawn as boxes, BR-14), the cited PDF opens at its page (`?page=N`, `blob:` frame with `#page=N`, `application/pdf`), and a reload on deep routes serves the app for each role. Run it with `PLAYWRIGHT_BASE_URL` set to the proxy origin: `npx playwright test -c playwright.live.config.ts deploy --workers=1`. Run it with `E2E_LIVE=true`, the `UAT_*_PASSWORD` variables, `PLAYWRIGHT_BASE_URL` and `E2E_API_BASE_URL`: `npx playwright test -c playwright.live.config.ts smoke`. Traces, failure screenshots and videos are off in that spec so passwords never reach a file. It runs on Playwright's full Chromium build (`channel: "chromium"`, new headless), which has the PDF viewer the preview needs; the default headless shell shows an empty frame. The answerable question defaults to the public dev item ND-001 and can be changed with `SMOKE_ANSWERABLE_QUESTION`; each chat time (click to answer on screen) is appended to `timings.txt` in `SMOKE_SCREENSHOT_DIR`. `live-acceptance.spec.ts` (ported to the Vietnamese labels) keeps the flows the smoke does not cover. `tests/e2e-live/background-answers.spec.ts` checks BR-17 against the real backend:
  1. ask, open Tài liệu, come back: the whole answer with its citations, once;
  2. ask, leave: the toast "Đã có câu trả lời" and its button open that session;
  3. ask, reload mid-answer: the answer still comes;
  4. ask, log out, the manager signs in: no badge, toast or staff text ever shows (a MutationObserver, until the staff's job has ended and two polls more), and the staff finds the answer after signing in again;
  5. ask, Dừng: the pair is stored `CANCELLED` and a new question goes through.

  Each test notes whether its page change happened while the answer still ran (`br17-mid-flight`) or after it ended (`br17-inconclusive`, which checks the finished path only: report it as such). The unit test `src/app/sessionIsolation.test.tsx` checks the same session boundary with a fake `fetch`: the cache is empty when the next user's first request leaves.

### The interface on Actions, with a fake model

`.github/workflows/ui-smoke.yml` runs `tests/e2e-live/ui-flows.spec.ts` on a throwaway stack: `compose.yaml` and `compose.uat.yaml` with the frontend, the seeded accounts, and the fake model of `fake-openai-provider.mjs`. Start it by hand before a build of the demo; on a pull request it runs only when the smoke itself changes.

- **What it checks:** the Delete button by `can_delete`, a grant to Staff (view level only), Tải xuống with its audit event, the duplicate-code warning, reprocessing a failed document, the help for a failed document with and without the right to fix it, and the label of an answer. Each refusal is checked on the screen and in the API.
- **What it does not check:** the quality of an answer. The model returns fixed sentences.
- **It needs a freshly seeded stack:** the reprocess test turns the seeded failed document into a ready one.
- **The control (2026-12-31), to show that the tests can fail:** the same spec with the interface of the demo tag failed 7 of 7, each at the check it is about; today's interface passed 7 of 7 (`0775a58`, run 53009085262).
  - **Control commit:** `9d345665949a57d1fd02295ade589d3b638358a1`, run 53009085659. It is `0775a58` with `frontend/src` of `100148f` and a push trigger in the workflow; the backend is that of `main` at `a2a6a6a`.
  - Its branch is deleted. The owner keeps the commit, the logs and the screenshots outside the repository. To make it again: `git checkout 100148f -- frontend/src` on top of `0775a58`.

### Run order on the demo stack

Right after `demo.ps1 reset`, run `deploy.spec.ts` **first**, before anything else asks a question, so the SSE check measures a real answer time. Then run `smoke.spec.ts` and `live-acceptance.spec.ts`.

- `demo.ps1 warmup`, which `reset` runs, already asks UAT Q016, Q027 and Q061 as staff. An answer the model has just given comes back in 1-3 s.
- So set `SMOKE_SSE_QUESTION` to a dev question that warmup does not ask (for example Q084 in DEMO.md). It defaults to `SMOKE_ANSWERABLE_QUESTION`.
- When `message.completed` arrives less than 2 s after `stream.started`, buffering cannot be told apart from streaming. The test still passes, but it marks the SSE check inconclusive: an `sse-inconclusive` annotation and an `SSE INCONCLUSIVE` console line. Report it as inconclusive, not as passed, and rerun after the next reset.
- `background-answers.spec.ts` runs after `deploy.spec.ts`, with `--workers=1`.
  - Its first test asks Q043, which neither warmup nor `deploy.spec.ts` asks; set `BR17_ROUTE_QUESTION` to change it.
  - The other tests ask Q016 with a fresh stamp, so every answer takes its real time and each page change happens while the answer runs.
  - A user has one running answer at a time (BR-17), so each test first waits until `/chat/active` is empty.
