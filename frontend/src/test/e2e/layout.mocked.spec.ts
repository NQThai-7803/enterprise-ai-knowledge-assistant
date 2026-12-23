import { expect, type Locator, type Page, test } from "@playwright/test";

// The chat page fills the viewport: the page never scrolls, only its columns do. Fake API, long content.
const CREATED = "2026-12-17T08:00:00Z";
const EXCERPT = "Người lao động làm đủ 12 tháng được nghỉ 12 ngày phép năm, hưởng nguyên lương. ".repeat(6).trim();

async function openChat(page: Page, ready = () => 200) {
  await page.addInitScript(() => {
    sessionStorage.setItem("enterprise_ai_access_token", "test-access-token");
    sessionStorage.setItem("enterprise_ai_refresh_token", "test-refresh-token");
  });
  const sessions = Array.from({ length: 40 }, (_, index) => ({
    id: `s${index + 1}`, title: `Cuộc trò chuyện ${index + 1}`, is_archived: false, message_count: 24, created_at: CREATED, updated_at: CREATED,
  }));
  const messages = Array.from({ length: 12 }, (_, index) => [
    { id: `u${index}`, role: "USER", content: `Câu hỏi ${index + 1}?`, citations: [], created_at: CREATED, status: "COMPLETED" },
    {
      id: `a${index}`, role: "ASSISTANT", content: "Được nghỉ 12 ngày. [1]", grounding_status: "ANSWERED", created_at: CREATED, status: "COMPLETED",
      citations: [{ document_id: "d1", document_title: "Sổ tay nhân sự", chunk_id: "c1", page_number: 3, excerpt: EXCERPT, evidence_spans: [], relevance_score: null, citation_order: 1 }],
    },
  ]).flat();
  const list = (data: unknown[]) => ({ data, meta: { page: 1, page_size: 50, total: data.length, total_pages: 1 } });
  await page.route("**/health/ready", (route) => route.fulfill({ status: ready(), json: { status: "ready", checks: {} } }));
  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({ json: { data: { id: "staff-1", email: "staff@example.test", full_name: "Staff", role: "STAFF", department_id: null, department_name: null, is_active: true }, meta: null } }),
  );
  await page.route("**/api/v1/chat/active", (route) => route.fulfill({ json: { data: [], meta: null } }));
  await page.route("**/api/v1/chat/sessions?**", (route) => route.fulfill({ json: list(sessions) }));
  await page.route("**/api/v1/chat/sessions/s*?**", (route) =>
    route.fulfill({ json: { data: { ...sessions[0], messages, message_pagination: { page: 1, page_size: 100, total: 24, total_pages: 1 } }, meta: null } }),
  );
  await page.goto("/chat");
  await expect(page.getByText("Câu hỏi 12?")).toBeVisible();
}

/** How far the page, or <main> around the columns, is longer or wider than what it shows. */
const overflow = (page: Page) =>
  page.evaluate(() => {
    const boxes = [document.documentElement, document.querySelector("main")!];
    return {
      down: Math.max(...boxes.map((box) => box.scrollHeight - box.clientHeight)),
      right: Math.max(...boxes.map((box) => box.scrollWidth - box.clientWidth)),
    };
  });

/** The element scrolls inside itself. */
async function expectScrolls(element: Locator) {
  expect(await element.evaluate((node) => {
    node.scrollTop = node.scrollHeight;
    return node.scrollTop > 0;
  })).toBe(true);
}

for (const { name, width, height, columns } of [
  { name: "1366x768", width: 1366, height: 768, columns: 3 },
  { name: "1920x1080", width: 1920, height: 1080, columns: 3 },
  { name: "1366x768 at 125% zoom", width: 1093, height: 614, columns: 2 },
  { name: "1920x1080 at 125% zoom", width: 1536, height: 864, columns: 3 },
  { name: "phone", width: 390, height: 844, columns: 1 },
]) {
  test(`chat at ${name}: the page is fixed, the columns scroll, the composer stays on screen`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await openChat(page);

    expect(await overflow(page)).toEqual({ down: 0, right: 0 });
    await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeInViewport({ ratio: 1 });
    await expectScrolls(page.getByRole("region", { name: "Cuộc trò chuyện", exact: true }).locator(".app-scrollbar"));

    const sessions = page.getByRole("region", { name: "Danh sách cuộc trò chuyện" });
    if (columns >= 2) {
      await expectScrolls(sessions.locator(".app-scrollbar"));
    } else {
      await expect(sessions).toHaveCount(0);
    }
    const citations = page.getByRole("complementary", { name: "Trích dẫn" });
    if (columns === 3) {
      await expectScrolls(citations);
    } else {
      await expect(citations).toHaveCount(0);
    }
    // Expanding a long excerpt changes its column, never the page.
    await page.getByRole("button", { name: "Mở trích dẫn 12" }).click();
    const opened = page.locator("#citation-12");
    await expect(opened).toBeInViewport();
    await expect(opened.getByRole("button", { name: "Thu gọn trích dẫn 12" })).toBeVisible();
    expect(await overflow(page)).toEqual({ down: 0, right: 0 });
  });
}

test("phone: the citation drawer returns focus to the number, the session drawer opens a session and asks before deleting", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openChat(page);

  const chip = page.getByRole("button", { name: "Mở trích dẫn 12" });
  await chip.click();
  await expect(page.getByRole("dialog", { name: "Trích dẫn" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Trích dẫn" })).toHaveCount(0);
  await expect(chip).toBeFocused();

  const openList = page.getByRole("button", { name: "Danh sách cuộc trò chuyện" });
  await openList.click();
  const drawer = page.getByRole("dialog", { name: "Cuộc trò chuyện", exact: true });
  await drawer.getByRole("button", { name: "Cuộc trò chuyện 2 24 tin nhắn" }).click();
  await expect(drawer).toHaveCount(0);
  await expect(page).toHaveURL(/session=s2/);

  await openList.click();
  await drawer.getByRole("button", { name: "Xóa Cuộc trò chuyện 3", exact: true }).click();
  const confirm = page.getByRole("dialog", { name: "Xóa cuộc trò chuyện?" });
  await expect(drawer).toHaveCount(0);
  await expect(confirm.getByRole("button", { name: "Hủy" })).toBeFocused();
  await confirm.getByRole("button", { name: "Hủy" }).click();
  await expect(confirm).toHaveCount(0);
});

test("losing the API shows a notice without moving the composer off screen", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 });
  await openChat(page, () => 503);
  await expect(page.getByRole("alert")).toHaveText("Mất kết nối tới máy chủ. Hệ thống đang tự thử lại.");
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeInViewport({ ratio: 1 });
  expect(await overflow(page)).toEqual({ down: 0, right: 0 });
});

test("a very short viewport (400% zoom) scrolls the page rather than hide the composer", async ({ page }) => {
  await page.setViewportSize({ width: 341, height: 192 });
  await openChat(page);
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  await expect(page.getByRole("button", { name: "Gửi câu hỏi" })).toBeInViewport({ ratio: 1 });
  await expect(page.getByText(/^Ctrl \+ Enter để gửi/)).toBeInViewport({ ratio: 1 }); // the last line under it
});

for (const { name, width, height } of [
  { name: "1366x768", width: 1366, height: 768 },
  { name: "1366x768 at 125% zoom", width: 1093, height: 614 },
  { name: "1920x1080", width: 1920, height: 1080 },
]) {
  test(`${name}: a toast covers neither the send button nor the session title`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.route("**/api/v1/messages/*/feedback", (route) =>
      route.fulfill({
        json: { data: { id: "f1", message_id: "a11", rating: "HELPFUL", reason: null, created_at: CREATED, updated_at: CREATED }, meta: null },
      }),
    );
    await openChat(page);
    await page.getByRole("button", { name: "Hữu ích", exact: true }).last().click();
    const toast = page.locator("article", { hasText: "Đã lưu đánh giá" });
    await expect(toast).toBeVisible();
    await toast.evaluate((element) => element.getAnimations().forEach((animation) => animation.finish()));

    const card = (await toast.boundingBox())!;
    for (const target of [page.getByRole("button", { name: "Gửi câu hỏi" }), page.getByRole("heading", { name: "Cuộc trò chuyện 1" })]) {
      const box = (await target.boundingBox())!;
      const overlaps = card.x < box.x + box.width && box.x < card.x + card.width && card.y < box.y + box.height && box.y < card.y + card.height;
      expect(overlaps, await target.textContent() ?? "").toBe(false);
    }
  });
}
