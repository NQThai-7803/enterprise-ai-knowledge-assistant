from __future__ import annotations

import re
import unicodedata
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import Date, and_, case, func, literal, or_, true

from app.core.config import get_settings
from app.models import Document, DocumentLifecycleStatus
from app.retrieval.question_analysis import fold_text

_HISTORICAL_CUES = (
    "lich su",
    "phien ban cu",
    "version cu",
    "old version",
    "previous version",
    "superseded",
    "archived",
    "truoc day",
    "nam ",
)


def _old_version_phrases(document: str) -> str:
    return (
        rf"(?:{document}) (?:cũ(?! thể\b)|đã hết hiệu lực|(?:đã )?bị (?:thay thế|bãi bỏ))"
        r"|trước đây|lịch sử (?:phiên bản|sửa đổi|thay đổi|cập nhật|ban hành)"
        r"|(?:old|older|previous|prior|superseded|archived)"
        r" (?:versions?|polic(?:y|ies)|documents?|regulations?)"
    )


_DOCUMENT_NOUNS = (
    "phiên bản|version|văn bản|quy định|quy chế|quy trình|chính sách|nội quy|tài liệu|hướng dẫn"
)
# RAG_STRICT_HISTORICAL_CUES_ENABLED: whole words, with their diacritics or typed without any.
# "bản cũ" counts only with them: "ban cu" is also "bạn cũ".
_STRICT_HISTORICAL_CUES = re.compile(
    rf"\b(?:{_old_version_phrases('bản|' + _DOCUMENT_NOUNS)}"
    rf"|{fold_text(_old_version_phrases(_DOCUMENT_NOUNS))})\b"
)
# A DRAFT document ranks as an ACTIVE one; RAG_DRAFT_DOCUMENT_POLICY=exclude removes it instead.
_ISSUED_OR_DRAFT = (DocumentLifecycleStatus.ACTIVE, DocumentLifecycleStatus.DRAFT)


def is_historical_query(query: str, *, question: str | None = None) -> bool:
    """Does it ask about an old version? `question` is what the user typed, when `query` is a form
    of it made for the search: with the strict cues it decides, for its diacritics."""
    if get_settings().rag_strict_historical_cues_enabled:
        text = unicodedata.normalize("NFC", question or query).casefold()
        return _STRICT_HISTORICAL_CUES.search(" ".join(text.split())) is not None
    folded = f" {fold_text(query)} "
    return any(cue in folded for cue in _HISTORICAL_CUES)


def answer_document_filter():
    """DEC-033: the documents an answer may use, on top of the permission filter."""
    if get_settings().rag_draft_document_policy == "exclude":
        return Document.lifecycle_status != DocumentLifecycleStatus.DRAFT
    return true()


def within_documents(document_ids: frozenset[UUID] | None):
    """A retrieval limited to these documents, on top of the permission filter; None: no limit."""
    return true() if document_ids is None else Document.id.in_(document_ids)


def retrieval_as_of() -> tuple[date, str]:
    """The date versions are ranked by, and where it comes from (GET /health/ready)."""
    as_of = get_settings().eval_as_of_date
    if as_of is not None:
        return as_of, "EVAL_AS_OF_DATE"
    return datetime.now(UTC).date(), "system"  # the database's current_date, also UTC


def current_authority_order_expression():
    as_of = get_settings().eval_as_of_date
    today = func.current_date() if as_of is None else literal(as_of, Date)
    current = Document.lifecycle_status.in_(_ISSUED_OR_DRAFT)
    currently_effective = and_(
        current,
        or_(Document.effective_from.is_(None), Document.effective_from <= today),
        or_(Document.effective_to.is_(None), Document.effective_to >= today),
    )
    return case(
        (currently_effective, 2),
        (current, 1),
        else_=0,
    )
