import { expect, type Page, type Route, test } from "@playwright/test";

type Role = "ADMIN" | "MANAGER" | "STAFF";

async function authenticatedPage(page: Page, role: Role = "ADMIN") {
  await page.addInitScript(() => {
    sessionStorage.setItem("enterprise_ai_access_token", "test-access-token");
    sessionStorage.setItem("enterprise_ai_refresh_token", "test-refresh-token");
  });
  await page.route("**/health/live", (route) =>
    route.fulfill({ json: { status: "ok" } }),
  );
  await page.route("**/health/ready", (route) =>
    route.fulfill({ json: { status: "ready", checks: { database: "ok", redis: "ok" } } }),
  );
  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({
      json: {
        data: {
          id: `${role.toLowerCase()}-1`,
          email: `${role.toLowerCase()}@example.com`,
          full_name: `${role} User`,
          role,
          department_id: role === "STAFF" ? "dept-1" : null,
          is_active: true,
        },
        meta: null,
      },
    }),
  );
  await page.route("**/api/v1/auth/logout", (route) => route.fulfill({ status: 204, body: "" }));
  // BR-17: AppShell asks which answer is still running.
  await page.route("**/api/v1/chat/active", (route) => route.fulfill({ json: { data: [], meta: null } }));
}

// A test that sends a question opens /chat?session=s1. On /chat, a question sent before the list of sessions
// is there makes the page create a new one, which is not mocked: the answer never came, now and then on CI.
async function mockChat(page: Page) {
  const sessions = {
    data: [
      {
        id: "s1",
        title: "Policy questions",
        is_archived: false,
        message_count: 0,
        created_at: "2026-07-29T00:00:00Z",
        updated_at: "2026-07-29T00:00:00Z",
      },
    ],
    meta: { page: 1, page_size: 50, total: 1, total_pages: 1 },
  };
  const session = {
    data: {
      id: "s1",
      title: "Policy questions",
      is_archived: false,
      created_at: "2026-07-29T00:00:00Z",
      updated_at: "2026-07-29T00:00:00Z",
      messages: [],
      message_pagination: { page: 1, page_size: 100, total: 0, total_pages: 0 },
    },
    meta: null,
  };

  await page.route("**/api/v1/chat/sessions?**", (route) => route.fulfill({ json: sessions }));
  await page.route("**/api/v1/chat/sessions/s1?**", (route) => route.fulfill({ json: session }));
  await page.route("**/api/v1/chat/sessions/s1/messages/stream?**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "text/event-stream; charset=utf-8",
      headers: {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
      },
      body: [
        'event: stream.started',
        'id: evt-1',
        'data: {"request_id":"req-1","session_id":"s1","provider":"test-provider","model":"test-model","strategy":"buffer_after_validation"}',
        '',
        'event: heartbeat',
        'id: evt-2',
        'data: {}',
        '',
        'event: message.delta',
        'id: evt-3',
        'data: {"sequence":1,"content":"Validated final answer"}',
        '',
        'event: citations.ready',
        'id: evt-4',
        'data: {"citations":[{"document_id":"doc-1","document_title":"Policy Handbook","chunk_id":"chunk-1","page_number":3,"excerpt":"Approved source excerpt","relevance_score":0.91,"citation_order":1}]}',
        '',
        'event: message.completed',
        'id: evt-5',
        'data: {"message_id":"m1","session_id":"s1","content":"Validated final answer","citations":[{"document_id":"doc-1","document_title":"Policy Handbook","chunk_id":"chunk-1","page_number":3,"excerpt":"Approved source excerpt","relevance_score":0.91,"citation_order":1}],"provider":"test-provider","model":"test-model","usage":null,"grounding_status":"ANSWERED","retrieved_chunk_count":1}',
        '',
        '',
      ].join("\n"),
    }),
  );
}

test("admin navigation exposes administrative routes", async ({ page }) => {
  await authenticatedPage(page, "ADMIN");
  await mockChat(page);
  await page.goto("/chat");

  await expect(page.getByRole("link", { name: "Người dùng" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Phòng ban" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Nhật ký hệ thống" })).toBeVisible();
});

test("staff navigation hides administrative routes", async ({ page }) => {
  await authenticatedPage(page, "STAFF");
  await mockChat(page);
  await page.goto("/chat");

  await expect(page.getByRole("link", { name: "Trò chuyện" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Người dùng" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Nhật ký hệ thống" })).toHaveCount(0);
});


test("mobile navigation closes with Escape and does not block composer", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await authenticatedPage(page, "STAFF");
  await mockChat(page);
  await page.goto("/chat?session=s1");

  await page.getByRole("button", { name: "Mở điều hướng" }).click();
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("navigation", { name: "Điều hướng chính" })).toHaveCount(0);

  await page.getByLabel("Câu hỏi", { exact: true }).fill("What is the policy?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.getByText("Validated final answer")).toBeVisible();
});
test("chat renders completed SSE answer and citations", async ({ page }) => {
  await authenticatedPage(page, "STAFF");
  await mockChat(page);
  await page.goto("/chat?session=s1");

  await page.getByLabel("Câu hỏi", { exact: true }).fill("What is the policy?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

  await expect(page.getByText("Validated final answer")).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Trích dẫn" }).getByText("Policy Handbook")).toBeVisible();
  await expect(page.getByText("Approved source excerpt")).toBeVisible();
  await expect(page.getByRole("button", { name: "Hữu ích", exact: true })).toBeVisible();
});
async function mockUsersApi(page: Page) {
  const now = "2026-07-30T00:00:00Z";
  let users: Array<{
    id: string;
    email: string;
    full_name: string;
    role: Role;
    department_id: string | null;
    is_active: boolean;
    created_at: string;
    updated_at: string;
  }> = [
    {
      id: "staff-1",
      email: "staff.admin-ui@example.test",
      full_name: "Admin UI Staff",
      role: "STAFF",
      department_id: "dept-1",
      is_active: true,
      created_at: now,
      updated_at: now,
    },
  ];

  await page.route("**/api/v1/users**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());

    if (url.pathname === "/api/v1/users" && request.method() === "GET") {
      const search = url.searchParams.get("search")?.toLowerCase() ?? "";
      const rows = users.filter(
        (user) => !search || user.email.includes(search) || user.full_name.toLowerCase().includes(search),
      );
      return route.fulfill({
        json: {
          data: rows,
          meta: { page: 1, page_size: 20, total: rows.length, total_pages: rows.length ? 1 : 0 },
        },
      });
    }

    if (url.pathname === "/api/v1/users" && request.method() === "POST") {
      const payload = request.postDataJSON() as {
        email: string;
        full_name: string;
        role: Role;
        department_id: string | null;
      };
      if (users.some((user) => user.email === payload.email)) {
        return route.fulfill({
          status: 409,
          json: { error: { code: "USER_EMAIL_ALREADY_EXISTS", message: "Email is already in use.", details: null, request_id: "req-user-conflict" } },
        });
      }
      const created = {
        id: `user-${users.length + 1}`,
        email: payload.email,
        full_name: payload.full_name,
        role: payload.role,
        department_id: payload.department_id,
        is_active: true,
        created_at: now,
        updated_at: now,
      };
      users = [created, ...users];
      return route.fulfill({ status: 201, json: { data: created, meta: null } });
    }

    if (url.pathname.startsWith("/api/v1/users/")) {
      const userId = url.pathname.split("/users/")[1];
      const existing = users.find((user) => user.id === userId);
      if (!existing) {
        return route.fulfill({ status: 404, json: { error: { code: "RESOURCE_NOT_FOUND", message: "Not found.", details: null, request_id: "req-user-missing" } } });
      }
      if (request.method() === "DELETE") {
        existing.is_active = false;
        existing.updated_at = now;
        return route.fulfill({ status: 204, body: "" });
      }
      if (request.method() === "PATCH") {
        const payload = request.postDataJSON() as Partial<typeof existing>;
        Object.assign(existing, payload, { updated_at: now });
        return route.fulfill({ json: { data: existing, meta: null } });
      }
    }

    return route.fallback();
  });
}
async function mockDepartmentsApi(page: Page) {
  const now = "2026-07-30T00:00:00Z";
  let departments: Array<{
    id: string;
    name: string;
    code: string;
    description: string | null;
    created_at: string;
  }> = [
    {
      id: "dept-1",
      name: "Knowledge Operations",
      code: "KNOWLEDGE",
      description: "Seeded department.",
      created_at: now,
    },
  ];

  await page.route("**/api/v1/departments**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());

    if (url.pathname === "/api/v1/departments" && request.method() === "GET") {
      const search = url.searchParams.get("search")?.toLowerCase() ?? "";
      const rows = departments.filter(
        (department) => !search || department.code.toLowerCase().includes(search) || department.name.toLowerCase().includes(search),
      );
      return route.fulfill({
        json: {
          data: rows,
          meta: { page: 1, page_size: 20, total: rows.length, total_pages: rows.length ? 1 : 0 },
        },
      });
    }

    if (url.pathname === "/api/v1/departments" && request.method() === "POST") {
      const payload = request.postDataJSON() as { name: string; code: string; description: string | null };
      if (departments.some((department) => department.code === payload.code)) {
        return route.fulfill({
          status: 409,
          json: { error: { code: "DEPARTMENT_CODE_ALREADY_EXISTS", message: "Department code already exists.", details: null, request_id: "req-dept-conflict" } },
        });
      }
      const created = {
        id: `dept-${departments.length + 1}`,
        name: payload.name,
        code: payload.code,
        description: payload.description,
        created_at: now,
      };
      departments = [created, ...departments];
      return route.fulfill({ status: 201, json: { data: created, meta: null } });
    }

    if (url.pathname.startsWith("/api/v1/departments/")) {
      const departmentId = url.pathname.split("/departments/")[1];
      const existing = departments.find((department) => department.id === departmentId);
      if (!existing) {
        return route.fulfill({ status: 404, json: { error: { code: "RESOURCE_NOT_FOUND", message: "Not found.", details: null, request_id: "req-dept-missing" } } });
      }
      if (request.method() === "PATCH") {
        const payload = request.postDataJSON() as Partial<typeof existing>;
        Object.assign(existing, payload);
        return route.fulfill({ json: { data: existing, meta: null } });
      }
      if (request.method() === "DELETE") {
        departments = departments.filter((department) => department.id !== departmentId);
        return route.fulfill({ status: 204, body: "" });
      }
    }

    return route.fallback();
  });
}
test("admin user management supports conflict, edit, deactivate, and reactivate", async ({ page }) => {
  await authenticatedPage(page, "ADMIN");
  await mockUsersApi(page);
  await page.route("**/api/v1/departments?**", (route) =>
    route.fulfill({
      json: {
        data: [{ id: "dept-1", name: "Knowledge", code: "KNOWLEDGE", description: null, created_at: "2026-07-30T00:00:00Z" }],
        meta: { page: 1, page_size: 100, total: 1, total_pages: 1 },
      },
    }),
  );
  await page.goto("/users");

  await page.getByRole("button", { name: "Tạo người dùng" }).click();
  const createDrawer = page.getByRole("dialog", { name: "Tạo người dùng" });
  await createDrawer.getByLabel("Email").fill("staff.admin-ui@example.test");
  await createDrawer.getByLabel("Họ tên").fill("Duplicate Staff");
  await createDrawer.getByLabel("Mật khẩu tạm").fill("MockPassword123!");
  await createDrawer.getByLabel("Vai trò").selectOption("STAFF");
  await createDrawer.getByLabel("Phòng ban").selectOption("dept-1");
  await createDrawer.getByRole("button", { name: "Tạo người dùng" }).click();
  await expect(createDrawer.getByRole("alert")).toContainText("Email này đã được dùng.");
  await createDrawer.getByRole("button", { name: "Đóng" }).click();

  await page.getByRole("button", { name: "Sửa" }).first().click();
  const editDrawer = page.getByRole("dialog", { name: "Sửa người dùng" });
  await editDrawer.getByLabel("Họ tên").fill("Edited Admin UI Staff");
  await editDrawer.getByRole("button", { name: "Lưu thay đổi" }).click();
  await expect(page.getByText("Edited Admin UI Staff")).toBeVisible();

  await page.getByRole("button", { name: "Vô hiệu hóa" }).first().click();
  await page.getByRole("dialog", { name: "Vô hiệu hóa người dùng?" }).getByRole("button", { name: "Vô hiệu hóa" }).click();
  await expect(page.getByText("Đã vô hiệu hóa", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Kích hoạt lại" }).first().click();
  await expect(page.getByText("Đang hoạt động", { exact: true })).toBeVisible();
});

test("admin department management supports conflict, edit, and delete", async ({ page }) => {
  await authenticatedPage(page, "ADMIN");
  await mockDepartmentsApi(page);
  await page.goto("/departments");

  await page.getByLabel("Tên", { exact: true }).fill("Duplicate Knowledge");
  await page.getByLabel("Mã", { exact: true }).fill("KNOWLEDGE");
  await page.getByLabel("Mô tả (tùy chọn)").fill("Duplicate department.");
  await page.getByRole("button", { name: "Tạo phòng ban" }).click();
  await expect(page.getByText("Tạo phòng ban thất bại")).toBeVisible();
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await expect(page.getByRole("heading", { name: "Đăng nhập" })).toBeVisible();

  await authenticatedPage(page, "ADMIN");
  await page.goto("/departments");
  await page.getByRole("button", { name: "Sửa" }).first().click();
  await page.getByLabel("Tên", { exact: true }).fill("Edited Knowledge Operations");
  await page.getByLabel("Mã", { exact: true }).fill("KNOWLEDGE-EDIT");
  await page.getByRole("button", { name: "Lưu thay đổi" }).click();
  await expect(page.getByText("KNOWLEDGE-EDIT")).toBeVisible();

  await page.getByRole("button", { name: "Xóa" }).first().click();
  await page.getByRole("dialog", { name: "Xóa phòng ban?" }).getByRole("button", { name: "Xóa" }).click();
  await expect(page.getByText("Đã xóa phòng ban")).toBeVisible();
});
// T10, with invented documents and headings: the options under a refusal, by keyboard only.
test("a refusal's options are reached and asked by keyboard, with AA contrast in both themes", async ({ page }) => {
  await authenticatedPage(page, "STAFF");
  const at = "2026-12-18T08:00:00Z";
  const options = [
    { label: "Gia hạn thẻ", document_title: "Nội quy thư viện", question: "Thẻ thư viện: Gia hạn thẻ" },
    { label: "Cấp lại thẻ", document_title: "Hướng dẫn bạn đọc", question: "Thẻ thư viện: Cấp lại thẻ" },
  ];
  const message = { response_time_ms: null, citations: [], created_at: at, status: "COMPLETED", error_code: null };
  const messages = [
    { ...message, id: "u1", role: "USER", content: "Thẻ thư viện?", grounding_status: null },
    { ...message, id: "a1", role: "ASSISTANT", content: "Không tìm thấy đủ thông tin.", grounding_status: "NO_ANSWER", segments: null, suggestions: options },
  ];
  const session = { id: "s1", title: "Thẻ thư viện", is_archived: false, created_at: at, updated_at: at };
  await page.route("**/api/v1/chat/sessions?**", (route) =>
    route.fulfill({ json: { data: [{ ...session, message_count: 2 }], meta: { page: 1, page_size: 50, total: 1, total_pages: 1 } } }),
  );
  await page.route("**/api/v1/chat/sessions/s1?**", (route) =>
    route.fulfill({ json: { data: { ...session, messages, message_pagination: { page: 1, page_size: 100, total: 2, total_pages: 1 } }, meta: null } }),
  );
  // The answer stays unsent until the test says so, as a real one that is still running. A stream
  // that ended at once, with no terminal event, cleared the waiting question before a slow runner
  // looked for it.
  let answer!: Route;
  const held = new Promise<void>((resolve) => {
    void page.route("**/api/v1/chat/sessions/s1/messages/stream?**", (route) => {
      answer = route;
      resolve();
    });
  });
  await page.goto("/chat?session=s1");

  const group = page.getByRole("region", { name: "Bạn có muốn hỏi về một trong các mục này không?" });
  const first = group.getByRole("button", { name: "Gia hạn thẻ · Nội quy thư viện" });
  const second = group.getByRole("button", { name: "Cấp lại thẻ · Hướng dẫn bạn đọc" });
  await expect(first).toBeVisible();
  await expect(page.getByText("Thử hỏi lại")).toHaveCount(0);

  for (const theme of ["light", "dark"]) {
    await page.evaluate((name) => {
      if (name === "dark") document.documentElement.dataset.theme = "dark";
      // Not an endless one, such as a loading spinner: finish() throws on it.
      document.getAnimations().forEach((animation) => animation.effect?.getComputedTiming().endTime !== Infinity && animation.finish()); // the button's colour transition
    }, theme);
    const ratios = await first.evaluate((button) => {
      const rgba = (value: string) => (value.match(/[\d.]+/g) ?? []).map(Number);
      const luminance = ([r, g, b]: number[]) =>
        [r, g, b]
          .map((channel) => channel / 255)
          .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
          .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
      const background = luminance(rgba(getComputedStyle(button).backgroundColor));
      return Array.from(button.querySelectorAll("span span")).map((span) => {
        const [lighter, darker] = [luminance(rgba(getComputedStyle(span).color)), background].sort((a, b) => b - a);
        return { text: span.textContent, ratio: (lighter + 0.05) / (darker + 0.05) };
      });
    });
    expect(ratios).toHaveLength(2); // the heading and the document's title
    for (const { text, ratio } of ratios) {
      expect(ratio, `${theme}: ${text}`).toBeGreaterThanOrEqual(4.5);
    }
  }

  await first.focus();
  await page.keyboard.press("Tab");
  await expect(second).toBeFocused();
  const outline = await second.evaluate((element) => getComputedStyle(element).outlineStyle);
  expect(outline).not.toBe("none");
  expect(await second.evaluate((element: HTMLElement) => element.offsetHeight)).toBeGreaterThanOrEqual(24);

  await page.keyboard.press("Enter");
  await held;
  expect(answer.request().postDataJSON()).toEqual({ content: "Thẻ thư viện: Cấp lại thẻ" });
  await expect(page.getByText("Thẻ thư viện: Cấp lại thẻ", { exact: true })).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Câu hỏi" })).toBeFocused();
  await expect(first).toBeDisabled(); // one answer at a time

  await answer.fulfill({
    contentType: "text/event-stream; charset=utf-8",
    body: [
      'event: stream.started\nid: 1-0\ndata: {"request_id":"r2","session_id":"s1","strategy":"buffer_after_validation","message_id":"a2","user_message_id":"u2"}\n',
      'event: message.completed\nid: 1-1\ndata: {"message_id":"a2","session_id":"s1","content":"Mang theo thẻ cũ khi cấp lại.","citations":[],"grounding_status":"ANSWERED","retrieved_chunk_count":1}\n',
      "",
    ].join("\n"),
  });
  await expect(page.getByText("Mang theo thẻ cũ khi cấp lại.")).toBeVisible();
  await expect(first).toBeEnabled(); // the answer is in, so the options can be asked again
});

// PR 7: the rating is two small icons; a press bounces the icon unless the user asks for less motion.
for (const motion of ["no-preference", "reduce"] as const) {
  test(`rating icons: 32×32 targets, tooltips, aria-pressed, AA contrast, motion ${motion}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: motion });
    await authenticatedPage(page, "STAFF");
    await mockChat(page);
    await page.route("**/api/v1/messages/m1/feedback", (route) =>
      route.fulfill({ json: { data: { id: "f1", message_id: "m1", rating: route.request().postDataJSON().rating, reason: null }, meta: null } }),
    );
    await page.goto("/chat?session=s1");
    await page.getByLabel("Câu hỏi", { exact: true }).fill("What is the policy?");
    await page.getByRole("button", { name: "Gửi câu hỏi" }).click();

    const up = page.getByRole("button", { name: "Hữu ích", exact: true });
    const down = page.getByRole("button", { name: "Chưa hữu ích", exact: true });
    await expect(up).toBeVisible();
    for (const [button, label] of [[up, "Hữu ích"], [down, "Chưa hữu ích"]] as const) {
      await expect(button).toHaveAttribute("title", label);
      await expect(button).toHaveAttribute("aria-pressed", "false");
      await expect(button).toHaveText("");
      // Layout sizes: boundingBox() includes the card's entry animation (translateY), which once gave
      // 31.99998 for a 32 px button.
      const size = await button.evaluate((element: HTMLElement) => ({
        width: element.offsetWidth,
        height: element.offsetHeight,
        icon: Number.parseFloat(getComputedStyle(element.querySelector("svg")!).width),
      }));
      expect(size.width).toBeGreaterThanOrEqual(32);
      expect(size.height).toBeGreaterThanOrEqual(32);
      expect(size.icon).toBeLessThanOrEqual(16);
    }

    await up.focus();
    await page.keyboard.press("Enter");
    await expect(up).toHaveAttribute("aria-pressed", "true");
    const pressed = await up.evaluate((button) => {
      const icon = button.querySelector("svg")!;
      const dot = button.querySelector(".rating-burst > span");
      return {
        bounce: getComputedStyle(icon).animationName,
        dots: dot ? getComputedStyle(dot).animationName : null,
        dotOpacity: dot ? getComputedStyle(dot).opacity : null,
        fill: getComputedStyle(icon).fill,
      };
    });
    expect(pressed.bounce).toBe(motion === "reduce" ? "none" : "rating-pop");
    expect(pressed.dots).toBe(motion === "reduce" ? "none" : "rating-burst");
    if (motion === "reduce") {
      expect(pressed.dotOpacity).toBe("0"); // still, the dots are not drawn: only the colour changes
    }
    expect(pressed.fill).not.toBe("none"); // filled when chosen

    await page.keyboard.press("Tab");
    await expect(down).toBeFocused();
    await page.keyboard.press(" ");
    await expect(down).toHaveAttribute("aria-pressed", "true");
    await expect(up).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByRole("textbox", { name: /Câu trả lời chưa hữu ích ở điểm nào\?/ })).toBeVisible(); // 👎 still asks for a note

    // Icons are graphics, so AA asks 3:1 against the card (WCAG 1.4.11); the text level, 4.5:1, holds too.
    const card = page.locator("article", { has: up });
    const contrast = () =>
      card.evaluate((article) => {
        const rgba = (value: string) => (value.match(/[\d.]+/g) ?? []).map(Number);
        const luminance = ([r, g, b]: number[]) =>
          [r, g, b]
            .map((channel) => channel / 255)
            .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
            .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
        const background = luminance(rgba(getComputedStyle(article).backgroundColor));
        return Array.from(article.querySelectorAll("button[aria-pressed]")).map((button) => {
          const [lighter, darker] = [luminance(rgba(getComputedStyle(button).color)), background].sort((a, b) => b - a);
          return { name: `${button.getAttribute("aria-label")} pressed=${button.getAttribute("aria-pressed")}`, ratio: (lighter + 0.05) / (darker + 0.05) };
        });
      });
    const measured: { name: string; ratio: number }[] = [];
    for (const choose of [down, up]) {
      await choose.click(); // 👎 chosen (red, 👍 grey), then 👍 (green, 👎 grey)
      for (const theme of ["light", "dark"]) {
        await page.evaluate((name) => {
          if (name === "dark") document.documentElement.dataset.theme = "dark";
          else delete document.documentElement.dataset.theme;
          document.getAnimations().forEach((animation) => animation.effect?.getComputedTiming().endTime !== Infinity && animation.finish());
        }, theme);
        measured.push(...(await contrast()).map(({ name, ratio }) => ({ name: `${theme}: ${name}`, ratio })));
      }
    }
    expect(measured).toHaveLength(8);
    for (const { name, ratio } of measured) {
      expect(ratio, name).toBeGreaterThanOrEqual(4.5);
    }
  });
}
