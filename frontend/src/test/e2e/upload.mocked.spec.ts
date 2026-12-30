import { expect, type Page, test } from "@playwright/test";

// The upload through a real browser's XMLHttpRequest (the unit tests play that part). Fake API.
const NOW = "2026-12-17T08:00:00Z";
const document_ = {
  id: "doc-9", title: "Quy định công tác phí", description: null, document_code: null, document_version: null,
  effective_from: null, effective_to: null, lifecycle_status: "ACTIVE", supersedes_document_id: null,
  original_filename: "cong-tac-phi.png", mime_type: "image/png", file_size: 8, status: "UPLOADED",
  access_scope: "PRIVATE", department_id: null, uploaded_by: "manager-1", uploaded_by_me: true, created_at: NOW, updated_at: NOW,
};

/** Made in the page: sending 25 MB to it through setInputFiles takes most of the test's time. */
const chooseFile = (page: Page, name: string, size: number, type = "application/pdf") =>
  page.getByLabel("Tệp tài liệu", { exact: true }).evaluate(
    (input: HTMLInputElement, file) => {
      const chosen = new DataTransfer();
      chosen.items.add(new File([new Uint8Array(file.size)], file.name, { type: file.type }));
      input.files = chosen.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    },
    { name, size, type },
  );

test("a manager uploads an image and follows its processing; a file over the server's limit is never sent", async ({ page }) => {
  await page.addInitScript(() => {
    sessionStorage.setItem("enterprise_ai_access_token", "test-access-token");
    sessionStorage.setItem("enterprise_ai_refresh_token", "test-refresh-token");
  });
  let uploads = 0;
  let status = "PROCESSING";
  await page.route("**/health/ready", (route) => route.fulfill({ json: { status: "ready", checks: {} } }));
  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({ json: { data: { id: "manager-1", email: "manager@example.test", full_name: "Manager", role: "MANAGER", department_id: null, department_name: null, is_active: true }, meta: null } }),
  );
  await page.route("**/api/v1/chat/active", (route) => route.fulfill({ json: { data: [], meta: null } }));
  await page.route("**/api/v1/documents/doc-9", (route) => route.fulfill({ json: { data: document_, meta: null } }));
  await page.route("**/api/v1/documents/doc-9/status", (route) =>
    route.fulfill({ json: { data: { id: "doc-9", status, error_message: null, updated_at: NOW }, meta: null } }),
  );
  // BR-19: a limit other than the 25 MB fallback, so the page must have read it.
  await page.route("**/api/v1/documents/upload-limits", (route) =>
    route.fulfill({
      json: { data: { max_upload_size_mb: 20, file_types: [{ mime_type: "application/pdf", extensions: [".pdf"] }] }, meta: null },
    }),
  );
  await page.route("**/api/v1/documents/upload", (route) => {
    uploads += 1;
    expect(Boolean(route.request().headers().authorization)).toBe(true);
    expect(route.request().headers()["content-type"]).toContain("multipart/form-data; boundary=");
    return route.fulfill({ status: 202, json: { data: document_, meta: null } });
  });

  await page.goto("/documents/upload");
  await expect(page.getByText("Chỉ nhận PDF, PNG, JPEG · tối đa 20 MB.")).toBeVisible();
  await chooseFile(page, "hop-dong.docx", 8, "application/vnd.openxmlformats-officedocument.wordprocessingml.document");
  await expect(page.getByText("Chỉ nhận PDF, PNG, JPEG.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Bỏ tệp đã chọn" }).click();
  await chooseFile(page, "lon.pdf", 20 * 1024 * 1024 + 1);
  await expect(page.getByText("Tệp vượt giới hạn 20 MB. Hãy nén hoặc tách tệp rồi chọn lại.")).toBeVisible();
  await page.getByLabel("Tiêu đề").fill("Quy định công tác phí");
  await page.getByRole("button", { name: "Tải lên" }).click();
  expect(uploads).toBe(0);

  await page.getByRole("button", { name: "Bỏ tệp đã chọn" }).click();
  await chooseFile(page, "cong-tac-phi.png", 8, "image/png");
  await page.getByRole("button", { name: "Tải lên" }).click();

  await expect(page).toHaveURL(/\/documents\/doc-9$/);
  expect(uploads).toBe(1);
  await expect(page.getByText("Đang trích xuất và tạo embedding")).toBeVisible();
  status = "READY";
  await expect(page.getByText("Đã trích xuất và tạo embedding")).toBeVisible({ timeout: 10_000 });
});
