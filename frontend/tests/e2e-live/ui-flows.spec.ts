import { expect, type APIRequestContext, type BrowserContext, type Page, test } from "@playwright/test";
import { mkdir, readFile } from "node:fs/promises";
import { resolve } from "node:path";

/**
 * The interface changes of #217 to #226 against a real API, worker and database: the Delete button, a
 * grant to Staff, Tải xuống, the duplicate-code warning, reprocessing, the help for a failed document,
 * and the label of an answer.
 *
 * The model is a FAKE one (fake-openai-provider.mjs) that returns fixed sentences. A pass says that the
 * screens and the permissions work. It says nothing about the quality of an answer.
 *
 * On Actions: .github/workflows/ui-smoke.yml. It needs a freshly seeded compose.uat.yaml stack, because
 * the reprocess test uses up the seeded document that failed.
 */
// channel "chromium": the full build in new headless mode has the PDF viewer the preview needs.
test.use({ trace: "off", screenshot: "off", video: "off", channel: "chromium", actionTimeout: 30_000 });

const apiBaseUrl = process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";
const shotsDir = process.env.SMOKE_SCREENSHOT_DIR ?? resolve(process.cwd(), "test-results", "ui-flows");
const stamp = String(Date.now());
const processingTimeout = 180_000; // the first document waits for the embedding model to load

type Role = "admin" | "manager" | "staff";
const password: Record<Role, string> = {
  admin: requiredEnv("UAT_ADMIN_PASSWORD"),
  manager: requiredEnv("UAT_MANAGER_PASSWORD"),
  staff: requiredEnv("UAT_STAFF_PASSWORD"),
};
const headers = {} as Record<Role, { Authorization: string }>;
const userId = {} as Record<Role, string>;
const uploaded: string[] = [];
let api: APIRequestContext;

test.beforeAll(async ({ playwright }) => {
  await mkdir(shotsDir, { recursive: true });
  api = await playwright.request.newContext({ baseURL: apiBaseUrl });
  for (const role of ["admin", "manager", "staff"] as const) {
    const login = await api.post("/api/v1/auth/login", {
      data: { email: `${role}.uat@example.test`, password: password[role] },
    });
    expect(login.ok(), `API login of ${role}`).toBe(true);
    headers[role] = { Authorization: `Bearer ${(await login.json()).data.access_token}` };
    userId[role] = (await (await api.get("/api/v1/auth/me", { headers: headers[role] })).json()).data.id;
  }
});

test.afterAll(async () => {
  for (const id of uploaded) {
    await api.delete(`/api/v1/documents/${id}`, { headers: headers.admin });
  }
  await api.dispose();
});

test("Delete: offered to whoever may delete, and it deletes", async ({ page, context }) => {
  const shared = await upload("admin", `Xóa toàn công ty ${stamp}`, await makePdf(context, "Tài liệu toàn công ty."), {
    access_scope: "ORGANIZATION",
  });
  const own = await upload("manager", `Xóa của quản lý ${stamp}`, await makePdf(context, "Tài liệu của quản lý."));

  for (const role of ["staff", "manager"] as const) {
    await login(page, role);
    await openDocument(page, shared);
    await expect(page.getByRole("button", { name: "Xóa", exact: true }), `${role}, another's document`).toHaveCount(0);
    const refused = await api.delete(`/api/v1/documents/${shared}`, { headers: headers[role] });
    expect(refused.status(), `the API refuses ${role} too`).toBe(403);
    if (role === "staff") {
      await logout(page);
    }
  }

  await openDocument(page, own); // still the Manager
  await shot(page, "delete-1-manager-own");
  await deleteOnScreen(page);
  await logout(page);
  expect((await detail("manager", own)).status(), "the Manager's document is gone").toBe(404);

  await login(page, "admin");
  await openDocument(page, shared);
  await deleteOnScreen(page);
  expect((await detail("staff", shared)).status(), "the shared document is gone").toBe(404);
});

test("Permissions: Staff can be given the view level only, and then sees the document", async ({ page, context }) => {
  const title = `Cấp quyền ${stamp}`;
  const id = await upload("admin", title, await makePdf(context, "Tài liệu riêng tư để cấp quyền."));
  expect((await detail("staff", id)).status(), "before the grant").toBe(404);

  await login(page, "admin");
  await openDocument(page, id);
  await page.getByRole("link", { name: "Phân quyền" }).click();
  await expect(page.getByRole("heading", { name: "Phân quyền tài liệu" })).toBeVisible();
  const levels = page.locator("#permission option");
  await page.locator("#grantee_id").selectOption(userId.manager);
  await expect(levels, "levels for a Manager").toHaveText(["Xem", "Sửa", "Quản lý"]);
  await page.locator("#grantee_id").selectOption(userId.staff);
  await expect(levels, "levels for Staff").toHaveText(["Xem"]);
  await expect(page.getByText("Nhân viên chỉ được cấp mức xem.")).toBeVisible();
  await shot(page, "permission-1-staff-view-only");
  await page.getByRole("button", { name: "Cấp quyền", exact: true }).click();
  await expect(page.getByText("Đã cấp quyền").first()).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "UAT Staff" })).toContainText("Xem");
  await logout(page);

  // The same rule in the API, for a caller that does not use the form.
  const edit = await api.post(`/api/v1/documents/${id}/permissions`, {
    headers: headers.admin,
    data: { user_id: userId.staff, department_id: null, permission: "EDIT" },
  });
  expect(edit.status(), "EDIT for Staff").toBe(422);
  expect(await edit.text()).toContain("DOCUMENT_PERMISSION_STAFF_VIEW_ONLY");

  await login(page, "staff");
  await openDocument(page, id);
  await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
  await expect(page.getByRole("button", { name: "Xóa", exact: true })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Phân quyền" })).toHaveCount(0);
});

test("Tải xuống: the same file, logged as a download and not as a view", async ({ page, context }) => {
  const file = await makePdf(context, "Tài liệu để tải xuống.");
  const id = await upload("admin", `Tải xuống ${stamp}`, file, { access_scope: "ORGANIZATION" });

  await login(page, "staff");
  await page.goto(`/documents/${id}/view?page=1`);
  await expect(page.locator("iframe")).toBeVisible();
  const views = await auditCount("DOCUMENT_VIEWED", id);
  expect(views, "views after opening the viewer").toBeGreaterThan(0);
  expect(await auditCount("DOCUMENT_DOWNLOADED", id), "downloads after opening the viewer").toBe(0);
  await page.waitForTimeout(3_000); // let the PDF viewer paint the page before the screenshot
  await shot(page, "download-1-viewer");

  await downloadOnScreen(page, file);
  expect(await auditCount("DOCUMENT_DOWNLOADED", id), "downloads after the viewer's button").toBe(1);
  expect(await auditCount("DOCUMENT_VIEWED", id), "views after the viewer's button").toBe(views);

  await openDocument(page, id);
  await downloadOnScreen(page, file);
  expect(await auditCount("DOCUMENT_DOWNLOADED", id), "downloads after the detail page's button").toBe(2);
});

test("Duplicate code: a warning that does not block, and tells nothing of a hidden document", async ({ page, context }) => {
  const code = `SMOKE-${stamp}`;
  const hiddenCode = `KIN-${stamp}`;
  const oldTitle = `Quy định cũ ${stamp}`;
  const hiddenTitle = `Tài liệu kín ${stamp}`;
  const old = await upload("admin", oldTitle, await makePdf(context, "Quy định cũ."), {
    access_scope: "ORGANIZATION",
    document_code: code,
    document_version: "1.0",
  });
  await upload("admin", hiddenTitle, await makePdf(context, "Tài liệu kín."), { document_code: hiddenCode });

  await login(page, "manager");
  await page.goto("/documents/upload");
  await page.getByText("Thông tin phiên bản").click();
  const warning = page.getByRole("status", { name: "Mã tài liệu đã có" });

  const answer = await leaveCode(page, hiddenCode);
  expect(answer.data, "the API lists no document the Manager may not see").toEqual([]);
  await expect(warning, "a code used by a hidden document").toHaveCount(0);
  await expect(page.getByText(hiddenTitle)).toHaveCount(0);

  await leaveCode(page, code.toLowerCase());
  await expect(warning).toContainText(`${oldTitle} (phiên bản 1.0)`);
  await shot(page, "duplicate-1-warning");
  await page.locator("#supersedes_document_id").selectOption(old);
  await expect(warning, "once the old document is chosen").toHaveCount(0);
  await page.locator("#supersedes_document_id").selectOption("");
  await expect(warning).toBeVisible();

  await page.getByLabel("Tệp tài liệu", { exact: true }).setInputFiles({
    name: "trung-ma.pdf",
    mimeType: "application/pdf",
    buffer: await makePdf(context, "Bản mới cùng mã."),
  });
  await page.getByLabel("Tiêu đề").fill(`Trùng mã ${stamp}`);
  await page.getByRole("button", { name: "Tải lên" }).click();
  await expect(page, "the warning does not block the upload").toHaveURL(/\/documents\/[0-9a-f-]{36}$/);
  uploaded.push(page.url().split("/").at(-1)!);
});

test("Reprocess: a failed document goes back to the queue and becomes ready", async ({ page }) => {
  test.setTimeout(processingTimeout + 60_000);
  const listed = await api.get("/api/v1/documents", {
    headers: headers.manager,
    params: { search: "UAT Failed Processing Fixture" },
  });
  const [failed] = (await listed.json()).data as { id: string; status: string }[];
  expect(failed?.status, "the seeded document; seed the stack again if it is READY").toBe("FAILED");

  await login(page, "manager");
  await openDocument(page, failed.id);
  await expect(page.getByText("Cách làm tiếp")).toBeVisible();
  await expect(page.getByRole("button", { name: "Xóa", exact: true })).toBeVisible();
  await shot(page, "reprocess-1-failed");
  await page.getByRole("button", { name: "Xử lý lại" }).click();
  await expect(page.getByText("Đã đưa tài liệu vào hàng đợi").first()).toBeVisible();
  await expect
    .poll(async () => (await status("manager", failed.id)).status, { timeout: processingTimeout })
    .toBe("READY");
  await expect(page.getByText("Đã trích xuất và tạo embedding"), "the page follows by itself").toBeVisible();
  await expect(page.getByRole("button", { name: "Xử lý lại" })).toHaveCount(0);
  await expect(page.getByText("Cách làm tiếp")).toHaveCount(0);
  await shot(page, "reprocess-2-ready");
  expect(await auditCount("DOCUMENT_REPROCESSED", failed.id)).toBe(1);
});

test("A failed document: steps for whoever may fix it, whom to tell for everyone else", async ({ page }) => {
  test.setTimeout(processingTimeout + 60_000);
  const broken = Buffer.from(`%PDF-1.4\nnot a PDF ${stamp}\n`);
  const id = await upload("admin", `Tệp hỏng ${stamp}`, broken, { access_scope: "ORGANIZATION" });
  await expect.poll(async () => (await status("admin", id)).status, { timeout: processingTimeout }).toBe("FAILED");

  const tellSomeone = page.getByText("Tài liệu này chưa dùng được để trả lời. Hãy báo người tải lên hoặc quản trị viên.");
  for (const role of ["manager", "staff"] as const) {
    await login(page, role);
    await openDocument(page, id);
    await expect(tellSomeone, role).toBeVisible();
    await expect(page.getByText("Tệp PDF bị hỏng hoặc không hợp lệ.")).toBeVisible();
    await expect(page.getByText("Cách làm tiếp"), role).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Xóa", exact: true }), role).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Xử lý lại" }), role).toHaveCount(0);
    await shot(page, `failed-1-${role}`);
    await logout(page);
  }

  await login(page, "admin");
  await openDocument(page, id);
  await expect(page.getByText("Cách làm tiếp")).toBeVisible();
  await expect(page.getByText("Mở thử tệp trên máy. Nếu mở được, lưu lại thành một tệp PDF mới.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Xóa", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Xử lý lại" })).toBeVisible();
  await expect(tellSomeone).toHaveCount(0);
});

test("The label of an answer: open the source, never a claim that it was verified", async ({ page, context }) => {
  test.setTimeout(processingTimeout + 240_000);
  const id = await upload(
    "admin",
    `Giới thiệu Nova Digital ${stamp}`,
    await makePdf(context, "NovaAssist là trợ lý AI doanh nghiệp của Nova Digital, trả lời có trích dẫn."),
    { access_scope: "ORGANIZATION" },
  );
  await expect.poll(async () => (await status("admin", id)).status, { timeout: processingTimeout }).toBe("READY");

  await login(page, "staff");
  await page.getByRole("button", { name: "Cuộc trò chuyện mới", exact: true }).click();
  await expect(page.getByText("Chưa có tin nhắn")).toBeVisible();

  // The two sentences come from the fake model: only the label around them is under test.
  const answered = await ask(page, "NovaAssist là gì?");
  await expect(answered).toContainText("Có trích dẫn, hãy mở nguồn để kiểm tra");
  await expect(answered).toContainText("1 trích dẫn · chỉ từ tài liệu bạn được phép xem");
  await expect(answered.getByRole("button", { name: "Mở trích dẫn 1" })).toBeVisible();
  await shot(page, "label-1-answered");

  const refused = await ask(page, "Thời tiết ngày mai ra sao?");
  await expect(refused).toContainText("Chưa xác minh được");
  await expect(refused).toContainText("Không có trích dẫn");
  await expect(refused).not.toContainText("hãy mở nguồn để kiểm tra");
  await expect(page.getByText("Đã xác minh nguồn"), "the label before #224").toHaveCount(0);
  await shot(page, "label-2-refused");
});

async function login(page: Page, role: Role): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(`${role}.uat@example.test`);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password[role]);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page).toHaveURL(/\/chat$/);
}

async function logout(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
}

/** Opens the detail page and waits for the server's can_delete and can_reprocess, so that "no button" means refused. */
async function openDocument(page: Page, id: string): Promise<void> {
  const answered = page.waitForResponse((response) => response.url().endsWith(`/documents/${id}/status`));
  await page.goto(`/documents/${id}`);
  expect((await answered).status()).toBe(200);
  await expect(page.getByText(/^Kiểm tra lần cuối: \d/)).toBeVisible();
}

async function deleteOnScreen(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Xóa", exact: true }).click();
  await page.getByRole("dialog", { name: "Xóa tài liệu này?" }).getByRole("button", { name: "Xóa" }).click();
  await expect(page.getByText("Đã xóa tài liệu").first()).toBeVisible();
  await expect(page).toHaveURL(/\/documents$/);
}

async function downloadOnScreen(page: Page, original: Buffer): Promise<void> {
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByText("Tải xuống", { exact: true }).click(), // by its text: before #219 it was a link
  ]);
  expect(download.suggestedFilename()).toBe("smoke.pdf");
  expect((await readFile(await download.path())).equals(original), "the downloaded bytes are the uploaded ones").toBe(true);
}

/** Types a document code, leaves the field, and returns the list the page asked for. */
async function leaveCode(page: Page, code: string): Promise<{ data: unknown[] }> {
  const listed = page.waitForResponse((response) => response.url().includes(`search=${encodeURIComponent(code)}`));
  await page.locator("#document_code").fill(code);
  await page.locator("#document_code").blur();
  return (await listed).json();
}

async function ask(page: Page, question: string) {
  const answers = page.locator('section[aria-label="Cuộc trò chuyện"] article');
  const before = await answers.count();
  await page.getByLabel("Câu hỏi", { exact: true }).fill(question);
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(answers).toHaveCount(before + 1, { timeout: 120_000 });
  return answers.nth(before);
}

async function upload(role: Role, title: string, buffer: Buffer, fields: Record<string, string> = {}): Promise<string> {
  const response = await api.post("/api/v1/documents/upload", {
    headers: headers[role],
    multipart: {
      file: { name: "smoke.pdf", mimeType: "application/pdf", buffer },
      title,
      access_scope: "PRIVATE",
      ...fields,
    },
  });
  expect(response.status(), `upload of ${title}`).toBe(202);
  const id = (await response.json()).data.id as string;
  uploaded.push(id);
  return id;
}

const detail = (role: Role, id: string) => api.get(`/api/v1/documents/${id}`, { headers: headers[role] });

async function status(role: Role, id: string): Promise<{ status: string }> {
  return (await (await api.get(`/api/v1/documents/${id}/status`, { headers: headers[role] })).json()).data;
}

async function auditCount(eventType: string, targetId: string): Promise<number> {
  const response = await api.get("/api/v1/audit-logs", {
    headers: headers.admin,
    params: { event_type: eventType, target_id: targetId },
  });
  expect(response.ok(), "audit log").toBe(true);
  return (await response.json()).total;
}

async function shot(page: Page, name: string): Promise<void> {
  await page.screenshot({ path: resolve(shotsDir, `${name}.png`), fullPage: true });
}

/** Every file differs (the stamp and a counter), because the server refuses the same file twice. */
let made = 0;
async function makePdf(context: BrowserContext, text: string): Promise<Buffer> {
  const page = await context.newPage();
  await page.setContent(`<p>${text}</p><p>Tệp thử ${stamp}-${(made += 1)}</p>`);
  const pdf = await page.pdf();
  await page.close();
  return pdf;
}

function requiredEnv(name: string): string {
  const value = process.env[name];
  if (!value) {
    throw new Error(`${name} is not set.`);
  }
  return value;
}
