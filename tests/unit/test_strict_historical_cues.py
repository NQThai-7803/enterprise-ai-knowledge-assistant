"""RAG_STRICT_HISTORICAL_CUES_ENABLED: which questions ask about an old version.

The questions are invented. "Bare" means typed without diacritics; there, some phrases have two
readings, and the last two groups record which one was chosen."""

from __future__ import annotations

import unicodedata

import pytest

from app.core.config import Settings
from app.retrieval import authority

NOT_HISTORICAL = (
    "Một năm được nghỉ mấy ngày?",
    "Thưởng hằng năm tính thế nào?",
    "Làm đủ 5 năm thì được gì?",
    "Ngày lễ ở Việt Nam có được nghỉ không?",
    "Kế hoạch năm 2026 có gì?",
    "Xem lịch sử dụng phòng họp ở đâu?",
    "Phiên bản cụ thể của biểu mẫu là gì?",
    "Quy định cụ thể về làm thêm giờ là gì?",
    "Phiên bản của tài liệu này là số mấy?",
    "Phiên bản cuối cùng là bản nào?",
    "Phép năm trước chuyển sang năm sau được không?",
    "Quy định hết hiệu lực khi nào?",
    "Which version currently applies?",
    "Where are archived emails kept?",
)
HISTORICAL = (
    "Phiên bản cũ quy định mấy ngày?",
    "Trước đây được nghỉ mấy ngày?",
    "Cho xem lịch sử thay đổi của nội quy",
    "Quy định cũ cho nghỉ mấy ngày?",
    "Văn bản đã hết hiệu lực nói gì?",
    "Chính sách bị thay thế ghi mức nào?",
    "What did the old version say?",
    "List the superseded policies",
)
# With diacritics they are told apart; bare, they cannot be.
MARKED_ONLY = (
    ("Bản cũ ghi thế nào?", True),
    ("Bạn cũ giới thiệu ứng viên thì có thưởng không?", False),
    ("Quy định cử người đi học thế nào?", False),
    ("Trang phục lịch sự là gì?", False),
)
BARE_CHOICES = (
    # "bản cũ" or "bạn cũ": an ordinary question, since a missed one only keeps the preference
    # for the document in force.
    ("Ban cu ghi the nao?", False),
    ("Phien ban cu ghi the nao?", True),
    # "quy định cũ" or, rarely, "quy định cử": an old version.
    ("Quy dinh cu cho nghi may ngay?", True),
)


def bare(text: str) -> str:
    return authority.fold_text(text)


@pytest.fixture
def strict(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(rag_strict_historical_cues_enabled=True)
    monkeypatch.setattr(authority, "get_settings", lambda: settings)


@pytest.mark.usefixtures("strict")
@pytest.mark.parametrize(
    ("question", "historical"),
    [
        *((form(q), False) for q in NOT_HISTORICAL for form in (str, bare, str.upper)),
        *((form(q), True) for q in HISTORICAL for form in (str, bare, str.upper)),
        *MARKED_ONLY,
        *BARE_CHOICES,
    ],
)
def test_only_a_phrase_about_an_old_version_counts(question: str, historical: bool) -> None:
    assert authority.is_historical_query(question) is historical


@pytest.mark.usefixtures("strict")
def test_spacing_and_decomposed_diacritics_do_not_matter() -> None:
    assert authority.is_historical_query(unicodedata.normalize("NFD", "Nội dung bản  cũ?"))


@pytest.mark.usefixtures("strict")
@pytest.mark.parametrize(("question", "historical"), MARKED_ONLY)
def test_the_question_as_typed_decides_for_its_bare_form(question: str, historical: bool) -> None:
    # Retrieval also searches the bare form of a question typed with diacritics.
    assert authority.is_historical_query(bare(question), question=question) is historical


def test_off_by_default_and_then_nothing_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings.model_fields["rag_strict_historical_cues_enabled"].default is False
    settings = Settings(rag_strict_historical_cues_enabled=False)
    monkeypatch.setattr(authority, "get_settings", lambda: settings)

    assert authority.is_historical_query("Một năm được nghỉ mấy ngày?")
    assert not authority.is_historical_query("Bản cũ ghi thế nào?")
    # Off, each searched form still decides for itself.
    assert authority.is_historical_query("nghi phep nam ?", question="Nghỉ phép năm?")
    assert not authority.is_historical_query("Nghỉ phép năm?", question="nghi phep nam ?")
