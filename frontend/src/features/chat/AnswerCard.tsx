import { clsx } from "clsx";
import { Check, FileText, Info, type LucideIcon, ThumbsDown, ThumbsUp } from "lucide-react";
import { type CSSProperties, Fragment, type ReactNode, type Ref, useId, useRef, useState } from "react";
import type {
  AnswerSegment,
  Citation,
  ClarifySuggestion,
  FeedbackRating,
  GroundingStatus,
  MyFeedback,
} from "../../api/types";
import { Button } from "../../components/ui/Button";
import { TextArea } from "../../components/ui/Field";
import { formatDateTime } from "../../lib/format";

// BR-12: rebuild the line structure of `content`; the text box keeps whitespace (whitespace-pre-wrap).
const SEGMENT_BREAKS = { none: " ", line: "\n", paragraph: "\n\n" } as const;

// The backend's FEEDBACK_REASON_MAX_CHARACTERS (API_SPEC §9).
const MAX_NOTE_CHARACTERS = 1_000;
// T10 (API_SPEC §8): at most 4 options; a label is a heading of at most 80 characters.
const MAX_SUGGESTIONS = 4;
const MAX_LABEL_CHARACTERS = 80;
const UNACCENTED_HINT = "Câu hỏi có vẻ chưa gõ dấu. Gõ tiếng Việt có dấu giúp tìm chính xác hơn.";

/** Saves a rating, with the note when there is one; resolves to whether it was saved. */
export type SendFeedback = (rating: FeedbackRating, note?: string) => Promise<boolean>;

export function AnswerCard({
  content,
  question,
  citations,
  citationMap,
  groundingStatus,
  segments,
  suggestions = null,
  onAsk,
  createdAt,
  animate = false,
  onCitationClick,
  feedback = null,
  onFeedback,
}: {
  content: string;
  /** What was asked, for the hints under a refusal. */
  question?: string;
  citations: Citation[];
  citationMap?: ReadonlyMap<number, number>;
  /** BR-3. null: an answer stored before the field existed, shown without a verification label. */
  groundingStatus: GroundingStatus | null;
  /** BR-3 follow-up: the server's own verified / unverified sentences; null shows content as is. */
  segments?: AnswerSegment[] | null;
  /** T10: sections to ask about instead, under a refusal. */
  suggestions?: ClarifySuggestion[] | null;
  /** Sends a suggestion's question as a normal one; absent while an answer is running. */
  onAsk?: (question: string) => void;
  createdAt?: string;
  animate?: boolean;
  onCitationClick: (globalOrder: number) => void;
  /** The viewer's rating and note: given in this tab, or else as the API returned it (BR-18). */
  feedback?: MyFeedback | null;
  onFeedback?: SendFeedback;
}) {
  if (groundingStatus === "NO_ANSWER") {
    // Neutral, not an error: the backend found nothing it could verify and says so in its own words.
    return (
      <article
        className={clsx(
          "flex flex-col gap-3.5 rounded-xl border border-dashed border-border bg-elevated px-5 py-4",
          animate && "fade-up",
        )}
      >
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-border/50 px-2.5 py-0.5 font-medium text-ink/80">
            <Info className="h-3.5 w-3.5" aria-hidden={true} />
            Chưa xác minh được
          </span>
          <span className="text-muted">Không có trích dẫn · chỉ tìm trong tài liệu bạn được phép xem</span>
        </div>
        <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-ink/80">{content}</p>
        {suggestions?.length ? (
          <Suggestions options={suggestions} unaccented={looksUnaccented(question)} onAsk={onAsk} />
        ) : (
          <div className="rounded-token bg-surface px-4 py-3 text-sm leading-6 text-ink/80">
            <p className="font-medium text-ink">Thử hỏi lại</p>
            <ul className="list-disc pl-5">
              <li>Nêu rõ tên chính sách, phòng ban hoặc con số cần hỏi.</li>
              <li>Câu có nhiều ý thì tách ra, hỏi từng câu một.</li>
              {looksUnaccented(question) ? <li>{UNACCENTED_HINT}</li> : null}
            </ul>
          </div>
        )}
        <AnswerFeedback createdAt={createdAt} feedback={feedback} onFeedback={onFeedback} />
      </article>
    );
  }

  const unverifiedCount = segments?.filter((segment) => segment.kind === "unverified").length ?? 0;
  const sources = sourceButtons(citations, citationMap);

  return (
    <article
      className={clsx(
        "flex flex-col gap-3.5 rounded-xl border border-border/70 bg-surface px-5 py-5",
        animate && "fade-up",
      )}
    >
      {groundingStatus === "ANSWERED" ? (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-success/10 px-2.5 py-0.5 font-medium text-success">
            <Check className="h-3.5 w-3.5 shrink-0" aria-hidden={true} />
            Có trích dẫn, hãy mở nguồn để kiểm tra
            {unverifiedCount > 0 ? ` · ${unverifiedCount} ý chưa xác minh` : null}
          </span>
          <span className="text-muted">{citations.length} trích dẫn · chỉ từ tài liệu bạn được phép xem</span>
        </div>
      ) : null}
      <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-ink">
        {segments
          ? segments.map((segment, index) => (
              <Fragment key={index}>
                {segment.kind === "unverified" ? (
                  <span className="text-muted">{segment.text}</span>
                ) : (
                  <>
                    {segment.text}
                    {segment.citation_ids.map((citationId) => {
                      const globalOrder = citationMap?.get(citationId);
                      return globalOrder === undefined ? null : (
                        <CitationChip key={citationId} globalOrder={globalOrder} onClick={onCitationClick} />
                      );
                    })}
                  </>
                )}
                {index < segments.length - 1 ? SEGMENT_BREAKS[segment.break_after ?? "none"] : null}
              </Fragment>
            ))
          : withCitationChips(content, citationMap, onCitationClick)}
      </p>
      <AnswerFeedback createdAt={createdAt} feedback={feedback} onFeedback={onFeedback} />
      {sources.length > 0 ? (
        <div className="flex flex-wrap gap-2 border-t border-border/50 pt-3">
          {sources.map((source) => (
            <button
              key={source.key}
              type="button"
              className="inline-flex min-h-9 max-w-full items-center gap-2 rounded-token border border-border/70 bg-surface px-3 text-[13px] transition hover:bg-canvas"
              onClick={() => onCitationClick(source.globalOrder)}
            >
              <FileText className="h-4 w-4 shrink-0 text-muted" aria-hidden={true} />
              <span className="truncate">{source.title}</span>
              <span className="shrink-0 text-muted">· Trang {source.page}</span>
            </button>
          ))}
        </div>
      ) : null}
    </article>
  );
}

/** T10: the sections offered after a refusal. Labels and titles are document text: plain text only. */
function Suggestions({
  options,
  unaccented,
  onAsk,
}: {
  options: ClarifySuggestion[];
  unaccented: boolean;
  onAsk?: (question: string) => void;
}) {
  const headingId = useId();
  return (
    <section aria-labelledby={headingId} className="rounded-token bg-surface px-4 py-3 text-sm leading-6 text-ink/80">
      <p id={headingId} className="font-medium text-ink">
        Bạn có muốn hỏi về một trong các mục này không?
      </p>
      <ul className="mt-2 flex flex-col gap-2">
        {options.slice(0, MAX_SUGGESTIONS).map((option, index) => (
          <li key={index}>
            {/* "Gia hạn thẻ · Nội quy thư viện" (docs/design/clarifying-questions.md), also as its name. */}
            <Button
              variant="secondary"
              disabled={!onAsk}
              onClick={() => onAsk?.(option.question)}
              className="w-full !justify-start py-2 text-left !font-normal"
            >
              <span>
                <span className="font-medium">{cut(option.label, MAX_LABEL_CHARACTERS)}</span>
                <span className="text-muted"> · {option.document_title}</span>
              </span>
            </Button>
          </li>
        ))}
      </ul>
      {unaccented ? <p className="mt-2">{UNACCENTED_HINT}</p> : null}
    </section>
  );
}

/** At most `max` characters (code points), the last one an ellipsis when cut. */
function cut(text: string, max: number): string {
  const characters = [...text];
  return characters.length > max ? `${characters.slice(0, max - 1).join("")}…` : text;
}

/** Four words or more without a single Vietnamese diacritic. Checked here only; nothing is sent. */
function looksUnaccented(question = ""): boolean {
  return question.trim().split(/\s+/).length >= 4 && !/[đĐ]|\p{M}/u.test(question.normalize("NFD"));
}

// The note box opens below the buttons, often under the edge of the message column.
// Outside the component, so React calls it once and not on every render.
const bringIntoView = (element: HTMLElement | null) => element?.scrollIntoView({ block: "nearest" });

function AnswerFeedback({
  createdAt,
  feedback,
  onFeedback,
}: {
  createdAt?: string;
  feedback: MyFeedback | null;
  onFeedback?: SendFeedback;
}) {
  const rating = feedback?.rating ?? null;
  const [note, setNote] = useState<string | null>(null); // null: the note box is closed
  const [sending, setSending] = useState(false);
  const noteId = useId();
  const notHelpfulRef = useRef<HTMLButtonElement>(null);

  const rate = (next: FeedbackRating) => {
    // Pressed again, 👎 shows the note already saved; after another rating there is none (BR-18).
    const saved = rating === "NOT_HELPFUL" ? (feedback?.reason ?? "") : "";
    setNote(next === "NOT_HELPFUL" ? (note ?? saved) : null);
    // The same rating again changes nothing; without BR-18 on the server it would erase the note.
    if (next !== rating) {
      void onFeedback?.(next);
    }
  };
  const closeNote = () => {
    setNote(null);
    notHelpfulRef.current?.focus(); // the form that held the focus is gone
  };
  const sendNote = async () => {
    setSending(true);
    const saved = await onFeedback?.("NOT_HELPFUL", note?.trim());
    setSending(false);
    if (saved) {
      closeNote();
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-1">
        {onFeedback ? (
          <>
            {/* The tokens are too dark on the dark card (under 3:1), hence the lighter shades there. */}
            <FeedbackButton
              label="Hữu ích"
              icon={ThumbsUp}
              pressed={rating === "HELPFUL"}
              pressedClassName="text-success dark:text-emerald-400"
              onClick={() => rate("HELPFUL")}
            />
            <FeedbackButton
              buttonRef={notHelpfulRef}
              label="Chưa hữu ích"
              icon={ThumbsDown}
              pressed={rating === "NOT_HELPFUL"}
              pressedClassName="text-danger dark:text-rose-400"
              onClick={() => rate("NOT_HELPFUL")}
            />
          </>
        ) : null}
        {createdAt ? <span className="ml-auto text-xs text-muted">{formatDateTime(createdAt)}</span> : null}
      </div>
      {note !== null ? (
        <form
          ref={bringIntoView}
          className="flex flex-col gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void sendNote();
          }}
        >
          <label htmlFor={noteId} className="text-sm font-medium text-ink">
            Câu trả lời chưa hữu ích ở điểm nào? <span className="font-normal text-muted">(tùy chọn)</span>
          </label>
          <TextArea
            id={noteId}
            className="min-h-20"
            maxLength={MAX_NOTE_CHARACTERS}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Ví dụ: sai số ngày, thiếu điều kiện áp dụng, trích nhầm tài liệu"
            aria-describedby={`${noteId}-readers`}
          />
          <p id={`${noteId}-readers`} className="text-xs text-muted">
            Chỉ quản trị viên đọc được góp ý này.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" loading={sending} disabled={!note.trim()}>
              Gửi góp ý
            </Button>
            <Button type="button" variant="ghost" onClick={closeNote}>
              Bỏ qua
            </Button>
          </div>
        </form>
      ) : null}
    </div>
  );
}

// The dots that fly out of a pressed rating icon.
const BURST_ANGLES = [0, 60, 120, 180, 240, 300];

/** An icon only, named and titled by `label`; a press bounces it and sends out a few dots. */
function FeedbackButton({
  label,
  icon: Icon,
  pressed,
  pressedClassName,
  onClick,
  buttonRef,
}: {
  label: string;
  icon: LucideIcon;
  pressed: boolean;
  pressedClassName: string;
  onClick: () => void;
  buttonRef?: Ref<HTMLButtonElement>;
}) {
  const [presses, setPresses] = useState(0); // a new key replays the bounce on every press
  return (
    <button
      ref={buttonRef}
      type="button"
      className={clsx(
        "relative flex h-8 w-8 items-center justify-center rounded-token transition duration-300 hover:bg-canvas",
        pressed ? pressedClassName : "text-muted hover:text-ink",
      )}
      onClick={() => {
        setPresses((count) => count + 1);
        onClick();
      }}
      aria-pressed={pressed}
      aria-label={label}
      title={label}
    >
      <Icon key={presses} className={clsx("h-4 w-4", pressed && "fill-current", presses > 0 && "rating-pop")} aria-hidden={true} />
      {presses > 0 ? (
        <span key={`burst-${presses}`} className="rating-burst" aria-hidden={true}>
          {BURST_ANGLES.map((angle) => (
            <span key={angle} style={{ "--angle": `${angle}deg` } as CSSProperties} />
          ))}
        </span>
      ) : null}
    </button>
  );
}

function CitationChip({ globalOrder, onClick }: { globalOrder: number; onClick: (globalOrder: number) => void }) {
  return (
    <button
      type="button"
      className="citation-chip"
      onClick={() => onClick(globalOrder)}
      aria-label={`Mở trích dẫn ${globalOrder}`}
      title={`Mở trích dẫn ${globalOrder}`}
    >
      {globalOrder}
    </button>
  );
}

/** Content without segments: numbered markers become chips; no sentence is classified by its wording. */
function withCitationChips(
  text: string,
  citationMap: ReadonlyMap<number, number> | undefined,
  onCitationClick: (globalOrder: number) => void,
): ReactNode[] {
  const parts: ReactNode[] = [];
  const citationPattern = /\[(\d+)\]/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = citationPattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const globalOrder = citationMap?.get(Number(match[1]));
    if (globalOrder !== undefined) {
      parts.push(<CitationChip key={`${match.index}-${globalOrder}`} globalOrder={globalOrder} onClick={onCitationClick} />);
    } else {
      parts.push(match[0]);
    }
    lastIndex = citationPattern.lastIndex;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }
  return parts;
}

function sourceButtons(citations: Citation[], citationMap: ReadonlyMap<number, number> | undefined) {
  const seen = new Set<string>();
  const sources: { key: string; title: string; page: number; globalOrder: number }[] = [];
  for (const citation of [...citations].sort((left, right) => left.citation_order - right.citation_order)) {
    const globalOrder = citationMap?.get(citation.citation_order);
    const key = `${citation.document_id}:${citation.page_number}`;
    if (globalOrder === undefined || seen.has(key)) {
      continue;
    }
    seen.add(key);
    sources.push({ key, title: citation.document_title, page: citation.page_number, globalOrder });
  }
  return sources;
}
