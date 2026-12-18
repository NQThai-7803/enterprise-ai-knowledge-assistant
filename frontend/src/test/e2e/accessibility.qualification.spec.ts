import { expect, type Page, test } from "@playwright/test";

async function mockAdminUsers(page: Page) {
  let staffActive = true;
  await page.addInitScript(() => {
    sessionStorage.setItem("enterprise_ai_access_token", "test-access-token");
    sessionStorage.setItem("enterprise_ai_refresh_token", "test-refresh-token");
  });
  await page.route("**/health/ready", (route) =>
    route.fulfill({ json: { status: "ready", checks: { database: "ok", redis: "ok" } } }),
  );
  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({
      json: {
        data: {
          id: "admin-1",
          email: "admin@example.test",
          full_name: "Admin User",
          role: "ADMIN",
          department_id: null,
          is_active: true,
        },
        meta: null,
      },
    }),
  );
  await page.route("**/api/v1/users?**", (route) =>
    route.fulfill({
      json: {
        data: [{
          id: "staff-1",
          email: "staff@example.test",
          full_name: "Staff User",
          role: "STAFF",
          department_id: null,
          is_active: staffActive,
          created_at: "2026-10-14T00:00:00Z",
          updated_at: "2026-10-14T00:00:00Z",
        }],
        meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      },
    }),
  );
  await page.route("**/api/v1/users/staff-1", (route) => {
    if (route.request().method() === "DELETE") {
      staffActive = false;
      return route.fulfill({ status: 204, body: "" });
    }
    return route.fallback();
  });
}

test("login has labeled fields, keyboard order, visible focus, and announced validation", async ({ page }) => {
  await page.goto("/login");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("textbox", { name: "Email" })).toBeFocused();
  const focusStyle = await page.getByRole("textbox", { name: "Email" }).evaluate((element) => {
    const style = getComputedStyle(element);
    return { width: style.outlineWidth, style: style.outlineStyle };
  });
  expect(focusStyle.style).not.toBe("none");
  expect(Number.parseFloat(focusStyle.width)).toBeGreaterThan(0);
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Mật khẩu", { exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Hiện mật khẩu" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Đăng nhập" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toHaveCount(2);
});

test("confirmation dialog receives focus when opened", async ({ page }) => {
  await mockAdminUsers(page);
  await page.goto("/users");
  await page.getByRole("button", { name: "Vô hiệu hóa" }).first().click();
  const dialog = page.getByRole("dialog", { name: /vô hiệu hóa/i });
  await expect(dialog).toBeVisible();
  expect(await dialog.evaluate((element) => element.contains(document.activeElement))).toBe(true);
});

test("Escape dismisses confirmation dialog without acting", async ({ page }) => {
  await mockAdminUsers(page);
  await page.goto("/users");
  await page.getByRole("button", { name: "Vô hiệu hóa" }).first().click();
  const dialog = page.getByRole("dialog", { name: /vô hiệu hóa/i });
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(page.getByText("Đã vô hiệu hóa", { exact: true })).toHaveCount(0);
});

test("mobile reduced-motion login does not overflow or animate", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();
  const observed = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
    animations: document.getAnimations().length,
  }));
  expect(observed.overflow).toBe(false);
  expect(observed.animations).toBe(0);
});

test("dialog traps both Tab directions, labels its message, and restores focus on cancel/reopen", async ({ page }) => {
  await mockAdminUsers(page);
  await page.goto("/users");
  const trigger = page.getByRole("button", { name: "Vô hiệu hóa" }).first();
  await trigger.click();
  const dialog = page.getByRole("dialog", { name: "Vô hiệu hóa người dùng?" });
  const cancel = dialog.getByRole("button", { name: "Hủy" });
  const confirm = dialog.getByRole("button", { name: "Vô hiệu hóa" });
  await page.getByRole("button", { name: "Tạo người dùng" }).focus();
  await expect(cancel).toBeFocused();
  const observed = await page.evaluate(() => ({
    activeTag: document.activeElement?.tagName,
    activeText: document.activeElement?.textContent?.trim().slice(0, 40),
    modal: document.querySelector('[role="dialog"]')?.getAttribute("aria-modal"),
    describedBy: document.querySelector('[role="dialog"]')?.getAttribute("aria-describedby"),
  }));
  await page.keyboard.press("Shift+Tab");
  const afterShiftTab = await page.evaluate(() => ({
    activeTag: document.activeElement?.tagName,
    activeText: document.activeElement?.textContent?.trim().slice(0, 40),
    insideDialog: Boolean(document.querySelector('[role="dialog"]')?.contains(document.activeElement)),
  }));
  await page.keyboard.press("Tab");
  const afterTab = await page.evaluate(() => ({
    activeTag: document.activeElement?.tagName,
    activeText: document.activeElement?.textContent?.trim().slice(0, 40),
    insideDialog: Boolean(document.querySelector('[role="dialog"]')?.contains(document.activeElement)),
  }));
  const descriptionId = await dialog.getAttribute("aria-describedby");
  const descriptionText = descriptionId
    ? await page.locator(`[id="${descriptionId}"]`).textContent()
    : null;
  await cancel.click();
  const afterCancel = await page.evaluate(() => ({
    activeTag: document.activeElement?.tagName,
    activeText: document.activeElement?.textContent?.trim().slice(0, 40),
  }));
  expect(observed.modal).toBe("true");
  expect(descriptionId).toBeTruthy();
  expect(descriptionText).toContain("phiên đăng nhập");
  expect(observed.activeText).toBe("Hủy");
  expect(afterShiftTab.insideDialog).toBe(true);
  expect(afterTab.insideDialog).toBe(true);
  expect(afterCancel.activeTag).toBe("BUTTON");
  expect(afterCancel.activeText).toBe("Vô hiệu hóa");
  await expect(dialog).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await trigger.click();
  await expect(cancel).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(confirm).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(cancel).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(trigger).toBeFocused();
});

test("successful confirmation keeps focus on a live control when its trigger is replaced", async ({ page }) => {
  await mockAdminUsers(page);
  await page.goto("/users");
  await page.getByRole("button", { name: "Vô hiệu hóa" }).first().click();
  const dialog = page.getByRole("dialog", { name: "Vô hiệu hóa người dùng?" });
  await dialog.getByRole("button", { name: "Vô hiệu hóa" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Kích hoạt lại" })).toBeVisible();
  const focus = await page.evaluate(() => ({
    tag: document.activeElement?.tagName,
    connected: document.activeElement?.isConnected,
    inMain: Boolean(document.querySelector("main")?.contains(document.activeElement)),
  }));
  expect(focus.connected).toBe(true);
  expect(focus.inMain).toBe(true);
  expect(focus.tag).toBe("BUTTON");
});

test("a toast is an opaque card with AA contrast that keeps clear of the page title", async ({ page }) => {
  await mockAdminUsers(page);
  await page.route("**/api/v1/users/staff-1", (route) =>
    route.request().method() === "DELETE"
      ? route.fulfill({
          status: 404,
          json: { error: { code: "RESOURCE_NOT_FOUND", message: "Not found.", details: null, request_id: "req-toast" } },
        })
      : route.fallback(),
  );
  await page.goto("/users");
  await page.getByRole("button", { name: "Vô hiệu hóa" }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: "Vô hiệu hóa" }).click();
  const toast = page.locator("article", { hasText: "Vô hiệu hóa thất bại" });
  await expect(toast).toBeVisible();
  await toast.evaluate((element) => element.getAnimations().forEach((animation) => animation.finish()));

  const title = await page.getByRole("heading", { level: 1 }).boundingBox();
  const card = await toast.boundingBox();
  expect(title && card).toBeTruthy();
  const overlaps =
    card!.x < title!.x + title!.width && title!.x < card!.x + card!.width &&
    card!.y < title!.y + title!.height && title!.y < card!.y + card!.height;
  expect(overlaps).toBe(false);

  for (const theme of ["light", "dark"]) {
    await page.evaluate((name) => {
      if (name === "dark") document.documentElement.dataset.theme = "dark";
    }, theme);
    const measured = await toast.evaluate((card) => {
      const rgba = (value: string) => (value.match(/[\d.]+/g) ?? []).map(Number);
      const luminance = ([r, g, b]: number[]) =>
        [r, g, b]
          .map((channel) => channel / 255)
          .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
          .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
      const background = rgba(getComputedStyle(card).backgroundColor);
      const texts = Array.from(card.querySelectorAll("p")).map((element) => {
        const [lighter, darker] = [luminance(rgba(getComputedStyle(element).color)), luminance(background)].sort((a, b) => b - a);
        return { text: element.textContent, ratio: (lighter + 0.05) / (darker + 0.05) };
      });
      return { alpha: background[3] ?? 1, texts };
    });
    expect(measured.alpha, theme).toBe(1);
    expect(measured.texts).toHaveLength(2); // title and message
    for (const { text, ratio } of measured.texts) {
      expect(ratio, `${theme}: ${text}`).toBeGreaterThanOrEqual(4.5);
    }
  }
});
