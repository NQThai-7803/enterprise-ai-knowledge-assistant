import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatMessage, ClarifySuggestion, MyFeedback } from "../../api/types";
import { AnswerCard, type SendFeedback } from "./AnswerCard";

// API_SPEC §8 / BR-3 example of a stored NO_ANSWER message.
const noAnswerMessage: ChatMessage = {
  id: "uuid",
  role: "ASSISTANT",
  content: "Chưa có câu trả lời…",
  response_time_ms: 900,
  citations: [],
  created_at: "2026-11-20T08:00:00Z",
  grounding_status: "NO_ANSWER",
  segments: null,
};

const citation = {
  document_id: "doc-1",
  document_title: "Quy định nghỉ phép",
  chunk_id: "chunk-1",
  page_number: 4,
  excerpt: "Nhân viên được nghỉ 12 ngày phép năm.",
  evidence_text: null,
  relevance_score: 0.9,
  citation_order: 1,
};

// API_SPEC §8 BR-3 follow-up example: content and its segments.
const answeredMessage: ChatMessage = {
  id: "uuid-2",
  role: "ASSISTANT",
  content:
    "Nhân viên được nghỉ 12 ngày phép năm. [1] Chưa xác minh được từ tài liệu bạn được phép truy cập: mức phụ cấp.",
  segments: [
    { kind: "verified", text: "Nhân viên được nghỉ 12 ngày phép năm.", citation_ids: [1] },
    {
      kind: "unverified",
      text: "Chưa xác minh được từ tài liệu bạn được phép truy cập: mức phụ cấp.",
      citation_ids: [],
    },
  ],
  response_time_ms: 900,
  citations: [citation],
  created_at: "2026-11-20T08:00:00Z",
  grounding_status: "ANSWERED",
};

function renderMessage(message: ChatMessage) {
  return render(
    <AnswerCard
      content={message.content}
      citations={message.citations}
      citationMap={new Map([[1, 1]])}
      groundingStatus={message.grounding_status}
      segments={message.segments}
      createdAt={message.created_at}
      onCitationClick={vi.fn()}
      onFeedback={vi.fn()}
    />,
  );
}

describe("AnswerCard", () => {
  it("shows a NO_ANSWER message as a neutral unverified card without citations", () => {
    renderMessage(noAnswerMessage);

    expect(screen.getByText("Chưa xác minh được")).toBeInTheDocument();
    expect(screen.getByText("Chưa có câu trả lời…")).toBeInTheDocument();
    expect(screen.queryByText(/Có trích dẫn, hãy mở nguồn để kiểm tra/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Mở trích dẫn/ })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hữu ích" })).toBeInTheDocument();
  });

  it("renders the server's segments: unverified grey without numbers, verified with its chips", () => {
    renderMessage(answeredMessage);

    expect(screen.getByText(/Có trích dẫn, hãy mở nguồn để kiểm tra · 1 ý chưa xác minh/)).toBeInTheDocument();
    expect(screen.getByText("1 trích dẫn · chỉ từ tài liệu bạn được phép xem")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mở trích dẫn 1" })).toBeInTheDocument();
    expect(
      screen.getByText("Chưa xác minh được từ tài liệu bạn được phép truy cập: mức phụ cấp."),
    ).toHaveClass("text-muted");
    expect(screen.getByRole("button", { name: /Quy định nghỉ phép/ })).toHaveTextContent("Trang 4");
  });

  it("does not classify sentences by wording when segments are null", () => {
    renderMessage({ ...answeredMessage, segments: null });

    expect(screen.getByText("Có trích dẫn, hãy mở nguồn để kiểm tra")).toBeInTheDocument();
    expect(screen.queryByText(/ý chưa xác minh/)).not.toBeInTheDocument();
    expect(document.querySelector(".text-muted p, p .text-muted")).toBeNull();
    expect(screen.getByRole("button", { name: "Mở trích dẫn 1" })).toBeInTheDocument();
  });

  it("shows no verification label for an answer stored before grounding_status existed", () => {
    renderMessage({ ...answeredMessage, grounding_status: null, segments: null });

    expect(screen.queryByText(/Có trích dẫn, hãy mở nguồn để kiểm tra/)).not.toBeInTheDocument();
    expect(screen.queryByText("Chưa xác minh được")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mở trích dẫn 1" })).toBeInTheDocument();
  });
});

describe("AnswerCard feedback", () => {
  const scrollIntoView = vi.fn(); // jsdom has none
  beforeEach(() => {
    scrollIntoView.mockClear();
    Element.prototype.scrollIntoView = scrollIntoView;
  });

  /** Keeps the rating and note as the server does (BR-18); `send` answers whether it was saved. */
  function Rated({
    send,
    message = answeredMessage,
    saved = null,
  }: {
    send: SendFeedback;
    message?: ChatMessage;
    saved?: MyFeedback | null;
  }) {
    const [feedback, setFeedback] = useState<MyFeedback | null>(saved);
    return (
      <AnswerCard
        content={message.content}
        citations={message.citations}
        citationMap={new Map([[1, 1]])}
        groundingStatus={message.grounding_status}
        segments={message.segments}
        onCitationClick={vi.fn()}
        feedback={feedback}
        onFeedback={(next, note) => {
          setFeedback((current) => ({
            rating: next,
            reason: note ?? (next === current?.rating ? current.reason : null),
          }));
          return send(next, note);
        }}
      />
    );
  }
  const helpful = () => screen.getByRole("button", { name: "Hữu ích" });
  const notHelpful = () => screen.getByRole("button", { name: "Chưa hữu ích" });
  const noteBox = () => screen.queryByRole("textbox", { name: /Câu trả lời chưa hữu ích ở điểm nào\?/ });

  it("puts two icon buttons, named and titled, right under the answer and before its sources", () => {
    render(<Rated send={vi.fn()} />);

    for (const [button, label] of [[helpful(), "Hữu ích"], [notHelpful(), "Chưa hữu ích"]] as const) {
      expect(button).toHaveTextContent(""); // no words on screen: the icon, and the tooltip
      expect(button).toHaveAttribute("title", label);
      expect(button).toHaveClass("h-8", "w-8"); // a 32×32 target around a 16 px icon
      expect(button.querySelector("svg")).toHaveClass("h-4", "w-4");
    }
    const source = screen.getByRole("button", { name: /Quy định nghỉ phép/ });
    expect(notHelpful().compareDocumentPosition(source) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows which one is chosen, and does not send the same rating twice", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(true);
    render(<Rated send={send} />);
    expect(helpful()).toHaveAttribute("aria-pressed", "false");

    await user.click(helpful());
    await user.click(helpful());

    expect(helpful()).toHaveAttribute("aria-pressed", "true");
    expect(helpful()).toHaveClass("text-success");
    expect(notHelpful()).toHaveAttribute("aria-pressed", "false");
    expect(send.mock.calls).toEqual([["HELPFUL", undefined]]);
    expect(noteBox()).not.toBeInTheDocument();
  });

  it("works from the keyboard, and each press replays the bounce and the dots", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(true);
    render(<Rated send={send} />);
    expect(document.querySelector(".rating-pop, .rating-burst")).toBeNull(); // nothing moves on its own

    helpful().focus(); // after the answer's citation chip
    await user.keyboard("{Enter}");
    const firstIcon = helpful().querySelector("svg");
    expect(firstIcon).toHaveClass("rating-pop", "fill-current");
    expect(helpful().querySelectorAll(".rating-burst > span")).toHaveLength(6);

    await user.tab();
    expect(notHelpful()).toHaveFocus();
    await user.keyboard(" ");
    expect(notHelpful()).toHaveAttribute("aria-pressed", "true");
    expect(notHelpful()).toHaveClass("text-danger");
    expect(helpful()).toHaveAttribute("aria-pressed", "false");
    expect(helpful().querySelector("svg")).not.toHaveClass("fill-current");

    await user.click(helpful());
    expect(helpful().querySelector("svg")).not.toBe(firstIcon); // a new icon, so the animation starts over
    expect(send.mock.calls).toEqual([["HELPFUL", undefined], ["NOT_HELPFUL", undefined], ["HELPFUL", undefined]]);
  });

  it("saves 'Chưa hữu ích' at once, then takes an optional note", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(true);
    render(<Rated send={send} />);

    await user.click(notHelpful());
    expect(send.mock.calls).toEqual([["NOT_HELPFUL", undefined]]);
    expect(notHelpful()).toHaveAttribute("aria-pressed", "true");
    expect(noteBox()).toHaveAttribute("maxlength", "1000");
    // T06 (#137): a Manager sees only counts, so the note's only reader is an Admin.
    expect(noteBox()).toHaveAccessibleDescription("Chỉ quản trị viên đọc được góp ý này.");
    expect(screen.getByRole("button", { name: "Gửi góp ý" })).toBeDisabled(); // nothing written yet

    await user.type(noteBox()!, "  Sai số ngày  ");
    expect(scrollIntoView).toHaveBeenCalledTimes(1); // when it opens, not while typing
    await user.click(screen.getByRole("button", { name: "Gửi góp ý" }));

    expect(send).toHaveBeenLastCalledWith("NOT_HELPFUL", "Sai số ngày");
    await waitFor(() => expect(noteBox()).not.toBeInTheDocument());
    expect(notHelpful()).toHaveFocus();
  });

  it("keeps the note when it could not be sent, and skipping sends nothing more", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(false);
    render(<Rated send={send} message={noAnswerMessage} />);

    await user.click(notHelpful());
    await user.type(noteBox()!, "Thiếu mức phụ cấp");
    await user.click(screen.getByRole("button", { name: "Gửi góp ý" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Gửi góp ý" })).toBeEnabled());
    expect(noteBox()).toHaveValue("Thiếu mức phụ cấp");

    await user.click(screen.getByRole("button", { name: "Bỏ qua" }));
    expect(noteBox()).not.toBeInTheDocument();
    expect(send).toHaveBeenCalledTimes(2);
  });

  // BR-18: the history's my_feedback.
  it("shows the saved choice, and pressing it again opens the saved note without sending", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(true);
    render(<Rated send={send} saved={{ rating: "NOT_HELPFUL", reason: "Sai số ngày" }} />);
    expect(notHelpful()).toHaveAttribute("aria-pressed", "true");
    expect(helpful()).toHaveAttribute("aria-pressed", "false");

    await user.click(notHelpful());
    expect(noteBox()).toHaveValue("Sai số ngày");
    await user.click(screen.getByRole("button", { name: "Bỏ qua" }));
    expect(send).not.toHaveBeenCalled();
  });

  it("starts an empty note after another rating, as the server dropped the old one", async () => {
    const user = userEvent.setup();
    const send = vi.fn<SendFeedback>().mockResolvedValue(true);
    render(<Rated send={send} saved={{ rating: "NOT_HELPFUL", reason: "Sai số ngày" }} />);

    await user.click(helpful());
    expect(noteBox()).not.toBeInTheDocument();
    await user.click(notHelpful());
    expect(noteBox()).toHaveValue("");
    expect(send.mock.calls).toEqual([["HELPFUL", undefined], ["NOT_HELPFUL", undefined]]);
  });

  it("does not offer the note of a 'Hữu ích' rating, which the server drops on 'Chưa hữu ích'", async () => {
    const user = userEvent.setup();
    render(<Rated send={vi.fn<SendFeedback>().mockResolvedValue(true)} saved={{ rating: "HELPFUL", reason: "Rõ ràng" }} />);

    await user.click(notHelpful());
    expect(noteBox()).toHaveValue("");
  });
});

describe("AnswerCard refusal hints", () => {
  const UNACCENTED = /Câu hỏi có vẻ chưa gõ dấu/;
  const refuse = (question?: string) =>
    render(
      <AnswerCard
        content={noAnswerMessage.content}
        question={question}
        citations={[]}
        citationMap={undefined}
        groundingStatus="NO_ANSWER"
        segments={null}
        onCitationClick={vi.fn()}
      />,
    );

  it("says how to ask again, under a refusal only", () => {
    const { unmount } = refuse("Mức phụ cấp là bao nhiêu?");
    expect(screen.getByText("Nêu rõ tên chính sách, phòng ban hoặc con số cần hỏi.")).toBeInTheDocument();
    expect(screen.getByText("Câu có nhiều ý thì tách ra, hỏi từng câu một.")).toBeInTheDocument();
    unmount();

    renderMessage(answeredMessage);
    expect(screen.queryByText("Thử hỏi lại")).not.toBeInTheDocument();
  });

  it.each([
    "muc phu cap la bao nhieu",
    "  Nghi phep nam   may ngay?  ",
  ])("suggests diacritics for %j", (question) => {
    refuse(question);
    expect(screen.getByText(UNACCENTED)).toBeInTheDocument();
  });

  it.each([
    ["three words", "nghi phep nam"],
    ["one accented word", "muc phụ cap la bao nhieu"],
    ["only đ", "muc phu cap đi lai"],
    ["decomposed accents (NFD)", "mức phụ cấp là bao nhiêu".normalize("NFD")],
    ["an unknown question", undefined],
  ])("does not for %s", (_, question) => {
    refuse(question);
    expect(screen.queryByText(UNACCENTED)).not.toBeInTheDocument();
  });
});

// T10: invented documents and headings.
describe("AnswerCard T10 suggestions", () => {
  const option = (label: string, document_title = "Nội quy thư viện"): ClarifySuggestion => ({
    label,
    document_title,
    question: `Thẻ thư viện: ${label}`,
  });
  const two = [option("Gia hạn thẻ"), option("Cấp lại thẻ", "Hướng dẫn bạn đọc")];
  const refuse = (suggestions: ClarifySuggestion[] | null, onAsk?: (question: string) => void, question = "Thẻ thư viện?") =>
    render(
      <AnswerCard
        content={noAnswerMessage.content}
        question={question}
        citations={[]}
        citationMap={undefined}
        groundingStatus="NO_ANSWER"
        segments={null}
        suggestions={suggestions}
        onAsk={onAsk}
        onCitationClick={vi.fn()}
      />,
    );
  const options = () =>
    within(screen.getByRole("region", { name: "Bạn có muốn hỏi về một trong các mục này không?" })).getAllByRole("button");

  it("offers the sections instead of the general hints, each named 'heading · document'", () => {
    refuse(two, vi.fn());

    expect(options().map((button) => button.textContent)).toEqual(["Gia hạn thẻ · Nội quy thư viện", "Cấp lại thẻ · Hướng dẫn bạn đọc"]);
    expect(screen.getByRole("button", { name: "Gia hạn thẻ · Nội quy thư viện" })).toBeEnabled();
    expect(screen.queryByText("Thử hỏi lại")).not.toBeInTheDocument();
    expect(screen.queryByText(/Nêu rõ tên chính sách/)).not.toBeInTheDocument();
  });

  it.each([null, []])("keeps the general hints without suggestions (%j)", (suggestions) => {
    refuse(suggestions, vi.fn());

    expect(screen.getByText("Thử hỏi lại")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: /Bạn có muốn hỏi/ })).not.toBeInTheDocument();
  });

  it("keeps the diacritics hint with the buttons when the question has no accents", () => {
    const { unmount } = refuse(two, vi.fn(), "the thu vien gia han the nhu the nao");
    expect(screen.getByText(/Câu hỏi có vẻ chưa gõ dấu/)).toBeInTheDocument();
    unmount();

    refuse(two, vi.fn(), "Thẻ thư viện gia hạn thế nào?");
    expect(screen.queryByText(/Câu hỏi có vẻ chưa gõ dấu/)).not.toBeInTheDocument();
  });

  it("shows at most four, cuts a label at 80 characters, and shows markup as text", () => {
    const long = "Đ".repeat(81);
    refuse([option(long), option("<b>Gia hạn</b>"), option("Ba"), option("Bốn"), option("Năm")], vi.fn());

    const labels = options().map((button) => button.firstElementChild?.firstElementChild?.textContent);
    expect(labels).toEqual([`${"Đ".repeat(79)}…`, "<b>Gia hạn</b>", "Ba", "Bốn"]);
    expect([...labels[0]!]).toHaveLength(80);
    expect(document.querySelector("b")).toBeNull();
  });

  it("sends the option's question when pressed, by mouse, Enter or Space", async () => {
    const user = userEvent.setup();
    const onAsk = vi.fn();
    refuse(two, onAsk);

    await user.click(screen.getByRole("button", { name: "Gia hạn thẻ · Nội quy thư viện" }));
    await user.tab();
    expect(screen.getByRole("button", { name: "Cấp lại thẻ · Hướng dẫn bạn đọc" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onAsk.mock.calls).toEqual([["Thẻ thư viện: Gia hạn thẻ"], ["Thẻ thư viện: Cấp lại thẻ"], ["Thẻ thư viện: Cấp lại thẻ"]]);
  });

  it("disables the options while another answer runs", () => {
    refuse(two, undefined);
    expect(options().every((button) => (button as HTMLButtonElement).disabled)).toBe(true);
  });
});

describe("AnswerCard BR-12 break_after", () => {
  // The answer text box, with chip buttons dropped so only the rebuilt text is compared.
  function answerText(container: HTMLElement): string {
    const box = container.querySelector("article p")!.cloneNode(true) as HTMLElement;
    box.querySelectorAll("button").forEach((chip) => chip.remove());
    return box.textContent ?? "";
  }

  function renderSegments(segments: NonNullable<ChatMessage["segments"]>) {
    return render(
      <AnswerCard
        content={segments.map((segment) => segment.text).join(" ")}
        citations={[citation, { ...citation, citation_order: 2 }]}
        citationMap={new Map([[1, 1], [2, 2]])}
        groundingStatus="ANSWERED"
        segments={segments}
        onCitationClick={vi.fn()}
      />,
    );
  }

  it("rebuilds a bulleted list and a paragraph break (API_SPEC §8 example)", () => {
    const { container } = renderSegments([
      { kind: "verified", text: "Quy trình gồm:", citation_ids: [], break_after: "line" },
      { kind: "verified", text: "- Bước 1: nộp đơn.", citation_ids: [1], break_after: "line" },
      { kind: "verified", text: "- Bước 2: trưởng phòng duyệt.", citation_ids: [2], break_after: "paragraph" },
      {
        kind: "unverified",
        text: "Chưa xác minh được từ tài liệu bạn được phép truy cập: thời hạn.",
        citation_ids: [],
        break_after: "none",
      },
    ]);

    expect(answerText(container)).toBe(
      "Quy trình gồm:\n- Bước 1: nộp đơn.\n- Bước 2: trưởng phòng duyệt.\n\nChưa xác minh được từ tài liệu bạn được phép truy cập: thời hạn.",
    );
    expect(screen.getAllByRole("button", { name: /Mở trích dẫn/ })).toHaveLength(2);
  });

  it("rebuilds several paragraphs", () => {
    const { container } = renderSegments([
      { kind: "verified", text: "Đoạn một.", citation_ids: [1], break_after: "paragraph" },
      { kind: "verified", text: "Đoạn hai, câu một.", citation_ids: [], break_after: "none" },
      { kind: "verified", text: "Câu hai.", citation_ids: [2], break_after: "none" },
    ]);

    expect(answerText(container)).toBe("Đoạn một.\n\nĐoạn hai, câu một. Câu hai.");
  });

  it("keeps a numbered list as written when '1.' is its own segment with break_after none", () => {
    const { container } = renderSegments([
      { kind: "verified", text: "Các bước:", citation_ids: [], break_after: "line" },
      { kind: "verified", text: "1.", citation_ids: [], break_after: "none" },
      { kind: "verified", text: "Nộp đơn.", citation_ids: [1], break_after: "line" },
      { kind: "verified", text: "2.", citation_ids: [], break_after: "none" },
      { kind: "verified", text: "Trưởng phòng duyệt.", citation_ids: [2] },
    ]);

    expect(answerText(container)).toBe("Các bước:\n1. Nộp đơn.\n2. Trưởng phòng duyệt.");
  });
});
