import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "../../api/client";
import { ApiError } from "../../api/errors";
import type { AuthenticatedUser, FeedbackReportItem } from "../../api/types";
import { contractManager } from "../../test/fixtures/contract";
import { FeedbackPage } from "./FeedbackPage";

let currentUser: AuthenticatedUser = contractManager;
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => ({ user: currentUser }) }));
vi.mock("../../api/client", () => ({
  apiClient: { feedback: { list: vi.fn(), summary: vi.fn() }, departments: { list: vi.fn() } },
}));

const item: FeedbackReportItem = {
  id: "fb-1",
  message_id: "m-1",
  rating: "NOT_HELPFUL",
  reason: "Chính sách nghỉ có nêu thâm niên nhưng hệ thống không trả lời.",
  user_id: "uuid",
  department_id: "uuid",
  created_at: "2026-11-15T09:42:00Z",
  updated_at: "2026-11-15T09:42:00Z",
};

function renderPage() {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <FeedbackPage />
    </QueryClientProvider>,
  );
}

describe("FeedbackPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(apiClient.departments.list).mockResolvedValue({ data: [], meta: { page: 1, page_size: 100, total: 0, total_pages: 0 } });
  });

  it("shows the submitter and department names an Admin receives (BR-4 option a)", async () => {
    currentUser = { ...contractManager, role: "ADMIN", department_id: null, department_name: null };
    vi.mocked(apiClient.feedback.list).mockResolvedValue({
      data: [{ ...item, user_full_name: "Staff UAT", department_name: "UAT-KNOWLEDGE" }],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
    });
    renderPage();

    expect(await screen.findByText("Staff UAT · UAT-KNOWLEDGE")).toBeInTheDocument();
    expect(screen.getByText("Chưa hữu ích", { selector: "span" })).toBeInTheDocument();
    expect(screen.getByText("1 phản hồi")).toBeInTheDocument();
    expect(screen.getByLabelText("Phòng ban")).toBeInTheDocument();
    expect(apiClient.feedback.summary).not.toHaveBeenCalled();
  });

  // T06 (#137): GET /feedback answers a Manager 403; their page shows the Department's counts only.
  it("shows a Manager their Department's two counts and never asks for the rows", async () => {
    currentUser = contractManager;
    vi.mocked(apiClient.feedback.summary).mockResolvedValue({
      data: [{ department_id: "uuid", helpful: 12, not_helpful: 3 }],
      meta: null,
    });
    renderPage();

    const counts = await screen.findByRole("region", { name: "Số lượt đánh giá của phòng ban" });
    expect(within(counts).getByText("Nhân sự")).toBeInTheDocument();
    expect(within(counts).getByText("Hữu ích").nextElementSibling).toHaveTextContent("12");
    expect(within(counts).getByText("Chưa hữu ích").nextElementSibling).toHaveTextContent("3");
    expect(apiClient.feedback.list).not.toHaveBeenCalled();
    expect(apiClient.departments.list).not.toHaveBeenCalled();
    expect(screen.queryByRole("group", { name: "Lọc theo đánh giá" })).not.toBeInTheDocument();
    expect(screen.queryByText(/Ghi chú:/)).not.toBeInTheDocument();
  });

  it("shows a Manager 0 and 0 while their Department has no feedback", async () => {
    currentUser = contractManager;
    vi.mocked(apiClient.feedback.summary).mockResolvedValue({ data: [], meta: null });
    renderPage();

    const counts = await screen.findByRole("region", { name: "Số lượt đánh giá của phòng ban" });
    expect(within(counts).getByText("Hữu ích").nextElementSibling).toHaveTextContent("0");
    expect(within(counts).getByText("Chưa hữu ích").nextElementSibling).toHaveTextContent("0");
  });

  it("tells a Manager without a Department why there is nothing to show", async () => {
    currentUser = { ...contractManager, department_id: null, department_name: null };
    vi.mocked(apiClient.feedback.summary).mockRejectedValue(
      new ApiError({ code: "FEEDBACK_REPORT_SCOPE_UNAVAILABLE", message: "No department.", status: 403 }),
    );
    renderPage();

    expect(await screen.findByText("Bạn chưa thuộc phòng ban nào nên chưa xem được báo cáo này.")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Số lượt đánh giá của phòng ban" })).not.toBeInTheDocument();
  });
});
