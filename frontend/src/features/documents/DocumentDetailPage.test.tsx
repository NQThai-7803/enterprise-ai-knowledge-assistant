import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "../../api/client";
import { ApiError } from "../../api/errors";
import { ToastProvider } from "../../components/feedback/ToastProvider";
import type { AuthenticatedUser, DocumentStatus } from "../../api/types";
import { contractDocument, contractDocumentForAdmin, contractManager } from "../../test/fixtures/contract";
import { DocumentDetailPage } from "./DocumentDetailPage";

vi.mock("../../api/client", () => ({
  apiClient: {
    documents: { detail: vi.fn(), status: vi.fn(), download: vi.fn(), delete: vi.fn(), reprocess: vi.fn() },
  },
}));
let currentUser: AuthenticatedUser = contractManager;
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => ({ user: currentUser }) }));

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={["/documents/uuid"]}>
          <Routes>
            <Route path="/documents/:documentId" element={<DocumentDetailPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("DocumentDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("crypto", { randomUUID: () => "toast-id" });
    currentUser = contractManager;
    vi.mocked(apiClient.documents.detail).mockResolvedValue({ data: contractDocument, meta: null });
    vi.mocked(apiClient.documents.status).mockResolvedValue({
      data: { id: "uuid", status: "PROCESSING", error_message: null, updated_at: "2026-11-20T08:00:00Z" },
      meta: null,
    });
  });

  it("shows the BR-1 version fields and a status-derived timeline", async () => {
    renderPage();

    expect(await screen.findByRole("heading", { level: 1, name: "Quy định nghỉ phép" })).toBeInTheDocument();
    expect(screen.getAllByText("ND-HR-007")).toHaveLength(2);
    expect(screen.getByText("1.0")).toBeInTheDocument();
    expect(screen.getByText("01/09/2026 – nay")).toBeInTheDocument();
    expect(screen.getByText("Đang hiệu lực")).toBeInTheDocument();
    expect(screen.getByText("178.1 KB")).toBeInTheDocument();
    expect(screen.getAllByText("Nhân sự")).not.toHaveLength(0);
    expect(await screen.findByRole("img", { name: "Đang chạy" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Phân quyền" })).not.toBeInTheDocument();
  });

  it("names the uploader and department only from the Admin response (BR-4 option a)", async () => {
    currentUser = { ...contractManager, role: "ADMIN", department_id: null, department_name: null };
    vi.mocked(apiClient.documents.detail).mockResolvedValue({ data: contractDocumentForAdmin, meta: null });
    renderPage();

    expect(await screen.findByText("Nguyễn Văn A")).toBeInTheDocument();
    expect(screen.getAllByText("Nhân sự")).not.toHaveLength(0);
  });

  it("tells a non-Admin only whether they uploaded it", async () => {
    vi.mocked(apiClient.documents.detail).mockResolvedValue({ data: { ...contractDocument, uploaded_by_me: true }, meta: null });
    renderPage();

    expect(await screen.findByText("Bạn đã tải lên")).toBeInTheDocument();
  });

  it("shows no uploader row to a non-Admin who did not upload it", async () => {
    renderPage();

    await screen.findByRole("heading", { level: 1, name: "Quy định nghỉ phép" });
    expect(screen.queryByText("Người tải lên")).not.toBeInTheDocument();
  });

  const withStatus = (
    status: DocumentStatus,
    errorMessage: string | null = null,
    errorCode: string | null = null,
    canDelete = true,
  ) =>
    vi.mocked(apiClient.documents.status).mockResolvedValue({
      data: {
        id: "uuid",
        status,
        error_message: errorMessage,
        error_code: errorCode,
        updated_at: "2026-11-20T08:00:00Z",
        can_delete: canDelete,
      },
      meta: null,
    });
  const steps = async () =>
    within(await screen.findByRole("region", { name: "Trạng thái xử lý" }))
      .getAllByRole("listitem")
      .map((step) => `${step.querySelector("[aria-label]")?.getAttribute("aria-label")}: ${step.querySelector("p")?.textContent}`);

  it.each([
    ["UPLOADED", ["Xong: Đã tải lên", "Chưa tới: Trích xuất và tạo embedding", "Chưa tới: Sẵn sàng"], true],
    ["PROCESSING", ["Xong: Đã tải lên", "Đang chạy: Đang trích xuất và tạo embedding", "Chưa tới: Sẵn sàng"], true],
    ["READY", ["Xong: Đã tải lên", "Xong: Đã trích xuất và tạo embedding", "Xong: Sẵn sàng"], false],
  ] as const)("shows the processing steps of %s", async (status, expected, inProgress) => {
    withStatus(status);
    renderPage();

    await waitFor(async () => expect(await steps()).toEqual(expected));
    expect(screen.queryAllByText("Bạn có thể rời trang này, hệ thống vẫn xử lý tiếp.")).toHaveLength(inProgress ? 1 : 0);
  });

  it("follows the processing on its own until the document is ready", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      renderPage();
      expect(await screen.findByText("Đang trích xuất và tạo embedding")).toBeInTheDocument();
      withStatus("READY");
      await act(() => vi.advanceTimersByTimeAsync(5_100));
      expect(await screen.findByText("Đã trích xuất và tạo embedding")).toBeInTheDocument();
      const asked = vi.mocked(apiClient.documents.status).mock.calls.length;
      await act(() => vi.advanceTimersByTimeAsync(20_000));
      expect(apiClient.documents.status).toHaveBeenCalledTimes(asked); // ready: no more polling
    } finally {
      vi.useRealTimers();
    }
  });

  // The backend's fixed texts (app/document_processing/errors.py).
  it.each([
    ["Password-protected PDF files are not supported.", "Tệp PDF có mật khẩu.", "Bỏ mật khẩu của tệp."],
    ["The PDF file is invalid or corrupted.", "Tệp PDF bị hỏng hoặc không hợp lệ.", /lưu lại thành một tệp PDF mới/],
    ["No usable text was found in the document.", "Không đọc được chữ nào trong tệp.", /quét lại cho rõ nét/],
    ["The document exceeds the maximum OCR page count.", "Tài liệu dài hơn mức hệ thống xử lý được.", /Tách tài liệu/],
    ["The document processing operation failed.", "Hệ thống chưa xử lý được tệp này.", /Mở thử tệp trên máy/],
    [null, "Hệ thống chưa xử lý được tệp này.", /Mở thử tệp trên máy/],
  ])("explains a failure (%s) and what to do next", async (message, reason, fix) => {
    withStatus("FAILED", message);
    renderPage();

    expect(await screen.findByText(reason)).toBeInTheDocument();
    expect(screen.getByText(fix)).toBeInTheDocument();
    expect(screen.getByText(/^Xóa tài liệu này\./)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tải tệp lên lại" })).toHaveAttribute("href", "/documents/upload");
    if (message) {
      expect(screen.queryByText(message)).not.toBeInTheDocument(); // English: kept in the tooltip
      expect(screen.getByTitle(message)).toBeInTheDocument();
    }
  });

  // BR-7 (#151): the code decides, whatever the words say; the words are only a fallback without a code.
  it.each([
    ["ENCRYPTED_PDF", "Tệp PDF có mật khẩu.", "Bỏ mật khẩu của tệp."],
    ["INVALID_PDF", "Tệp PDF bị hỏng hoặc không hợp lệ.", /lưu lại thành một tệp PDF mới/],
    ["PDF_NO_USABLE_TEXT", "Không đọc được chữ nào trong tệp.", /quét lại cho rõ nét/],
    ["PDF_PAGE_LIMIT_EXCEEDED", "Tài liệu dài hơn mức hệ thống xử lý được.", /Tách tài liệu/],
    ["EMBEDDING_PROVIDER_UNAVAILABLE", "Hệ thống chưa xử lý được tệp này.", /Mở thử tệp trên máy/],
  ])("explains a failure by its code (%s)", async (code, reason, fix) => {
    withStatus("FAILED", "Password-protected PDF files are not supported. (wording that may change)", code);
    renderPage();

    expect(await screen.findByText(reason)).toBeInTheDocument();
    expect(screen.getByText(fix)).toBeInTheDocument();
  });

  it.each(["STAFF", "MANAGER"] as const)("sends a %s who may not delete it to someone who can", async (role) => {
    currentUser = { ...contractManager, role };
    withStatus("FAILED", "The PDF file is invalid or corrupted.", null, false);
    renderPage();

    expect(await screen.findByText(/Hãy báo người tải lên hoặc quản trị viên/)).toBeInTheDocument();
    expect(screen.queryByText(/^Xóa tài liệu này\./)).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Tải tệp lên lại" })).not.toBeInTheDocument();
  });

  const withFailure = (canReprocess: boolean) =>
    vi.mocked(apiClient.documents.status).mockResolvedValue({
      data: {
        id: "uuid",
        status: "FAILED",
        error_message: null,
        error_code: "EMBEDDING_PROVIDER_UNAVAILABLE",
        updated_at: "2026-11-20T08:00:00Z",
        can_reprocess: canReprocess,
      },
      meta: null,
    });

  it("processes a failed document again and follows it", async () => {
    withFailure(true);
    vi.mocked(apiClient.documents.reprocess).mockImplementation(async () => {
      withStatus("UPLOADED");
      return { data: { id: "uuid", status: "UPLOADED", error_message: null, updated_at: "2026-11-20T08:01:00Z" }, meta: null };
    });
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "Xử lý lại" }));

    expect(apiClient.documents.reprocess).toHaveBeenCalledExactlyOnceWith("uuid");
    expect(await screen.findByText("Đang chờ đến lượt xử lý")).toBeInTheDocument();
    expect(screen.getByText("Đã đưa tài liệu vào hàng đợi")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Xử lý lại" })).not.toBeInTheDocument();
  });

  it("says why a document could not be queued, and keeps the button", async () => {
    withFailure(true);
    vi.mocked(apiClient.documents.reprocess).mockRejectedValue(
      new ApiError({ code: "DOCUMENT_QUEUE_UNAVAILABLE", message: "The document could not be queued.", status: 503 }),
    );
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "Xử lý lại" }));

    expect(await screen.findByText("Chưa đưa được tài liệu vào hàng đợi. Thử lại sau ít phút.")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Xử lý lại" })).toBeEnabled();
  });

  it("offers no reprocessing to a user who does not manage the document", async () => {
    withFailure(false);
    renderPage();

    expect(await screen.findByText("Hệ thống chưa xử lý được tệp này.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Xử lý lại" })).not.toBeInTheDocument();
  });

  it.each(["UPLOADED", "PROCESSING", "READY"] as const)("offers no reprocessing of a document in %s", async (status) => {
    withStatus(status);
    renderPage();

    await waitFor(async () => expect((await steps())[0]).toBe("Xong: Đã tải lên"));
    expect(screen.queryByRole("button", { name: "Xử lý lại" })).not.toBeInTheDocument();
  });

  const withCanDelete = (canDelete: boolean | undefined, status: DocumentStatus = "READY") =>
    vi.mocked(apiClient.documents.status).mockResolvedValue({
      data: { id: "uuid", status, error_message: null, updated_at: "2026-11-20T08:00:00Z", can_delete: canDelete },
      meta: null,
    });
  const deleteButton = () => screen.queryByRole("button", { name: "Xóa" });
  /** The time of the last check is on the page only once the status has arrived. */
  const statusShown = () => waitFor(() => expect(screen.getByText(/^Kiểm tra lần cuối/)).not.toHaveTextContent("Không có"));

  it.each(["STAFF", "MANAGER", "ADMIN"] as const)("offers Delete to a %s whom the server lets delete", async (role) => {
    currentUser = { ...contractManager, role };
    withCanDelete(true);
    renderPage();

    expect(await screen.findByRole("button", { name: "Xóa" })).toBeInTheDocument();
  });

  it.each([
    ["STAFF", false],
    ["MANAGER", false],
    ["MANAGER", undefined], // a server older than can_delete
  ] as const)("offers no Delete to a %s when can_delete is %s", async (role, canDelete) => {
    currentUser = { ...contractManager, role };
    withCanDelete(canDelete);
    renderPage();

    await screen.findByRole("heading", { level: 1, name: "Quy định nghỉ phép" });
    await statusShown();
    expect(deleteButton()).not.toBeInTheDocument();
  });

  it("offers no Delete while the status is loading", async () => {
    vi.mocked(apiClient.documents.status).mockReturnValue(new Promise(() => undefined));
    renderPage();

    await screen.findByRole("heading", { level: 1, name: "Quy định nghỉ phép" });
    expect(deleteButton()).not.toBeInTheDocument();
  });

  it("offers no Delete when the status cannot be loaded", async () => {
    vi.mocked(apiClient.documents.status).mockRejectedValue(new Error("network"));
    renderPage();

    await screen.findByRole("heading", { level: 1, name: "Quy định nghỉ phép" });
    await waitFor(() => expect(apiClient.documents.status).toHaveBeenCalled());
    await act(async () => undefined);
    expect(deleteButton()).not.toBeInTheDocument();
  });

  it("takes Delete away when a later check of the status fails, and gives it back after a good one", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      withCanDelete(true, "PROCESSING");
      renderPage();
      expect(await screen.findByRole("button", { name: "Xóa" })).toBeInTheDocument();

      vi.mocked(apiClient.documents.status).mockRejectedValue(new Error("network"));
      await act(() => vi.advanceTimersByTimeAsync(5_100));
      await waitFor(() => expect(deleteButton()).not.toBeInTheDocument());

      withCanDelete(true, "PROCESSING");
      await act(() => vi.advanceTimersByTimeAsync(5_100));
      expect(await screen.findByRole("button", { name: "Xóa" })).toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("asks before deleting, in the artboard's words", async () => {
    withCanDelete(true);
    renderPage();

    await userEvent.click(await screen.findByRole("button", { name: "Xóa" }));
    expect(screen.getByRole("dialog", { name: "Xóa tài liệu này?" })).toBeInTheDocument();
  });
});
