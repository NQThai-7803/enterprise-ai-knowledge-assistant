import { expect, type Page, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";

/**
 * BR-17 against a real backend: an answer keeps running when the page changes, comes back after a
 * reload, is announced off its session, never reaches the next user, and stops only with Dừng.
 * Run with --workers=1 after `demo.ps1 reset` and deploy.spec.ts (which asks Q084), one stack at a time:
 *   E2E_LIVE=true UAT_ADMIN_PASSWORD=… UAT_MANAGER_PASSWORD=… UAT_STAFF_PASSWORD=…
 *   PLAYWRIGHT_BASE_URL=<proxy> E2E_API_BASE_URL=<proxy> npx playwright test -c playwright.live.config.ts background-answers --workers=1
 * Passwords come only from the environment; traces, failure screenshots and videos are off. Each test
 * records whether its page change happened while the answer still ran (`br17-mid-flight`) or after it
 * had ended (`br17-inconclusive`: report it as such and rerun after the next reset).
 */
test.use({ trace: "off", screenshot: "off", video: "off", channel: "chromium" });

const apiBaseUrl = process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:18300";
const shotsDir = process.env.SMOKE_SCREENSHOT_DIR ?? resolve(process.cwd(), "test-results", "br17");
// UAT dev item Q043 (DEMO.md: answered with citations for staff). Neither warmup nor deploy.spec asks
// it, so after a reset it takes its real 15-19 s.
const routeQuestion = process.env.BR17_ROUTE_QUESTION ?? "Tôi cưới thì được nghỉ mấy ngày?";
// Elsewhere Q016 with a stamp nobody asked before, so it takes its real time too; any outcome will do.
const quickQuestion = "Một tuần bình thường làm bao nhiêu tiếng?";
const freshQuestion = (stamp: string) => `Mã ${stamp}: ${quickQuestion}`;
const answerTimeout = 300_000;
const CANCELLED_NOTE = "Đã dừng câu trả lời trước khi hoàn tất.";

type Account = { email: string; password: string };
let accounts: { manager: Account; staff: Account };

test.beforeAll(async () => {
  if (process.env.E2E_LIVE !== "true") {
    throw new Error("Set E2E_LIVE=true to run the live BR-17 checks.");
  }
  accounts = {
    manager: { email: process.env.UAT_MANAGER_EMAIL ?? "manager.uat@example.test", password: requiredEnv("UAT_MANAGER_PASSWORD") },
    staff: { email: process.env.UAT_STAFF_EMAIL ?? "staff.uat@example.test", password: requiredEnv("UAT_STAFF_PASSWORD") },
  };
  await mkdir(shotsDir, { recursive: true });
});

test.beforeEach(() => test.setTimeout(900_000));

test("ask, open Tài liệu, come back: the whole answer with its citations, once", async ({ page }) => {
  await signIn(page, accounts.staff);
  const sessionId = await newChat(page);
  await send(page, routeQuestion);

  await page.getByRole("link", { name: "Tài liệu", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tài liệu" })).toBeVisible();
  await shot(page, "br17-1a-documents-while-answering");
  note("route change, then back", await runningAnswer(page));

  await page.getByRole("link", { name: "Trò chuyện", exact: true }).click();
  await expect(conversation(page).getByText(routeQuestion)).toBeVisible();
  const answers = conversation(page).locator("article");
  await expect(answers).toHaveCount(1, { timeout: answerTimeout });
  await expect(answers.first()).toContainText("Có trích dẫn, hãy mở nguồn để kiểm tra");
  const [, answer] = await storedMessages(page, sessionId);
  expect(answer.status, "stored answer").toBe("COMPLETED");
  expect(answer.citations, "citations of the stored answer").toBeGreaterThan(0);
  await expect(page.getByRole("complementary", { name: "Trích dẫn" }).locator("article")).toHaveCount(answer.citations);
  await shot(page, "br17-1b-back-on-chat");
});

test("ask, leave: a toast says the answer is ready, and its button opens that session", async ({ page }) => {
  await signIn(page, accounts.staff);
  const sessionId = await newChat(page);
  const question = freshQuestion(String(Date.now()));
  await send(page, question);

  await page.getByRole("link", { name: "Tài liệu", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tài liệu" })).toBeVisible();
  note("toast", await runningAnswer(page));
  await expect(page.getByText("Đã có câu trả lời")).toBeVisible({ timeout: answerTimeout });
  await shot(page, "br17-2a-toast");

  await page.getByRole("button", { name: "Mở cuộc trò chuyện" }).click();
  await expect(page).toHaveURL(new RegExp(`/chat\\?session=${sessionId}$`));
  await expect(page.locator('section[aria-label="Danh sách cuộc trò chuyện"] [aria-current="true"]')).toBeVisible();
  await expect(conversation(page).getByText(question)).toBeVisible();
  await expect(conversation(page).locator("article")).toHaveCount(1);
  await shot(page, "br17-2b-opened-from-toast");
});

test("ask, reload while it runs: the answer still comes", async ({ page }) => {
  await signIn(page, accounts.staff);
  const sessionId = await newChat(page);
  const question = freshQuestion(String(Date.now()));
  await send(page, question);

  await page.reload();
  note("reload", await runningAnswer(page));
  await expect(page).toHaveURL(new RegExp(`\\?session=${sessionId}$`));
  await expect(conversation(page).getByText(question)).toBeVisible();
  await shot(page, "br17-3a-after-reload");
  await expect(conversation(page).locator("article")).toHaveCount(1, { timeout: answerTimeout });
  const [, answer] = await storedMessages(page, sessionId);
  expect(answer.status, "stored answer").toBe("COMPLETED");
  await shot(page, "br17-3b-answer-after-reload");
});

test("ask, log out, another account signs in: no badge, toast or content of the first", async ({ page, playwright }) => {
  const stamp = String(Date.now());
  await signIn(page, accounts.staff);
  const sessionId = await newChat(page);
  await send(page, freshQuestion(stamp));
  await expect(page.locator('section[aria-label="Danh sách cuộc trò chuyện"]').getByText("Đang trả lời…")).toBeVisible();
  await shot(page, "br17-4a-staff-badge");
  const running = await runningAnswer(page);
  await signOut(page);

  // From the sign-in page on, the tab records any staff text or BR-17 signal it ever shows.
  await page.evaluate((marks) => {
    const seen: string[] = [];
    (window as unknown as { __br17Seen: string[] }).__br17Seen = seen;
    new MutationObserver((records) => {
      for (const record of records) {
        const nodes = [...record.addedNodes, ...record.removedNodes];
        const texts = [record.oldValue, record.target.textContent, ...nodes.map((node) => node.textContent)];
        for (const mark of marks) {
          if (texts.some((text) => text?.includes(mark))) seen.push(mark);
        }
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true, characterDataOldValue: true });
  }, [stamp, "Đang trả lời…", "Đã có câu trả lời", "Không nhận được câu trả lời"]);
  const seen = () => page.evaluate(() => (window as unknown as { __br17Seen?: string[] }).__br17Seen);

  await page.getByLabel("Email").fill(accounts.manager.email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(accounts.manager.password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("button", { name: "Cuộc trò chuyện mới", exact: true })).toBeVisible();

  // The staff's answer goes on server-side: wait for it to end, then for two more polls of /chat/active.
  const api = await playwright.request.newContext({ baseURL: apiBaseUrl });
  try {
    const login = await api.post("/api/v1/auth/login", { data: accounts.staff });
    expect(login.ok(), "staff API login").toBeTruthy();
    const staffAuth = { Authorization: `Bearer ${(await login.json()).data.access_token}` };
    await expect
      .poll(async () => (await (await api.get("/api/v1/chat/active", { headers: staffAuth })).json()).data.length, {
        timeout: answerTimeout,
        intervals: [2_000],
      })
      .toBe(0);
  } finally {
    await api.dispose();
  }
  note("logout, then another account", running);
  await page.waitForTimeout(9_000); // two polls (4 s): a late badge or toast would show by now
  await page.getByRole("link", { name: "Tài liệu", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Tài liệu" })).toBeVisible();
  await page.getByRole("link", { name: "Trò chuyện", exact: true }).click();
  await expect(page.getByRole("button", { name: "Cuộc trò chuyện mới", exact: true })).toBeVisible();
  expect(await seen(), "staff text or BR-17 signal on the manager's screens").toEqual([]);
  await shot(page, "br17-4b-manager-sees-nothing");
  await signOut(page);

  // The owner signs in again and finds the answer the job stored meanwhile.
  await signIn(page, accounts.staff);
  await page.goto(`/chat?session=${sessionId}`);
  await expect(conversation(page).getByText(stamp)).toBeVisible();
  await expect(conversation(page).locator("article")).toHaveCount(1);
  await shot(page, "br17-4c-staff-finds-the-answer");
});

test("ask, Dừng: the answer is CANCELLED and a new question can be sent", async ({ page }) => {
  await signIn(page, accounts.staff);
  const sessionId = await newChat(page);
  await send(page, freshQuestion(String(Date.now())));
  note("Dừng", await runningAnswer(page));

  await page.getByRole("button", { name: "Dừng" }).click();
  await expect(conversation(page).getByText(CANCELLED_NOTE)).toHaveCount(1);
  await expect(page.getByRole("button", { name: "Dừng" })).toHaveCount(0);
  expect((await storedMessages(page, sessionId)).map((message) => message.status), "stored pair").toEqual(["CANCELLED", "CANCELLED"]);
  await shot(page, "br17-5a-cancelled");

  await page.getByLabel("Câu hỏi", { exact: true }).fill(quickQuestion);
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeEnabled();
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(conversation(page).locator("article")).toHaveCount(1, { timeout: answerTimeout });
  await expect(conversation(page).getByText(CANCELLED_NOTE)).toHaveCount(1);
  await shot(page, "br17-5b-new-question-answered");
});

const conversation = (page: Page) => page.locator('section[aria-label="Cuộc trò chuyện"]');

async function signIn(page: Page, account: Account): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(account.password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page).toHaveURL(/\/chat$/);
  // One answer at a time per user: wait out one a previous test left running.
  await expect.poll(() => runningAnswer(page), { timeout: answerTimeout, intervals: [2_000] }).toBeNull();
}

async function signOut(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
}

async function newChat(page: Page): Promise<string> {
  await page.getByRole("button", { name: "Cuộc trò chuyện mới", exact: true }).click();
  await expect(page.getByText("Chưa có tin nhắn")).toBeVisible();
  await expect(page).toHaveURL(/\?session=[0-9a-f-]+$/);
  return new URL(page.url()).searchParams.get("session")!;
}

/** Sends a question and returns once the server has stored it (Dừng needs the answer's id). */
async function send(page: Page, question: string): Promise<void> {
  await page.getByLabel("Câu hỏi", { exact: true }).fill(question);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(conversation(page).getByRole("status").filter({ hasText: "Đang tìm trong tài liệu…" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Dừng" })).toBeEnabled();
}

// GET /chat/active inside the page: the token stays in the page, only the answer's ids come back.
async function runningAnswer(page: Page): Promise<string | null> {
  return page.evaluate(async (api) => {
    const headers = { Authorization: `Bearer ${sessionStorage.getItem("enterprise_ai_access_token")}` };
    const body = await (await fetch(`${api}/api/v1/chat/active`, { headers })).json();
    return (body.data as { message_id: string }[])[0]?.message_id ?? null;
  }, apiBaseUrl);
}

async function storedMessages(page: Page, sessionId: string): Promise<{ role: string; status: string; citations: number }[]> {
  return page.evaluate(
    async ([api, id]) => {
      const headers = { Authorization: `Bearer ${sessionStorage.getItem("enterprise_ai_access_token")}` };
      const body = await (await fetch(`${api}/api/v1/chat/sessions/${id}`, { headers })).json();
      return (body.data.messages as { role: string; status: string; citations: unknown[] }[]).map((message) => ({
        role: message.role,
        status: message.status,
        citations: message.citations.length,
      }));
    },
    [apiBaseUrl, sessionId] as const,
  );
}

function note(step: string, runningMessageId: string | null): void {
  const type = runningMessageId ? "br17-mid-flight" : "br17-inconclusive";
  const description = runningMessageId
    ? `${step}: the answer was still running`
    : `${step}: the answer had already ended, so this run checks the finished path only`;
  test.info().annotations.push({ type, description });
  console.log(`${type.toUpperCase()}: ${description}`);
}

async function shot(page: Page, name: string): Promise<void> {
  await page.screenshot({ path: resolve(shotsDir, `${name}.png`), fullPage: true });
}

function requiredEnv(name: string): string {
  const value = process.env[name];
  if (!value) {
    throw new Error(`${name} is required for the live BR-17 checks.`);
  }
  return value;
}
