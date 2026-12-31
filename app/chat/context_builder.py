from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from app.chat.models import SelectedContext, SelectedContextItem
from app.citations.models import PromptSource
from app.document_processing.tokenization.base import TokenCounter
from app.models import CitationSourceType
from app.observability.metrics import BRANCH_EXCERPT_FALLBACK, GLOBAL_METRICS
from app.retrieval.leave_relations import (
    annual_leave_relation_intent,
    annual_leave_seniority_increment,
    ordinary_annual_leave_allocation,
    requested_seniority_years,
)
from app.retrieval.models import HybridRetrievalHit
from app.retrieval.question_analysis import (
    QuestionAnalysis,
    analyze_question,
    asks_for_organization_activity,
    retrieval_query_variants,
)
from app.retrieval.structured import has_explicit_not_specified, selected_structural_line_indexes
from app.web_search.models import WebSearchResult

CONTEXT_START = "<retrieved_context>"
CONTEXT_END = "</retrieved_context>"

# What the prompt itself uses to mark a source, in the spellings a model would still read as one.
# shortcut: other spellings ("=== SOURCE 2 ===") pass, add them when a check shows one is obeyed.
_DASH = r"[-\u2010-\u2015\u2212]"
_LABEL = (
    r"(?:SOURCE|CONTEXT\s+ITEM|CONVERSATION\s+MESSAGE)[\s_]*\d+(?:\s+(?:USER|ASSISTANT))?"
    r"\s+(?:START|END)\b"
)
_FORGED_BOUNDARY = re.compile(
    rf"{_DASH}\s*{_LABEL}|{_LABEL}(?=\s*{_DASH})"
    r"|<[\s/]*(?:retrieved_context|conversation_history)\s*>",
    re.IGNORECASE,
)

_QUERY_TERM_PATTERN = re.compile(r"\w+", re.UNICODE)
_ACRONYM_PATTERN = re.compile(r"\b[A-Z][A-Z0-9&/+.-]{1,}\b")
_NUMBER_UNIT_PATTERN = re.compile(r"(?<!\d)(\d+)\s*(?:\([^)]{1,80}\)\s*)?([^\W\d_]+)", re.UNICODE)
_PERCENTAGE_PATTERN = re.compile(r"(?<!\d)\d+(?:[.,]\d+)?\s*%")
_TIMELINE_VALUE_PATTERN = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|"
    r"thang\s*\d{1,2}|quy\s*\d|\d{1,2}\s*/\s*\d{1,2})\b",
    re.IGNORECASE,
)
_EXCERPT_MAX_CHARACTERS = 1400
_EXCERPT_BEFORE_CHARACTERS = 350
_EXCERPT_AFTER_CHARACTERS = 900
_MIN_QUERY_TERM_CHARACTERS = 3
_MAX_QUERY_NEEDLES = 32
_QUANTITY_STOP_TERMS = frozenset({"bao", "nhieu", "how", "many", "cua", "duoc"})
_MULTI_VALUE_QUESTION_CUES = ("moi", "tat ca", "deu", "all", "every")
_CHANGE_QUESTION_CUES = (
    "thay doi",
    "change",
)
_CHANGE_EVIDENCE_CUES = (
    "tang",
    "them",
    "giam",
    "bot",
    "dieu chinh",
    "increase",
    "additional",
    "extra",
    "decrease",
    "reduce",
    "adjust",
)


def _bounded(label: str, body: str) -> str:
    """The body between its two boundaries. The ones a document forges are replaced, not deleted:
    what is left around a deleted one could join into another."""
    body = _FORGED_BOUNDARY.sub("[removed]", body)
    return f"--- {label} START ---\n{body}\n--- {label} END ---"


def render_context_item(ordinal: int, text: str) -> str:
    return _bounded(f"CONTEXT ITEM {ordinal}", text)


def render_context(items: Sequence[SelectedContextItem]) -> str:
    if not items:
        return f"{CONTEXT_START}\n{CONTEXT_END}"
    rendered_items = "\n\n".join(render_context_item(item.ordinal, item.text) for item in items)
    return f"{CONTEXT_START}\n{rendered_items}\n{CONTEXT_END}"


def render_source_context(sources: Sequence[PromptSource]) -> str:
    if not sources:
        return f"{CONTEXT_START}\n{CONTEXT_END}"
    rendered_items = "\n\n".join(render_source_context_item(source) for source in sources)
    return f"{CONTEXT_START}\n{rendered_items}\n{CONTEXT_END}"


def render_source_context_item(source: PromptSource) -> str:
    if source.source_type == CitationSourceType.WEB:
        domain_line = _web_domain_line(source.source_url)
        return _bounded(
            source.label,
            "Source type: WEB\n"
            f"Web source title: {source.document_title}\n"
            f"{domain_line}"
            "Content:\n"
            f"{source.text}",
        )
    # DEC-047 version item: the document's code, version, dates and status, when known.
    # getattr: the GPU latency replay rebuilds prompts from plain records without this field.
    document_note = getattr(source, "document_note", None)
    note = f"Document: {document_note}\n" if document_note else ""
    return _bounded(
        source.label,
        f"Document title: {source.document_title}\n"
        f"{note}"
        f"Page: {source.start_page}\n"
        "Content:\n"
        f"{source.text}",
    )


def render_hit_source_context_item(
    ordinal: int,
    hit: HybridRetrievalHit,
    *,
    source_text: str | None = None,
) -> str:
    content = hit.text if source_text is None else source_text
    return _bounded(
        f"SOURCE_{ordinal}",
        f"Document title: {hit.document_title}\nPage: {hit.start_page}\nContent:\n{content}",
    )


def render_web_result_source_context_item(ordinal: int, result: WebSearchResult) -> str:
    return _bounded(
        f"SOURCE_{ordinal}",
        "Source type: WEB\n"
        f"Web source title: {result.title}\n"
        f"Web source domain: {result.domain}\n"
        "Content:\n"
        f"{result.content}",
    )


def select_context_for_prompt(
    *,
    hits: Sequence[HybridRetrievalHit],
    history_messages: Sequence[object],
    web_results: Sequence[WebSearchResult] = (),
    conversation_history: str | None = None,
    question: str,
    information_needs: Sequence[str] = (),
    system_prompt: str,
    token_counter: TokenCounter,
    max_tokens: int,
    excerpt_fallback: bool = False,
    whole_chunks: bool = False,
) -> SelectedContext:
    if max_tokens <= 0:
        raise ValueError("max_tokens must be greater than zero.")
    selected: list[SelectedContextItem] = []
    base_text = _base_budget_text(
        system_prompt=system_prompt,
        history_messages=history_messages,
        conversation_history=conversation_history,
        question=question,
    )
    used_tokens = token_counter.count(base_text) + token_counter.count(render_source_context(()))
    for hit in hits:
        source_text = (
            _collapse_whitespace(hit.text)
            if whole_chunks  # simple answer mode: the chunk as indexed, no line selection
            else query_focused_excerpt(hit.text, question, information_needs=information_needs)
        )
        if (
            not whole_chunks
            and excerpt_fallback
            and excerpt_misses_question(
                source_text, hit.text, question=question, information_needs=information_needs
            )
        ):
            GLOBAL_METRICS.record_answer_branch(BRANCH_EXCERPT_FALLBACK)
            source_text = _collapse_whitespace(hit.text)
        candidate_text = render_hit_source_context_item(
            len(selected) + 1,
            hit,
            source_text=source_text,
        )
        candidate_tokens = token_counter.count(candidate_text)
        if used_tokens + candidate_tokens > max_tokens:
            continue
        selected.append(
            SelectedContextItem(
                ordinal=len(selected) + 1,
                text=source_text,
                token_count=candidate_tokens,
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                document_title=hit.document_title,
                source_type=CitationSourceType.INTERNAL,
                page_numbers=hit.page_numbers,
                start_page=hit.start_page,
                end_page=hit.end_page,
                semantic_score=hit.semantic_score,
                keyword_score=hit.keyword_score,
                hybrid_score=hit.hybrid_score,
                reranker_score=hit.reranker_score,
                starts_mid_word=_starts_with_chunk_overlap(hit, source_text),
            )
        )
        used_tokens += candidate_tokens
    for result in web_results:
        candidate_text = render_web_result_source_context_item(len(selected) + 1, result)
        candidate_tokens = token_counter.count(candidate_text)
        if used_tokens + candidate_tokens > max_tokens:
            continue
        selected.append(
            SelectedContextItem(
                ordinal=len(selected) + 1,
                text=result.content,
                token_count=candidate_tokens,
                document_title=result.title,
                source_type=CitationSourceType.WEB,
                source_url=result.url,
                page_numbers=(1,),
                start_page=1,
                end_page=1,
                semantic_score=None,
                keyword_score=None,
                hybrid_score=result.score or 0.0,
            )
        )
        used_tokens += candidate_tokens
    return SelectedContext(
        items=tuple(selected),
        selected_chunk_count=len(selected),
        estimated_token_count=used_tokens,
    )


def excerpt_misses_question(
    excerpt: str,
    text: str,
    *,
    question: str,
    information_needs: Sequence[str] = (),
) -> bool:
    """FIX 4 (iii): True when the excerpt likely left out what was asked, so the whole chunk
    is used instead: no content word of the question in it, or no evidence block for one of
    the claims of a compound question."""
    if excerpt == _collapse_whitespace(text):
        return False
    if len(information_needs) > 1 and excerpt.startswith("Claim-focused evidence:"):
        return any(
            f"CLAIM_{index} evidence:" not in excerpt
            for index in range(1, len(information_needs) + 1)
        )
    _, terms, _ = _query_needles(question)
    if not terms:
        return False
    folded_excerpt = _fold_text(excerpt)
    return not any(re.search(rf"\b{re.escape(term)}\b", folded_excerpt) for term in terms)


def query_focused_excerpt(
    text: str,
    question: str,
    *,
    information_needs: Sequence[str] = (),
) -> str:
    if len(information_needs) > 1:
        claim_focused = _claim_focused_excerpt(text, information_needs)
        if claim_focused:
            return claim_focused

    analysis = analyze_question(question)
    profile_field = _organization_profile_field_excerpt(text, question, analysis)
    if profile_field:
        return profile_field
    attendance_relation = _attendance_relation_excerpt(text, question)
    if attendance_relation:
        return attendance_relation
    annual_leave_relation = _annual_leave_relation_excerpt(text, question)
    if annual_leave_relation:
        return annual_leave_relation

    normalized_text = _collapse_whitespace(text)
    focus_question = retrieval_query_variants(question).normalized
    folded_text = _fold_text(normalized_text)
    number_unit_count = len(tuple(_NUMBER_UNIT_PATTERN.finditer(folded_text)))
    quantity_focus = _is_quantity_question(question) and number_unit_count >= 3
    multi_value_focus = number_unit_count >= 2 and (
        _is_multi_value_question(question)
        or _is_broad_multi_value_duration_question(question, analysis=analysis)
    )
    change_focus = _is_change_question(question) and number_unit_count >= 2
    person_focus = _is_person_acronym_question(question) and _has_multiple_acronym_records(
        normalized_text
    )
    explicit_unfixed_percentage_focus = analysis.asks_for_percentage and has_explicit_not_specified(
        text
    )
    if (
        len(normalized_text) <= _EXCERPT_MAX_CHARACTERS
        and not quantity_focus
        and not multi_value_focus
        and not change_focus
        and not person_focus
        and not analysis.asks_for_explicit_value
        and not analysis.asks_for_person
        and not analysis.is_yes_no
        and not analysis.asks_for_policy_condition
    ):
        return normalized_text

    phrases, terms, numbers = _query_needles(question)
    if person_focus:
        person_excerpt = _person_acronym_excerpt(normalized_text, question)
        if person_excerpt:
            return person_excerpt
    if analysis.asks_for_person:
        person_role_excerpt = _person_role_excerpt(normalized_text, question)
        if person_role_excerpt:
            return person_role_excerpt
    if (not multi_value_focus or explicit_unfixed_percentage_focus) and (
        analysis.asks_for_explicit_value
        or analysis.asks_for_person
        or analysis.is_yes_no
        or analysis.asks_for_policy_condition
    ):
        structured_excerpt = _structured_query_excerpt(
            # Preserve extracted line boundaries until after structured row
            # binding. Collapsing first turns a complete table into one line
            # and makes an adjacent percentage indistinguishable from the
            # requested row.
            text,
            question=focus_question,
            analysis=analysis,
        )
        if structured_excerpt:
            return structured_excerpt
    if multi_value_focus:
        positions = _multi_value_focus_positions(
            folded_text,
            phrases=phrases,
            terms=terms,
            numbers=numbers,
        )
    elif quantity_focus or change_focus:
        positions = _quantity_focus_positions(
            folded_text,
            question=question,
            phrases=phrases,
            terms=terms,
        )
    else:
        phrase_positions = _needle_positions(folded_text, phrases)
        number_positions = _needle_positions(folded_text, numbers)
        term_positions = _needle_positions(folded_text, terms)
        positions = phrase_positions + tuple(
            position for position in number_positions if position not in phrase_positions
        )
        if not positions:
            positions = term_positions
    if not positions:
        return normalized_text[:_EXCERPT_MAX_CHARACTERS].strip()

    if multi_value_focus:
        # A value can be wrapped onto the line after its condition label in
        # extracted tables. Preserve enough leading text for row/value binding.
        before_characters = 240
        after_characters = 900
        max_characters = _EXCERPT_MAX_CHARACTERS
    elif quantity_focus:
        before_characters = 80
        after_characters = 180
        max_characters = 500
    elif change_focus:
        before_characters = 120
        after_characters = 320
        max_characters = 800
    else:
        before_characters = _EXCERPT_BEFORE_CHARACTERS
        after_characters = _EXCERPT_AFTER_CHARACTERS
        max_characters = _EXCERPT_MAX_CHARACTERS
    windows: list[tuple[int, int]] = []
    for position in positions[:3]:
        start = max(0, position - before_characters)
        end = min(len(normalized_text), position + after_characters)
        windows.append((start, end))

    merged: list[tuple[int, int]] = []
    for start, end in sorted(windows):
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        else:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))

    parts: list[str] = []
    remaining = max_characters
    for start, end in merged:
        if remaining <= 0:
            break
        part = normalized_text[start:end].strip()
        if len(part) > remaining:
            part = part[:remaining].strip()
        if part:
            parts.append(part)
            remaining -= len(part)
    excerpt = "\n".join(parts) or normalized_text[:_EXCERPT_MAX_CHARACTERS].strip()
    if multi_value_focus:
        return _format_multi_value_excerpt(excerpt)
    return excerpt


def _attendance_relation_excerpt(text: str, question: str) -> str:
    """Keep a policy scenario with its outcome across extracted table/section rows."""

    folded_question = _fold_text(question)
    if not any(cue in folded_question for cue in ("cham cong", "check-in", "check-out")):
        return ""
    lines = tuple(line.strip(" \t\u2022\uf0b7") for line in text.splitlines() if line.strip())
    folded_lines = tuple(_fold_text(line) for line in lines)

    if any(cue in folded_question for cue in ("remote", "hybrid", "lam o nha", "tu xa")):
        scope_indexes = tuple(
            index
            for index, line in enumerate(folded_lines)
            if "lam viec tu xa" in line or "hybrid" in line or line.strip(" :") == "remote"
        )
        for index, line in enumerate(folded_lines):
            if "nghia vu cham cong" not in line:
                continue
            scopes = tuple(scope for scope in scope_indexes if scope <= index < scope + 16)
            if not scopes:
                continue
            obligation = lines[index]
            for continuation_index in range(index + 1, min(index + 4, len(lines))):
                if "nhu khi lam tai van phong" in folded_lines[continuation_index]:
                    obligation = f"{obligation} {lines[continuation_index]}"
                    break
            section_scopes = tuple(
                scope for scope in scopes if "lam viec tu xa" in folded_lines[scope]
            )
            scope = lines[section_scopes[-1] if section_scopes else scopes[-1]]
            if scope != lines[index]:
                return f"Answer-focused evidence:\n{scope}\n{obligation}"
            return f"Answer-focused evidence:\n{obligation}"

    if "quen" in folded_question and any(
        cue in folded_question for cue in ("cham cong", "check-in", "check-out")
    ):
        event_indexes = tuple(
            index
            for index, line in enumerate(folded_lines)
            if "quen" in line and any(cue in line for cue in ("check-in", "check-out", "cham cong"))
        )
        for index, line in enumerate(folded_lines):
            if not (
                "yeu cau" in line
                and "gui" in line
                and re.search(r"\b\d+\s+(?:ngay|working days?|business days?)\b", line)
            ):
                continue
            events = tuple(event for event in event_indexes if event <= index < event + 20)
            if events:
                deadline = re.sub(r"^\d+\.\s+", "", lines[index].split(";", 1)[0])
                return f"Answer-focused evidence:\n{lines[events[-1]]}\n{deadline}"
    return ""


def _annual_leave_relation_excerpt(text: str, question: str) -> str:
    intent = annual_leave_relation_intent(question)
    if intent == "ordinary_allocation":
        relation = ordinary_annual_leave_allocation(text)
    elif intent == "seniority_increment":
        years = requested_seniority_years(question)
        relation = (
            annual_leave_seniority_increment(text, requested_years=years)
            if years is not None
            else None
        )
    else:
        return ""
    return f"Answer-focused evidence:\n{relation.evidence}" if relation is not None else ""


def _organization_profile_field_excerpt(
    text: str,
    question: str,
    analysis: QuestionAnalysis,
) -> str:
    """Bind an organization-profile field to its PDF-interleaved value."""

    folded_question = _fold_text(question)
    lines = tuple(line.strip() for line in text.splitlines() if line.strip())
    if asks_for_organization_activity(question):
        for index, line in enumerate(lines):
            if _fold_text(line) not in (
                "linh vuc hoat dong",
                "business areas",
                "areas of operation",
                "lines of business",
            ):
                continue
            row = _interleaved_profile_row(lines, index, required_shape="list")
            if row:
                return row
    if analysis.asks_for_percentage and any(
        cue in folded_question for cue in ("nhan su", "nhan vien", "workforce", "staff")
    ):
        for index, line in enumerate(lines):
            if _fold_text(line) not in (
                "quy mo nhan su",
                "workforce composition",
                "staff composition",
            ):
                continue
            row = _interleaved_profile_row(lines, index, required_shape="percentage")
            if row:
                return row
    if any(cue in folded_question for cue in ("van phong", "office")) and any(
        cue in folded_question for cue in ("o dau", "tai dau", "where", "locations")
    ):
        for line in lines:
            folded_line = _fold_text(line)
            match = re.match(
                r"^(?:van phong|offices?)\s+"
                r"((?:thanh pho|tinh|city|province|dia chi|address)\b.+)",
                folded_line,
            )
            if match is not None:
                value = line[len(line) - len(match.group(1)) :]
                return f"Answer-focused evidence:\nVăn phòng: {value}"
    return ""


def _interleaved_profile_row(
    lines: tuple[str, ...],
    index: int,
    *,
    required_shape: str,
) -> str:
    if index == 0:
        return ""
    leading_value = lines[index - 1]
    if required_shape == "list":
        has_shape = leading_value.count(",") >= 2 and len(leading_value.split()) >= 5
    else:
        has_shape = _PERCENTAGE_PATTERN.search(_fold_text(leading_value)) is not None
    if not has_shape:
        return ""
    value_parts = [leading_value]
    if index + 1 < len(lines):
        continuation = lines[index + 1]
        if continuation[:1].islower() and not continuation.endswith("?"):
            value_parts.append(continuation)
    return f"Answer-focused evidence:\n{lines[index]}: {' '.join(value_parts)}"


def _claim_focused_excerpt(text: str, information_needs: Sequence[str]) -> str:
    """Keep evidence for each backend-defined claim when packing compound context."""
    lines = tuple(line.strip() for line in text.splitlines() if line.strip())
    if not lines:
        return ""

    pieces: list[str] = []
    per_need_budget = max(240, (_EXCERPT_MAX_CHARACTERS - 100) // len(information_needs))
    for claim_index, need in enumerate(information_needs, start=1):
        indexes = selected_structural_line_indexes(
            text,
            need,
            analyze_question(need),
            max_indexes=5,
        )
        selected_lines: list[str] = []
        for index in sorted(indexes):
            if 0 <= index < len(lines) and lines[index] not in selected_lines:
                selected_lines.append(lines[index])
        if selected_lines:
            focused = "\n".join(selected_lines)[:per_need_budget].strip()
            pieces.append(f"CLAIM_{claim_index} evidence:\n{focused}")

    if not pieces:
        return ""
    excerpt = "Claim-focused evidence:\n" + "\n".join(pieces)
    return excerpt[:_EXCERPT_MAX_CHARACTERS].strip()


def _structured_query_excerpt(
    text: str,
    *,
    question: str,
    analysis: QuestionAnalysis,
) -> str:
    indexes = selected_structural_line_indexes(text, question, analysis)
    if not indexes:
        return ""
    lines = tuple(line.strip() for line in text.splitlines() if line.strip())
    if analysis.asks_for_timeline:
        timeline_rows = _query_matched_timeline_rows(lines, question=question)
        if timeline_rows:
            excerpt = "\n".join(timeline_rows).strip()
            return f"Answer-focused evidence:\n{excerpt}"[:_EXCERPT_MAX_CHARACTERS].strip()
    priority_indexes = tuple(index for index in indexes if 0 <= index < len(lines))
    selected_indexes = tuple(
        sorted(
            _budget_structural_line_indexes(
                lines,
                priority_indexes=priority_indexes,
            )
        )
    )
    selected, used_indexes = _wrapped_value_label_rows(
        lines,
        selected_indexes=selected_indexes,
        question=question,
        analysis=analysis,
    )
    # A directly matched percentage row is already self-contained evidence.
    # Do not append other structurally relevant lines: in flattened tables an
    # adjacent premium/bonus percentage can otherwise displace the row that
    # actually answers the requested work context.
    if analysis.asks_for_percentage and selected:
        excerpt = "\n".join(dict.fromkeys(selected)).strip()
        return f"Answer-focused evidence:\n{excerpt}"[:_EXCERPT_MAX_CHARACTERS].strip()
    selected.extend(lines[index] for index in selected_indexes if index not in used_indexes)
    if analysis.asks_for_percentage and has_explicit_not_specified(" ".join(selected)):
        excerpt = " ".join(dict.fromkeys(selected)).strip()
        return f"Answer-focused evidence:\n{excerpt}"[:_EXCERPT_MAX_CHARACTERS].strip()
    excerpt = "\n".join(dict.fromkeys(selected)).strip()
    if not excerpt:
        return ""
    excerpt = f"Answer-focused evidence:\n{excerpt}"
    if len(excerpt) <= _EXCERPT_MAX_CHARACTERS:
        return excerpt
    return excerpt[:_EXCERPT_MAX_CHARACTERS].strip()


def _budget_structural_line_indexes(
    lines: tuple[str, ...],
    *,
    priority_indexes: tuple[int, ...],
) -> tuple[int, ...]:
    """Fit relevant complete lines before restoring their source order.

    Structural selection returns relevance order, while excerpts are rendered
    in source order. If all earlier source lines are rendered first, a
    high-priority wrapped clause near the end can be cut before its
    continuation. Budget in relevance order and keep a trailing connector
    with the following selected line so the final source-ordered excerpt does
    not turn a qualified rule into an incomplete proposition.
    """

    available_characters = _EXCERPT_MAX_CHARACTERS - len("Answer-focused evidence:\n")
    chosen: list[int] = []
    used_characters = 0
    for index in priority_indexes:
        if index in chosen:
            continue
        group = [index]
        wrapped_to_lowercase = (
            index + 1 < len(lines)
            and not lines[index].rstrip().endswith((".", "!", "?", ";"))
            and lines[index + 1][:1].islower()
        )
        interrupted_table_cell = (
            index + 2 < len(lines)
            and not lines[index].rstrip().endswith((".", "!", "?", ";"))
            and len(lines[index + 1]) <= 48
            and lines[index + 1][:1].isupper()
            and lines[index + 2][:1].islower()
        )
        if (
            _line_requires_continuation(lines[index])
            or wrapped_to_lowercase
            or interrupted_table_cell
        ) and index + 1 < len(lines):
            group.append(index + 1)
            # A flattened table can interrupt a wrapped value with its short
            # row label. Keep the next continuation as well, rather than
            # publishing a value that ends halfway through a policy clause.
            if (
                interrupted_table_cell
                and len(lines[index + 1]) <= 48
                and lines[index + 2][:1].islower()
                and not lines[index + 1].rstrip().endswith((".", "!", "?", ";"))
            ):
                group.append(index + 2)
        group_characters = sum(len(lines[group_index]) + 1 for group_index in group)
        if chosen and used_characters + group_characters > available_characters:
            continue
        chosen.extend(group)
        used_characters += group_characters
    return tuple(dict.fromkeys(chosen))


def _line_requires_continuation(line: str) -> bool:
    folded = _fold_text(line).rstrip(" .,:;-\n")
    return folded.endswith(
        (
            " khi",
            " neu",
            " va",
            " hoac",
            " cua",
            " de",
            " if",
            " when",
            " and",
            " or",
            " of",
            " to",
            " for",
        )
    )


def _wrapped_value_label_rows(
    lines: tuple[str, ...],
    *,
    selected_indexes: tuple[int, ...],
    question: str,
    analysis: QuestionAnalysis,
) -> tuple[list[str], set[int]]:
    if analysis.asks_for_percentage:
        rows, used = _query_matched_overtime_percentage_rows(lines, question=question)
        if rows:
            return rows, used

    if analysis.answer_type != "DATE":
        return [], set()
    _, terms, _ = _query_needles(question)
    focus_terms = tuple(term for term in terms if term not in {"ngay", "nao", "thuong"})
    if not focus_terms:
        return [], set()
    selected_set = set(selected_indexes)
    rows: list[str] = []
    used: set[int] = set()
    for index in selected_indexes:
        if index + 1 not in selected_set:
            continue
        folded_value = _fold_text(lines[index])
        folded_label = _fold_text(lines[index + 1])
        if re.search(r"\bngay\s+\d{1,2}\b", folded_value) is None:
            continue
        if not any(term in folded_label for term in focus_terms):
            continue
        rows.append(f"{lines[index + 1]}: {lines[index]}")
        used.update((index, index + 1))
    return rows, used


_TIMELINE_TERM_STOP_WORDS = frozenset(
    {
        "thuong",
        "dien",
        "ra",
        "khoang",
        "thoi",
        "gian",
        "nao",
        "when",
        "what",
        "which",
        "period",
        "months",
        "timeline",
        "cycle",
        "effective",
        "date",
    }
)


def _query_matched_timeline_rows(lines: tuple[str, ...], *, question: str) -> list[str]:
    """Keep an ordered, query-matched policy timeline as a single evidence unit."""

    _, terms, _ = _query_needles(question)
    topic_terms = tuple(
        term for term in terms if len(term) >= 3 and term not in _TIMELINE_TERM_STOP_WORDS
    )
    if not topic_terms:
        return []
    anchor_indexes = [
        index
        for index, line in enumerate(lines)
        if all(term in _fold_text(line) for term in topic_terms)
    ]
    for anchor_index in anchor_indexes:
        rows = [lines[anchor_index]]
        # Stages can carry only their event and date after a heading that names
        # the process. Retain their source order without inferring a date.
        for line in lines[anchor_index + 1 : anchor_index + 9]:
            folded_line = _fold_text(line)
            if _TIMELINE_VALUE_PATTERN.search(folded_line) or any(
                cue in folded_line
                for cue in (
                    "danh gia",
                    "calibration",
                    "phe duyet",
                    "budget",
                    "thong bao",
                    "notification",
                    "hieu luc",
                    "effective",
                )
            ):
                rows.append(line)
                continue
            if len(rows) > 1:
                break
        if len(rows) > 1:
            return rows
    return []


_OT_DAY_TYPE_CUES: dict[str, tuple[str, ...]] = {
    "normal_workday": ("ngay thuong", "ngay lam viec binh thuong", "normal workday", "weekday"),
    "weekly_rest": ("ngay nghi hang tuan", "chu nhat", "weekly rest", "weekend", "sunday"),
    "holiday": ("ngay le", "ngay nghi co huong luong", "tet", "public holiday", "holiday"),
    "night_overtime": ("lam them vao ban dem", "night overtime"),
    "night_work": ("lam viec ban dem", "night work", "night shift"),
}

_ADDITIONAL_PERCENTAGE_CUES = (
    "duoc tra them",
    "ngoai tien ot",
    "additional percentage",
    "additional pay",
    "night premium",
)


def _query_matched_overtime_percentage_rows(
    lines: tuple[str, ...],
    *,
    question: str,
) -> tuple[list[str], set[int]]:
    """Return the percentage row bound to the requested OT day type.

    Extracted policy tables may put a value immediately before its row label.
    The inverse layout (a label immediately before its value) is also common.
    A label is therefore eligible on either side, but never across a previous
    percentage: that boundary distinguishes the next row from an adjacent
    premium such as a night-work supplement.
    """

    folded_question = _fold_text(question)
    if not any(cue in folded_question for cue in ("ot", "overtime", "lam them")):
        return [], set()
    requested_day_types = tuple(
        day_type
        for day_type, cues in _OT_DAY_TYPE_CUES.items()
        if any(cue in folded_question for cue in cues)
    )
    if "night_overtime" in requested_day_types:
        requested_day_types = ("night_overtime",)
    if len(requested_day_types) != 1:
        return [], set()
    requested_day_type = requested_day_types[0]

    def has_requested_day_type(text: str) -> bool:
        folded = _fold_text(text)
        return any(cue in folded for cue in _OT_DAY_TYPE_CUES[requested_day_type])

    for index, line in enumerate(lines):
        if _PERCENTAGE_PATTERN.search(_fold_text(line)) is None:
            continue
        folded_line = _fold_text(line)
        # A premium is a separate compensation concept, not a base OT rate
        # for the requested day type. It may sit beside the holiday/rest row
        # in a flattened table, so lexical proximity is not sufficient.
        if requested_day_type in {"normal_workday", "weekly_rest", "holiday"} and any(
            cue in folded_line for cue in _ADDITIONAL_PERCENTAGE_CUES
        ):
            continue

        related_indexes = [index]
        if has_requested_day_type(line):
            if (
                index + 1 < len(lines)
                and has_requested_day_type(lines[index + 1])
                and _PERCENTAGE_PATTERN.search(_fold_text(lines[index + 1])) is None
            ):
                related_indexes.append(index + 1)
        elif (
            index + 1 < len(lines)
            and has_requested_day_type(lines[index + 1])
            and _PERCENTAGE_PATTERN.search(_fold_text(lines[index + 1])) is None
        ):
            related_indexes.append(index + 1)
        elif (
            index > 0
            and has_requested_day_type(lines[index - 1])
            and (index < 2 or _PERCENTAGE_PATTERN.search(_fold_text(lines[index - 2])) is None)
        ):
            related_indexes.insert(0, index - 1)
        else:
            continue

        return [" ".join(lines[row_index] for row_index in related_indexes)], set(related_indexes)
    return [], set()


def _format_multi_value_excerpt(text: str) -> str:
    separated = re.sub(
        r"(?<!^)(?<!\n)(?<!\d)(\d+\s*(?:\([^)]{1,80}\)\s*)?[^\W\d_]+)",
        r"\n\1",
        text,
    ).strip()
    lines = [line.strip() for line in separated.splitlines() if line.strip()]
    formatted: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if _is_standalone_number_unit_line(line) and index + 1 < len(lines):
            suffix = lines[index + 1]
            prefix = ""
            if formatted and not _line_starts_with_number_unit(formatted[-1]):
                prefix = formatted.pop()
            if prefix and not _line_starts_with_number_unit(suffix):
                formatted.append(f"{line} {prefix} {suffix}".strip())
                index += 2
                continue
            if not _line_starts_with_number_unit(suffix):
                formatted.append(f"{line} {suffix}".strip())
                index += 2
                continue
            if prefix:
                formatted.append(prefix)
        formatted.append(line)
        index += 1
    return "\n".join(_bullet_multi_value_line(line) for line in formatted)


def _bullet_multi_value_line(text: str) -> str:
    if _line_starts_with_number_unit(text):
        return f"- {text}"
    return text


def _is_standalone_number_unit_line(text: str) -> bool:
    return _NUMBER_UNIT_PATTERN.fullmatch(_fold_text(text)) is not None


def _line_starts_with_number_unit(text: str) -> bool:
    return _NUMBER_UNIT_PATTERN.match(_fold_text(text)) is not None


def _query_needles(question: str) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    terms = tuple(
        dict.fromkeys(
            term.strip("_")
            for term in _QUERY_TERM_PATTERN.findall(_fold_text(question))
            if _is_query_term(term.strip("_"))
        )
    )[:_MAX_QUERY_NEEDLES]
    numbers = tuple(term for term in terms if term.isdecimal())
    non_numeric_terms = tuple(term for term in terms if not term.isdecimal())
    phrases: list[str] = []
    for size in (4, 3, 2):
        if len(non_numeric_terms) < size:
            continue
        for index in range(len(non_numeric_terms) - size + 1):
            phrase = " ".join(non_numeric_terms[index : index + size])
            if len(phrase) >= 8:
                phrases.append(phrase)
    return tuple(dict.fromkeys(phrases)), non_numeric_terms, numbers


def _is_quantity_question(question: str) -> bool:
    folded_question = _fold_text(question)
    return "bao nhieu" in folded_question or "how many" in folded_question


def _is_multi_value_question(question: str) -> bool:
    folded_question = _fold_text(question)
    if any(cue in folded_question for cue in ("tat ca", "deu", "all", "every")):
        return True
    if "mọi" in question.casefold():
        return True
    return (
        re.search(
            r"\bmoi\s+(?!ngay\b|tuan\b|thang\b|nam\b|lan\b|ky\b|"
            r"day\b|week\b|month\b|year\b)\w+",
            folded_question,
        )
        is not None
    )


def _is_broad_multi_value_duration_question(
    question: str,
    *,
    analysis: QuestionAnalysis,
) -> bool:
    """Keep condition/value rows for broad duration questions.

    A question can request a duration table without using all/every wording.
    Evidence drives this path (at least two number/unit pairs are required by
    the caller); narrow deadline, minimum, maximum, and remote questions keep
    the existing single-value structural focus.
    """
    if not analysis.asks_for_duration:
        return False
    folded_question = _fold_text(question)
    return not any(
        cue in folded_question
        for cue in (
            "bao lau",
            "chua du",
            "it nhat",
            "khong qua",
            "toi da",
            "toi thieu",
            "truoc bao",
            "trong vong",
            "ke tu",
            "sau ",
            "deadline",
            "within",
            "maximum",
            "minimum",
            "remote",
            "hybrid",
            "lam o nha",
            "lam viec tu xa",
            "work from home",
        )
    )


def _is_person_acronym_question(question: str) -> bool:
    folded_question = _fold_text(question).strip()
    analysis = analyze_question(question)
    if analysis.asks_for_explicit_value and not analysis.asks_for_person:
        # An acronym can name a policy/program in a numeric yes/no question
        # (for example, whether an insurance rate is fixed).  Do not let the
        # generic confirmation suffix reroute that request to person lookup.
        return False
    return bool(_ACRONYM_PATTERN.search(question)) and (
        " la ai" in folded_question
        or folded_question.endswith(" ai")
        or " ten gi" in folded_question
        or folded_question.endswith(" ten")
        or " what is the name" in folded_question
        or " what's the name" in folded_question
        or " who " in f" {folded_question} "
        or " hay xac nhan" in folded_question
        or " vui long xac nhan" in folded_question
        or " please confirm" in folded_question
        or " confirm whether" in folded_question
        or " confirm that" in folded_question
        or " dung khong" in folded_question
        or " phai khong" in folded_question
        or folded_question.startswith("co phai")
        or folded_question.endswith(" khong")
        or folded_question.endswith(" khong?")
    )


def _has_multiple_acronym_records(text: str) -> bool:
    return len(tuple(_ACRONYM_PATTERN.finditer(text))) >= 2


def _person_acronym_excerpt(text: str, question: str) -> str:
    acronyms = tuple(dict.fromkeys(_ACRONYM_PATTERN.findall(question)))
    if not acronyms:
        return ""
    lines = text.splitlines()
    folded_lines = tuple(_fold_text(line) for line in lines)
    selected_line_indexes: list[int] = []
    for acronym in acronyms:
        folded_acronym = _fold_text(acronym)
        for index, line in enumerate(folded_lines):
            if not _contains_folded_token(line, folded_acronym):
                continue
            for selected_index in range(max(0, index - 1), min(len(lines), index + 5)):
                if selected_index not in selected_line_indexes:
                    selected_line_indexes.append(selected_index)
    parts = [lines[index].strip() for index in selected_line_indexes if lines[index].strip()]
    excerpt = _format_person_record_excerpt(parts)
    return excerpt[:600].strip()


def _person_role_excerpt(text: str, question: str) -> str:
    """Preserve the named record for descriptive role/person questions."""
    lines = tuple(line.strip() for line in text.splitlines() if line.strip())
    if not lines:
        return ""
    folded_lines = tuple(_fold_text(line) for line in lines)
    _, terms, _ = _query_needles(question)
    focus_terms = tuple(
        term
        for term in terms
        if term
        not in {
            "cua",
            "digital",
            "gi",
            "nguoi",
            "phu",
            "ten",
            "trach",
            "what",
            "who",
        }
    )
    if not focus_terms:
        return ""

    candidates: list[tuple[int, int]] = []
    for index, line in enumerate(lines):
        if " - " not in line:
            continue
        left_side = line.split(" - ", 1)[0].strip()
        if len(left_side.split()) < 2 or any(character.isdigit() for character in left_side):
            continue
        window = " ".join(folded_lines[index : min(len(lines), index + 4)])
        score = sum(2 for term in focus_terms if term in window)
        score += sum(
            5
            for left, right in zip(focus_terms, focus_terms[1:], strict=False)
            if f"{left} {right}" in window
        )
        if score > 0:
            candidates.append((index, score))
    if not candidates:
        return ""

    best_index, _ = max(candidates, key=lambda candidate: (candidate[1], -candidate[0]))
    record_lines = lines[best_index : min(len(lines), best_index + 4)]
    excerpt = _format_person_record_excerpt(record_lines)
    return excerpt[:600].strip()


def _format_person_record_excerpt(lines: Sequence[str]) -> str:
    formatted: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if " - " in line and index + 1 < len(lines):
            role_line = lines[index + 1].strip()
            if _ACRONYM_PATTERN.search(role_line):
                name, description = line.split(" - ", 1)
                continuation: list[str] = []
                next_index = index + 2
                while next_index < len(lines) and len(continuation) < 1:
                    continuation_line = lines[next_index].strip()
                    if " - " in continuation_line or _ACRONYM_PATTERN.search(continuation_line):
                        break
                    continuation.append(continuation_line)
                    next_index += 1
                full_description = " ".join((description.strip(), *continuation)).strip()
                formatted.append(f"{name.strip()} - {role_line} - {full_description}".strip(" -"))
                index = next_index
                continue
        formatted.append(line)
        index += 1
    return "\n".join(formatted)


def _contains_folded_token(text: str, token: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(token)}(?!\w)", text) is not None


def _multi_value_focus_positions(
    text: str,
    *,
    phrases: tuple[str, ...],
    terms: tuple[str, ...],
    numbers: tuple[str, ...],
) -> tuple[int, ...]:
    spans = _number_unit_spans(text)
    if not spans:
        return ()
    question_units = {unit for _, unit, _, _ in spans if unit in terms}
    if question_units:
        spans = tuple(span for span in spans if span[1] in question_units)
    if not spans:
        return ()
    if "phep" in terms and "nam" in terms:
        category_cues = (
            "dieu kien",
            "doi tuong",
            "chua thanh nien",
            "khuyet tat",
            "nang nhoc",
            "doc hai",
            "nguy hiem",
            "dac biet",
        )
        category_spans = tuple(
            span
            for span in spans
            if any(
                cue in text[max(0, span[2] - 180) : min(len(text), span[3] + 240)]
                for cue in category_cues
            )
        )
        if len(category_spans) >= 2:
            return tuple(span[2] for span in category_spans)
    focused_terms = tuple(
        term for term in terms if term not in _QUANTITY_STOP_TERMS and term not in question_units
    )
    candidate_spans = tuple(
        (index, span) for index, span in enumerate(spans) if not numbers or span[0] in numbers
    )
    if not candidate_spans:
        candidate_spans = tuple(enumerate(spans))
    scored = tuple(
        (
            index,
            start,
            _quantity_span_score(
                text,
                start=start,
                end=end,
                phrases=phrases,
                terms=focused_terms,
            )
            + (40 if number in numbers else 0),
        )
        for index, (number, _, start, end) in candidate_spans
    )
    best_score = max(score for _, _, score in scored)
    best_positions = tuple((index, start) for index, start, score in scored if score == best_score)
    anchor_index, anchor_start = min(best_positions, key=lambda row: row[1])
    if numbers:
        cluster_indexes = {
            index
            for index, (_, _, start, _) in enumerate(spans)
            if index >= anchor_index and (start - anchor_start <= 420 or index - anchor_index <= 3)
        }
    else:
        cluster_indexes = {
            index
            for index, (_, _, start, _) in enumerate(spans)
            if abs(start - anchor_start) <= 320 or abs(index - anchor_index) <= 2
        }
    cluster_positions = tuple(
        start for index, (_, _, start, _) in enumerate(spans) if index in cluster_indexes
    )
    # Windows are rendered in source order. Returning source order also makes
    # the caller's bounded first-three selection retain a condition row that
    # precedes the highest-scoring value instead of dropping it behind later
    # incidental durations.
    return tuple(sorted(cluster_positions))


def _quantity_focus_positions(
    text: str,
    *,
    question: str,
    phrases: tuple[str, ...],
    terms: tuple[str, ...],
) -> tuple[int, ...]:
    spans = _number_unit_spans(text)
    if not spans:
        return ()
    question_units = {unit for _, unit, _, _ in spans if unit in terms}
    if question_units:
        spans = tuple(span for span in spans if span[1] in question_units)
    if not spans:
        return ()

    question_is_change = _is_change_question(question)
    focused_terms = tuple(
        term for term in terms if term not in _QUANTITY_STOP_TERMS and term not in question_units
    )
    scored = tuple(
        (
            start,
            _quantity_span_score(
                text,
                start=start,
                end=end,
                phrases=phrases,
                terms=focused_terms,
            ),
            _quantity_span_has_change_evidence(text, start=start, end=end),
        )
        for _, _, start, end in spans
    )
    if question_is_change and any(has_change for _, _, has_change in scored):
        scored = tuple(row for row in scored if row[2])
    if not question_is_change and any(not has_change for _, _, has_change in scored):
        scored = tuple(row for row in scored if not row[2])
    best_score = max(score for _, score, _ in scored)
    return tuple(start for start, score, _ in scored if score == best_score)


def _number_unit_spans(text: str) -> tuple[tuple[str, str, int, int], ...]:
    spans: list[tuple[str, str, int, int]] = []
    for match in _NUMBER_UNIT_PATTERN.finditer(text):
        unit = match.group(2).strip("_ ")
        if len(unit) >= 2:
            spans.append((str(int(match.group(1))), unit, match.start(), match.end()))
    return tuple(spans)


def _quantity_span_score(
    text: str,
    *,
    start: int,
    end: int,
    phrases: tuple[str, ...],
    terms: tuple[str, ...],
) -> int:
    window = text[max(0, start - 80) : min(len(text), end + 140)]
    score = sum(1 for term in terms if term in window)
    score += sum(3 for phrase in phrases if phrase in window)
    return score


def _quantity_span_has_change_evidence(text: str, *, start: int, end: int) -> bool:
    window = text[max(0, start - 80) : min(len(text), end + 140)]
    return any(cue in window for cue in _CHANGE_EVIDENCE_CUES)


def _is_change_question(question: str) -> bool:
    folded_question = _fold_text(question)
    return any(cue in folded_question for cue in _CHANGE_QUESTION_CUES)


def _fold_text(text: str) -> str:
    normalized = unicodedata.normalize(
        "NFKD",
        text.casefold().replace("\u0111", "d").replace("\u0110", "d"),
    )
    return "".join(character for character in normalized if not unicodedata.combining(character))


def _is_query_term(term: str) -> bool:
    return bool(term) and (term.isdecimal() or len(term) >= _MIN_QUERY_TERM_CHARACTERS)


def _needle_positions(text: str, needles: tuple[str, ...]) -> tuple[int, ...]:
    positions: list[int] = []
    for needle in needles:
        position = text.find(needle)
        if position >= 0:
            positions.append(position)
    return tuple(dict.fromkeys(sorted(positions)))


def _starts_with_chunk_overlap(hit: HybridRetrievalHit, source_text: str) -> bool:
    """A later TEXT chunk opens with the previous chunk's token overlap, maybe mid-word (BR-14).

    shortcut: any chunk after the first counts, even one that happens to start a new unit
    (the excerpt then loses its first whole word behind "…"); table-row chunks (DEC-034) never.
    """

    if hit.chunk_index == 0 or hit.group_id not in (None, hit.chunk_id):
        return False
    head = _collapse_whitespace(hit.text)[:40]
    return bool(head) and _collapse_whitespace(source_text).startswith(head)


def _collapse_whitespace(text: str) -> str:
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def _base_budget_text(
    *,
    system_prompt: str,
    history_messages: Sequence[object],
    conversation_history: str | None,
    question: str,
) -> str:
    rendered_history = conversation_history
    if rendered_history is None:
        history_text = "\n".join(
            f"{getattr(message, 'role', '')}: {getattr(message, 'content', '')}"
            for message in history_messages
        )
        rendered_history = f"<conversation_history>\n{history_text}\n</conversation_history>"
    return (
        f"{system_prompt}\n{rendered_history}\n<current_question>\n{question}\n</current_question>"
    )


def _web_domain_line(source_url: str | None) -> str:
    if not source_url:
        return ""
    try:
        from app.web_search.content import normalize_web_url

        domain = normalize_web_url(source_url, return_hostname=True)
    except ValueError:
        return ""
    return f"Web source domain: {domain}\n"
