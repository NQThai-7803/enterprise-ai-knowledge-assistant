import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes, useParams } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/errors";
import { apiClient } from "../../api/client";
import type { AuthenticatedUser, Department, ListResponse } from "../../api/types";
import { ToastProvider } from "../../components/feedback/ToastProvider";
import { appConfig } from "../../lib/config";
import { contractDocument, contractManager } from "../../test/fixtures/contract";
import { RunningAnswersProvider, RunningAnswersStore } from "../chat/runningAnswers";
import { DocumentUploadPage } from "./DocumentUploadPage";

vi.mock("../../api/client", () => ({
  apiClient: {
    departments: { list: vi.fn() },
    documents: { upload: vi.fn(), list: vi.fn(), uploadLimits: vi.fn() },
  },
}));

const admin: AuthenticatedUser = { ...contractManager, id: "admin-uuid", role: "ADMIN", department_id: null, department_name: null };
let currentUser: AuthenticatedUser = admin;
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => ({ user: currentUser }) }));

const department: Department = {
  id: "department-uuid-1",
  name: "UAT Knowledge Operations",
  code: "UAT-KNOWLEDGE",
  description: null,
  created_at: "2026-08-09T00:00:00Z",
};

function listResponse<T>(data: T[]): ListResponse<T> {
  return { data, meta: { page: 1, page_size: 100, total: data.length, total_pages: data.length ? 1 : 0 } };
}

const pdf = () => new File(["pdf"], "nghi-phep.pdf", { type: "application/pdf" });
const fileInput = () => screen.getByLabelText("Tệp tài liệu");
const scope = (name: RegExp) => screen.getByRole("radio", { name });

async function fillRequired(user: ReturnType<typeof userEvent.setup>) {
  await user.upload(fileInput(), pdf());
  await user.type(screen.getByLabelText("Tiêu đề"), "Quy định nghỉ phép");
}

describe("DocumentUploadPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    currentUser = admin;
    vi.stubGlobal("crypto", { randomUUID: () => "toast-id" });
    vi.mocked(apiClient.departments.list).mockResolvedValue(listResponse([department]));
    vi.mocked(apiClient.documents.list).mockResolvedValue(listResponse([contractDocument]));
    vi.mocked(apiClient.documents.upload).mockResolvedValue({ data: contractDocument, meta: null });
    vi.mocked(apiClient.documents.uploadLimits).mockRejectedValue(
      new ApiError({ code: "INTERNAL_ERROR", message: "Unexpected error.", status: 500 }),
    );
  });

  it("lets an Admin pick any department and sends its id", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await fillRequired(user);
    await user.click(scope(/^Phòng ban/));
    await screen.findByRole("option", { name: "UAT Knowledge Operations (UAT-KNOWLEDGE)" });
    await user.selectOptions(screen.getByLabelText("Phòng ban"), department.id);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() =>
      expect(apiClient.documents.upload).toHaveBeenCalledWith(
        expect.objectContaining({ access_scope: "DEPARTMENT", department_id: department.id }),
      ),
    );
  });

  it("blocks a department upload without a department", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await fillRequired(user);
    await user.click(scope(/^Phòng ban/));
    await screen.findByRole("option", { name: "UAT Knowledge Operations (UAT-KNOWLEDGE)" });
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    expect(await screen.findByText("Chọn phòng ban.")).toBeInTheDocument();
    expect(apiClient.documents.upload).not.toHaveBeenCalled();
  });

  it("shows a retry state when departments cannot load", async () => {
    const user = userEvent.setup();
    vi.mocked(apiClient.departments.list).mockRejectedValueOnce(new Error("network"));
    renderUploadPage();

    await user.click(scope(/^Phòng ban/));

    expect(await screen.findByRole("alert")).toHaveTextContent("Không tải được danh sách phòng ban.");
    expect(screen.getByRole("button", { name: "Thử lại" })).toBeInTheDocument();
  });

  it("sends no department for a private upload", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() =>
      expect(apiClient.documents.upload).toHaveBeenCalledWith(
        expect.objectContaining({ access_scope: "PRIVATE", department_id: null, lifecycle_status: "ACTIVE" }),
      ),
    );
  });

  it("limits a Manager to PRIVATE or their own department, chosen by hand (BR-1 rule 3)", async () => {
    currentUser = contractManager;
    const user = userEvent.setup();
    renderUploadPage();

    expect(scope(/^Toàn công ty/)).toBeDisabled();
    await fillRequired(user);
    await user.click(scope(/^Phòng ban/));
    const select = screen.getByLabelText("Phòng ban");
    expect(select).toHaveValue("");
    expect(within(select).getAllByRole("option").map((option) => option.textContent)).toEqual(["Chọn phòng ban", "Nhân sự"]);
    expect(apiClient.departments.list).not.toHaveBeenCalled();

    await user.selectOptions(select, "uuid");
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() =>
      expect(apiClient.documents.upload).toHaveBeenCalledWith(
        expect.objectContaining({ access_scope: "DEPARTMENT", department_id: "uuid" }),
      ),
    );
  });

  it("disables the department scope for a Manager without a department", () => {
    currentUser = { ...contractManager, department_id: null, department_name: null };
    renderUploadPage();

    expect(scope(/^Phòng ban/)).toBeDisabled();
    expect(screen.getByText("Bạn chưa thuộc phòng ban nào")).toBeInTheDocument();
  });

  it("sends the BR-1 version fields from the contract example", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await fillRequired(user);
    await user.type(screen.getByLabelText("Mã tài liệu"), "ND-HR-007");
    await user.type(screen.getByLabelText("Phiên bản"), "1.0");
    fireEvent.change(screen.getByLabelText("Hiệu lực từ"), { target: { value: "2026-09-01" } });
    await user.selectOptions(screen.getByLabelText("Vòng đời"), "DRAFT");
    expect(screen.getByText("Bản nháp vẫn hiện trong danh sách nhưng không được dùng để trả lời.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() =>
      expect(apiClient.documents.upload).toHaveBeenCalledWith(
        expect.objectContaining({
          document_code: "ND-HR-007",
          document_version: "1.0",
          effective_from: "2026-09-01",
          effective_to: null,
          lifecycle_status: "DRAFT",
          supersedes_document_id: null,
        }),
      ),
    );
  });

  describe("a document code that is already in use", () => {
    const old = { ...contractDocument, id: "old", document_code: "nd-hr-009", document_version: "1.0", title: "Nội quy cũ" };
    const other = { ...contractDocument, id: "other", document_code: "ND-HR-0091", title: "Tài liệu khác" };

    async function typeCode(user: ReturnType<typeof userEvent.setup>, code: string) {
      await user.click(screen.getByText(/Thông tin phiên bản/));
      await user.type(screen.getByLabelText("Mã tài liệu"), code);
      await user.tab();
    }

    beforeEach(() => {
      vi.mocked(apiClient.documents.list).mockResolvedValue(listResponse([old, other]));
    });

    it("warns with the documents the caller can see, and does not block the upload", async () => {
      const user = userEvent.setup();
      renderUploadPage();
      await fillRequired(user);
      await typeCode(user, " ND-HR-009 ");

      const warning = await screen.findByRole("status", { name: "Mã tài liệu đã có" });
      expect(warning).toHaveTextContent("Nội quy cũ (phiên bản 1.0)");
      expect(warning).not.toHaveTextContent("Tài liệu khác");
      expect(apiClient.documents.list).toHaveBeenCalledWith({ page: 1, page_size: 100, search: "ND-HR-009" });

      await user.click(screen.getByRole("button", { name: "Tải lên" }));
      await waitFor(() => expect(apiClient.documents.upload).toHaveBeenCalled());
    });

    it("says nothing once the replaced document is chosen", async () => {
      const user = userEvent.setup();
      renderUploadPage();
      await typeCode(user, "ND-HR-009");
      await screen.findByRole("status", { name: "Mã tài liệu đã có" });

      await user.selectOptions(screen.getByLabelText("Thay thế tài liệu"), "old");

      expect(screen.queryByRole("status", { name: "Mã tài liệu đã có" })).not.toBeInTheDocument();
    });

    it("says nothing for a code no document has", async () => {
      const user = userEvent.setup();
      renderUploadPage();
      await typeCode(user, "ND-HR-00");

      await waitFor(() =>
        expect(apiClient.documents.list).toHaveBeenCalledWith({ page: 1, page_size: 100, search: "ND-HR-00" }),
      );
      expect(screen.queryByRole("status", { name: "Mã tài liệu đã có" })).not.toBeInTheDocument();
    });
  });

  it("checks the effective dates before sending", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await fillRequired(user);
    fireEvent.change(screen.getByLabelText("Hiệu lực từ"), { target: { value: "2026-09-01" } });
    fireEvent.change(screen.getByLabelText("Hiệu lực đến"), { target: { value: "2026-08-01" } });
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    expect(await screen.findByText("Ngày hết hiệu lực không được trước ngày bắt đầu hiệu lực.")).toBeInTheDocument();
    expect(apiClient.documents.upload).not.toHaveBeenCalled();
  });

  it("puts BR-10 422 details on their fields (contract example) and keeps the rest as a form error", async () => {
    const user = userEvent.setup();
    vi.mocked(apiClient.documents.upload).mockRejectedValueOnce(
      new ApiError({
        code: "VALIDATION_ERROR",
        message: "effective_to must not precede effective_from.",
        status: 422,
        details: [
          { field: "effective_to", code: "INVALID_RANGE", message: "effective_to must not precede effective_from." },
          { field: "title", code: "TOO_LONG", message: "title is too long." },
          { field: null, code: "INVALID", message: "Request is invalid." },
        ],
      }),
    );
    renderUploadPage();

    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    expect(await screen.findByText("Ngày hết hiệu lực không được trước ngày bắt đầu hiệu lực.")).toBeInTheDocument();
    expect(screen.getByText("Nội dung quá dài.")).toBeInTheDocument();
    expect(screen.getAllByRole("alert").map((node) => node.textContent)).toContain("Giá trị không hợp lệ.");
    expect(screen.queryByText(/must not precede/)).not.toBeInTheDocument();
  });

  it("shows any other 422 and a 403 as a form error", async () => {
    const user = userEvent.setup();
    vi.mocked(apiClient.documents.upload)
      .mockRejectedValueOnce(new ApiError({ code: "VALIDATION_ERROR", message: "Request is invalid", status: 422 }))
      .mockRejectedValueOnce(new ApiError({ code: "FORBIDDEN", message: "Forbidden", status: 403 }));
    renderUploadPage();

    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Dữ liệu gửi lên chưa hợp lệ.");

    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(await screen.findByText("Bạn không được tải lên với phạm vi hoặc phòng ban này.")).toBeInTheDocument();
  });

  it("removes the chosen file", async () => {
    const user = userEvent.setup();
    renderUploadPage();

    await user.upload(fileInput(), pdf());
    expect(screen.getByText("nghi-phep.pdf")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Bỏ tệp đã chọn" }));

    expect(screen.queryByText("nghi-phep.pdf")).not.toBeInTheDocument();
  });

  it.each([
    ["cong-tac-phi.pdf", "application/pdf", "PDF"],
    ["quyet-dinh.png", "image/png", "PNG"],
    ["bien-ban.jpg", "image/jpeg", "JPG"],
    ["bien-ban.jpeg", "image/jpeg", "JPEG"],
    ["QUYET-DINH.PNG", "image/png", "PNG"],
  ])("accepts %s (%s) and sends it", async (name, type, badge) => {
    const user = userEvent.setup();
    renderUploadPage();

    const file = new File(["x"], name, { type });
    await user.upload(fileInput(), file);
    expect(screen.getByText(badge)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Tiêu đề"), "Quy định nghỉ phép");
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    await waitFor(() => expect(apiClient.documents.upload).toHaveBeenCalledWith(expect.objectContaining({ file })));
  });

  it.each([
    ["hop-dong.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
    ["hop-dong.docx", "application/pdf"], // the extension is not accepted
    ["quyet-dinh.png", "application/pdf"], // the extension and the MIME type do not match
    ["quyet-dinh.pdf", ""], // the browser does not know the type; the server would answer 415
    ["quyet-dinh", "application/pdf"], // no extension
  ])("refuses %s (%s) as soon as it is chosen", async (name, type) => {
    // A drop, or "All files" in the dialog, passes by the input's accept.
    const user = userEvent.setup({ applyAccept: false });
    renderUploadPage();

    await user.upload(fileInput(), new File(["x"], name, { type }));
    expect(await screen.findByText("Chỉ nhận PDF, PNG, JPEG.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Tiêu đề"), "Hợp đồng");
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(apiClient.documents.upload).not.toHaveBeenCalled();
  });

  it("offers PDF, PNG and JPEG in the file dialog", () => {
    renderUploadPage();

    expect(fileInput()).toHaveAttribute("accept", ".pdf,application/pdf,.png,image/png,.jpg,image/jpeg,.jpeg,image/jpeg");
  });

  const LIMIT = 25 * 1024 * 1024; // the backend's default max_upload_size_mb
  const sized = (size: number) => Object.defineProperty(pdf(), "size", { value: size });
  const TOO_LARGE = "Tệp vượt giới hạn 25 MB. Hãy nén hoặc tách tệp rồi chọn lại.";

  it("states the file rule and refuses a file over the limit as soon as it is chosen", async () => {
    const user = userEvent.setup();
    renderUploadPage();
    // The limits API failed (beforeEach): the page falls back to the configured 25 MB.
    await waitFor(() => expect(apiClient.documents.uploadLimits).toHaveBeenCalledTimes(1));
    expect(appConfig.maxUploadSizeMb).toBe(25);
    expect(screen.getByText("Chỉ nhận PDF, PNG, JPEG · tối đa 25 MB.")).toBeInTheDocument();

    await user.upload(fileInput(), sized(LIMIT + 1));
    expect(await screen.findByText(TOO_LARGE)).toBeInTheDocument();
    await user.type(screen.getByLabelText("Tiêu đề"), "Quy định nghỉ phép");
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(apiClient.documents.upload).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Bỏ tệp đã chọn" }));
    expect(screen.queryByText(TOO_LARGE)).not.toBeInTheDocument();
    await user.upload(fileInput(), sized(LIMIT));
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    await waitFor(() => expect(apiClient.documents.upload).toHaveBeenCalledTimes(1));
  });

  it("takes the limit from the server and checks the file against it (BR-19)", async () => {
    const user = userEvent.setup();
    const serverLimit = 10 * 1024 * 1024;
    vi.mocked(apiClient.documents.uploadLimits).mockResolvedValue({
      data: { max_upload_size_mb: 10, file_types: [{ mime_type: "application/pdf", extensions: [".pdf"] }] },
      meta: null,
    });
    renderUploadPage();
    expect(await screen.findByText("Chỉ nhận PDF, PNG, JPEG · tối đa 10 MB.")).toBeInTheDocument();
    expect(screen.getByText("Chỉ nhận PDF, PNG, JPEG · tối đa 10 MB · một tệp mỗi lần")).toBeInTheDocument();

    await user.upload(fileInput(), sized(serverLimit + 1));
    expect(await screen.findByText("Tệp vượt giới hạn 10 MB. Hãy nén hoặc tách tệp rồi chọn lại.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Bỏ tệp đã chọn" }));
    await user.upload(fileInput(), sized(serverLimit));
    await user.type(screen.getByLabelText("Tiêu đề"), "Quy định nghỉ phép");
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    await waitFor(() => expect(apiClient.documents.upload).toHaveBeenCalledTimes(1));
  });

  it("names the limit on a 413, and says when the connection was lost", async () => {
    const user = userEvent.setup();
    vi.mocked(apiClient.documents.upload)
      .mockRejectedValueOnce(new ApiError({ code: "REQUEST_TOO_LARGE", message: "Request body is too large.", status: 413 }))
      .mockRejectedValueOnce(new TypeError("Failed to send the request."));
    renderUploadPage();

    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(TOO_LARGE);

    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    expect(await screen.findByText("Mất kết nối khi đang gửi tệp. Kiểm tra mạng rồi bấm Tải lên lần nữa.")).toBeInTheDocument();
  });

  /** An upload the test drives: its progress, its end, and the signal a logout aborts. */
  function heldUpload() {
    const held = {} as { progress: (sent: number) => void; finish: () => void; fail: (error: Error) => void; signal: AbortSignal };
    vi.mocked(apiClient.documents.upload).mockImplementationOnce(
      ({ onProgress, signal }) =>
        new Promise((resolve, reject) => {
          Object.assign(held, {
            progress: onProgress,
            finish: () => resolve({ data: contractDocument, meta: null }),
            fail: reject,
            signal,
          });
          signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        }),
    );
    return held;
  }

  it("shows how much is sent, then opens the document", async () => {
    const user = userEvent.setup();
    const upload = heldUpload();
    renderUploadPage();
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));

    const bar = await screen.findByRole("progressbar", { name: "Tiến độ tải lên" });
    expect(bar).toHaveAttribute("value", "0");
    act(() => upload.progress(0.426));
    expect(bar).toHaveAttribute("value", "42");
    expect(screen.getByText("42%")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Đang tải lên");
    act(() => upload.progress(1));
    expect(screen.getByRole("status")).toHaveTextContent("Đã gửi xong. Máy chủ đang kiểm tra tệp…");

    act(() => upload.finish());
    expect(await screen.findByText(`Trang tài liệu ${contractDocument.id}`)).toBeInTheDocument();
  });

  it("lets the user leave: the upload goes on and a toast opens the document", async () => {
    const user = userEvent.setup();
    const upload = heldUpload();
    renderUploadPage();
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    await screen.findByRole("progressbar");

    await user.click(screen.getByRole("link", { name: "Sang trang khác" }));
    expect(await screen.findByText("Trang khác")).toBeInTheDocument();
    expect(upload.signal.aborted).toBe(false);

    act(() => upload.finish());
    const openIt = await screen.findByRole("button", { name: "Mở tài liệu" });
    expect(screen.getByText("Trang khác")).toBeInTheDocument(); // not taken away from what they are doing
    await user.click(openIt);
    expect(await screen.findByText(`Trang tài liệu ${contractDocument.id}`)).toBeInTheDocument();
  });

  it("tells a failure after leaving, but nothing once the user has logged out", async () => {
    const user = userEvent.setup();
    const store = new RunningAnswersStore();
    const first = heldUpload();
    const { unmount } = renderUploadPage(store);
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    await screen.findByRole("progressbar");
    await user.click(screen.getByRole("link", { name: "Sang trang khác" }));
    act(() => first.fail(new ApiError({ code: "DUPLICATE_DOCUMENT", message: "x", status: 409 })));
    expect(await screen.findByText("Tải tài liệu lên không thành công")).toBeInTheDocument();
    expect(screen.getByText("Tệp này đã được tải lên trước đó.")).toBeInTheDocument();
    unmount();

    const second = heldUpload();
    renderUploadPage(store);
    await fillRequired(user);
    await user.click(screen.getByRole("button", { name: "Tải lên" }));
    await screen.findByRole("progressbar");
    await act(async () => store.clear()); // what a logout does (useSessionDataReset)
    expect(second.signal.aborted).toBe(true);
    await waitFor(() => expect(screen.queryByRole("progressbar")).not.toBeInTheDocument());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Tải tài liệu lên không thành công")).not.toBeInTheDocument();
  });
});

function renderUploadPage(store = new RunningAnswersStore()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <RunningAnswersProvider store={store}>
        <ToastProvider>
          <MemoryRouter initialEntries={["/documents/upload"]}>
            <Link to="/other">Sang trang khác</Link>
            <Routes>
              <Route path="/documents/upload" element={<DocumentUploadPage />} />
              <Route path="/documents/:documentId" element={<OpenedDocument />} />
              <Route path="/other" element={<p>Trang khác</p>} />
            </Routes>
          </MemoryRouter>
        </ToastProvider>
      </RunningAnswersProvider>
    </QueryClientProvider>,
  );
}

function OpenedDocument() {
  return <p>{`Trang tài liệu ${useParams().documentId}`}</p>;
}
