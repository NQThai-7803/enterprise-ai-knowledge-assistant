import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { useState } from "react";
import { apiClient } from "../../api/client";
import type { AuthenticatedUser, FeedbackRating, FeedbackReportItem } from "../../api/types";
import { PageHeader } from "../../components/layout/PageHeader";
import { Badge } from "../../components/ui/Badge";
import { FieldWrapper, SelectInput } from "../../components/ui/Field";
import { Pagination } from "../../components/ui/Pagination";
import { EmptyState, ErrorState, LoadingState } from "../../components/ui/State";
import { formatDateTime } from "../../lib/format";
import { feedbackRatingLabels } from "../../lib/labels";
import { visibleDepartmentName } from "../../lib/permissions";
import { useAuth } from "../auth/AuthProvider";

const RATING_FILTERS: { value: FeedbackRating | ""; label: string }[] = [
  { value: "", label: "Tất cả" },
  { value: "HELPFUL", label: feedbackRatingLabels.HELPFUL },
  { value: "NOT_HELPFUL", label: feedbackRatingLabels.NOT_HELPFUL },
];

export function FeedbackPage() {
  const { user } = useAuth();
  // T06 (#137): GET /feedback is Admin-only; a Manager reads their Department's counts and nothing else.
  return user?.role === "ADMIN" ? <FeedbackReport /> : <DepartmentCounts departmentName={user?.department_name ?? null} />;
}

function DepartmentCounts({ departmentName }: { departmentName: string | null }) {
  const summaryQuery = useQuery({ queryKey: ["feedback-summary"], queryFn: () => apiClient.feedback.summary() });
  // API_SPEC §9: one item for the Manager's Department, or [] while it has no feedback.
  const counts = summaryQuery.data?.data[0] ?? { helpful: 0, not_helpful: 0 };

  return (
    <div>
      <PageHeader
        title="Phản hồi câu trả lời"
        description="Số lượt đánh giá câu trả lời của người dùng trong phòng ban của bạn. Từng đánh giá và ghi chú chỉ quản trị viên xem được."
      />
      {summaryQuery.isLoading ? <LoadingState label="Đang tải số lượt đánh giá" rows={2} /> : null}
      {summaryQuery.isError ? (
        <ErrorState
          title="Không tải được số lượt đánh giá"
          error={summaryQuery.error}
          onRetry={() => void summaryQuery.refetch()}
        />
      ) : null}
      {summaryQuery.data ? (
        <section aria-label="Số lượt đánh giá của phòng ban">
          {departmentName ? (
            <p className="mb-3 text-sm text-muted">
              Phòng ban: <span className="font-medium text-ink">{departmentName}</span>
            </p>
          ) : null}
          <dl className="grid max-w-xl gap-4 sm:grid-cols-2">
            {(
              [
                ["HELPFUL", counts.helpful],
                ["NOT_HELPFUL", counts.not_helpful],
              ] as const
            ).map(([rating, count]) => (
              <div key={rating} className="rounded-xl border border-border/70 bg-surface px-5 py-4">
                <dt className="text-sm text-muted">{feedbackRatingLabels[rating]}</dt>
                <dd className="mt-1 text-3xl font-semibold tabular-nums text-ink">{count}</dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}
    </div>
  );
}

function FeedbackReport() {
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [rating, setRating] = useState<FeedbackRating | "">("");
  const [departmentId, setDepartmentId] = useState("");

  const feedbackQuery = useQuery({
    queryKey: ["feedback", page, rating, departmentId],
    queryFn: () =>
      apiClient.feedback.list({
        page,
        page_size: 20,
        rating: rating || undefined,
        department_id: departmentId || undefined,
      }),
  });

  const departmentsQuery = useQuery({
    queryKey: ["departments", "feedback-filter"],
    queryFn: () => apiClient.departments.list({ page: 1, page_size: 100 }),
    staleTime: 5 * 60_000,
  });

  const rows = feedbackQuery.data?.data ?? [];

  return (
    <div>
      {/* D-1: question and answer text are never shown here (API_SPEC §9 does not return them). */}
      <PageHeader
        title="Phản hồi câu trả lời"
        description="Đánh giá của người dùng cho từng câu trả lời. Nội dung câu hỏi và câu trả lời không hiện ở đây để giữ riêng tư."
      />
      <section className="mb-5 flex flex-wrap items-end gap-4" aria-label="Bộ lọc phản hồi">
        <div role="group" aria-label="Lọc theo đánh giá" className="inline-flex rounded-token bg-elevated p-1">
          {RATING_FILTERS.map((option) => (
            <button
              key={option.value || "all"}
              type="button"
              aria-pressed={rating === option.value}
              className={clsx(
                "rounded-[6px] px-3.5 py-1.5 text-sm transition",
                rating === option.value ? "bg-surface font-medium text-ink shadow-sm" : "text-muted hover:text-ink",
              )}
              onClick={() => {
                setPage(1);
                setRating(option.value);
              }}
            >
              {option.label}
            </button>
          ))}
        </div>
        <div className="w-60">
          <FieldWrapper id="feedback-department" label="Phòng ban">
            <SelectInput
              id="feedback-department"
              value={departmentId}
              onChange={(event) => {
                setPage(1);
                setDepartmentId(event.target.value);
              }}
            >
              <option value="">Tất cả phòng ban</option>
              {(departmentsQuery.data?.data ?? []).map((department) => (
                <option key={department.id} value={department.id}>
                  {department.name}
                </option>
              ))}
            </SelectInput>
          </FieldWrapper>
        </div>
        {feedbackQuery.data ? (
          <p className="ml-auto text-sm text-muted">{feedbackQuery.data.meta.total} phản hồi</p>
        ) : null}
      </section>

      {feedbackQuery.isLoading ? <LoadingState label="Đang tải phản hồi" /> : null}
      {feedbackQuery.isError ? (
        <ErrorState
          title="Không tải được phản hồi"
          error={feedbackQuery.error}
          onRetry={() => void feedbackQuery.refetch()}
        />
      ) : null}
      {!feedbackQuery.isLoading && !feedbackQuery.isError && rows.length === 0 ? (
        <EmptyState title="Chưa có phản hồi phù hợp" />
      ) : null}
      {rows.length ? (
        <>
          <ul className="flex flex-col gap-3">
            {rows.map((row) => (
              <li key={row.id} className="rounded-xl border border-border/70 bg-surface px-5 py-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge tone={row.rating === "HELPFUL" ? "success" : "warning"}>{feedbackRatingLabels[row.rating]}</Badge>
                  <span className="text-xs text-muted">{formatDateTime(row.updated_at)}</span>
                </div>
                <p className="mt-3 text-sm text-ink/80">
                  <span className="text-muted">Ghi chú: </span>
                  {row.reason ?? "Không có ghi chú."}
                </p>
                <p className="mt-3 text-xs text-muted">
                  {/* BR-4 option (a): names only when the response carries them (Admin). */}
                  {[row.user_full_name, departmentText(row, user)].filter(Boolean).join(" · ")}
                </p>
              </li>
            ))}
          </ul>
          {feedbackQuery.data?.meta ? <Pagination meta={feedbackQuery.data.meta} onPageChange={setPage} /> : null}
        </>
      ) : null}
    </div>
  );
}

function departmentText(row: FeedbackReportItem, user: AuthenticatedUser | null): string {
  if (!row.department_id) {
    return "Không thuộc phòng ban";
  }
  return visibleDepartmentName(row.department_id, row.department_name, user) ?? "Phòng ban";
}
