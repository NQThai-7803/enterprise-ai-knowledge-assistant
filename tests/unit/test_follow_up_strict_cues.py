"""DEC-063: RAG_FOLLOW_UP_STRICT_CUES_ENABLED. Every question here is invented."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.chat.conversation_context_builder import ConversationContextBuilder
from app.chat.follow_up_resolver import resolve_conversation_question
from app.core.config import Settings
from app.models import ChatMessageRole
from app.retrieval.diacritics import restore_diacritics
from scripts.eval import follow_up_gate

TOPIC_QUESTIONS = (
    "Phiếu gửi xe là gì?",
    "Ai là đội trưởng đội bóng?",
    "Giờ mở cửa căng tin?",
)
UNRELATED = (
    "Nộp hồ sơ thẻ thư viện ở đâu?",
    "Mức hỗ trợ trông trẻ là bao nhiêu?",
    "Hệ thống đặt phòng họp mở lúc mấy giờ?",
    "Làm thêm ngày lễ tính thế nào?",
    "Phòng IT nằm ở tầng mấy?",
    "Đội bóng cần ít nhất mấy người?",
    "Công nợ căng tin trả vào ngày nào?",
    "Con nhỏ có được vào phòng tập không?",
    "Nop ho so the thu vien o dau?",
    "When does the library open?",
    "If I lose my library card, whom do I tell?",
)
FOLLOW_UPS = (
    "Còn xe đạp thì sao?",
    "Nó có mở cuối tuần không?",
    "Người đó làm ở phòng nào?",
    "Họ làm việc ở tầng mấy?",
    "Con xe dap thi sao?",
    "Nguoi do lam o dau?",
    "Who does he report to?",
    "What about bicycles?",
    "Trường hợp này thì sao?",
)


def history(*questions: str) -> tuple[SimpleNamespace, ...]:
    return tuple(
        SimpleNamespace(id=uuid4(), role=ChatMessageRole.USER, content=q) for q in questions
    )


def resolve(question: str, *before: str, strict: bool = True):  # noqa: ANN201
    return resolve_conversation_question(question, messages=history(*before), strict_cues=strict)


@pytest.mark.parametrize("previous", TOPIC_QUESTIONS)
@pytest.mark.parametrize("question", UNRELATED)
def test_an_unrelated_question_stays_as_typed(previous: str, question: str) -> None:
    resolved = resolve(question, previous)
    assert resolved.standalone_question == question
    assert resolved.context_dependent is False


def test_without_the_flag_the_previous_topic_replaces_a_word() -> None:
    resolved = resolve("Nộp hồ sơ thẻ thư viện ở đâu?", "Phiếu gửi xe là gì?", strict=False)
    assert resolved.standalone_question == "Nộp Phiếu gửi xe sơ thẻ thư viện ở đâu?"


@pytest.mark.parametrize("previous", TOPIC_QUESTIONS)
@pytest.mark.parametrize("question", FOLLOW_UPS)
def test_a_real_follow_up_is_still_recognised(previous: str, question: str) -> None:
    assert resolve(question, previous).context_dependent is True
    assert resolve(question, previous, strict=False).context_dependent is True


def test_a_pronoun_with_its_marks_takes_the_topic() -> None:
    resolved = resolve("Họ làm việc ở tầng mấy?", "Ai là đội trưởng đội bóng?")
    assert resolved.standalone_question == "Ai là đội trưởng đội bóng làm việc ở tầng mấy?"


@pytest.mark.parametrize(
    "turns",
    [
        ("Hồ sơ mượn phòng là gì?",),
        ("When does the library open?",),
        ("Ai là đội trưởng đội bóng?", "Người đó làm ở phòng nào?"),
        ("Phí gửi xe máy là bao nhiêu?", "Nếu vậy xe đạp có phải trả không?"),
    ],
)
def test_a_question_asked_again_resolves_as_the_first_time(turns: tuple[str, ...]) -> None:
    *before, question = turns
    first = resolve(question, *before)
    again = resolve(question, *before, question)
    assert again.standalone_question == first.standalone_question
    assert again.context_dependent is first.context_dependent


def test_a_bare_question_after_a_marked_one_reaches_dec061_bare() -> None:
    # The resolver runs first; DEC-061 restores only a question with no mark at all.
    question = "Nop ho so the thu vien o dau?"
    resolved = resolve(question, "Phiếu gửi xe là gì?")
    assert resolved.standalone_question == question
    chunks = ["Nộp hồ sơ làm thẻ thư viện ở quầy tầng 1."]
    assert restore_diacritics(resolved.standalone_question, chunks) == (
        "Nộp hồ sơ thẻ thư viện ở đâu?"
    )


def test_a_bare_follow_up_merged_with_a_marked_topic_is_not_restored() -> None:
    # Known limit (DEC-063): the merged question has marks, so DEC-061 leaves its bare words.
    resolved = resolve("Con xe dap thi sao?", "Phí gửi xe máy là bao nhiêu?")
    assert resolved.context_dependent is True
    merged = resolved.standalone_question
    assert restore_diacritics(merged, ["Xe đạp gửi miễn phí."]) == merged


def test_the_context_builder_passes_the_flag() -> None:
    class Counter:
        def count(self, text: str) -> int:
            return 1

    messages = tuple(
        SimpleNamespace(id=m.id, role=m.role, content=m.content, created_at=None)
        for m in history("Phiếu gửi xe là gì?")
    )
    for flag, expected in ((False, "Nộp Phiếu gửi xe sơ"), (True, "Nộp hồ sơ")):
        settings = Settings(_env_file=None, rag_follow_up_strict_cues_enabled=flag)
        context = ConversationContextBuilder(
            settings=settings, token_counter=Counter()
        ).build_from_messages(messages, current_question="Nộp hồ sơ thẻ thư viện ở đâu?")
        assert context.retrieval_query.startswith(expected)


def test_the_gate_counts_sessions(tmp_path: Path) -> None:
    dev = tmp_path / "dev.yaml"
    dev.write_text(
        "items:\n- {id: A, question: 'Giờ mở cửa căng tin?'}\n"
        "- {id: B, question: 'Nộp hồ sơ thẻ thư viện ở đâu?'}\n",
        encoding="utf-8",
    )
    passed, report = follow_up_gate.dev_gate(dev)
    assert passed and report["alone_differs"] == [] and report["after_previous_differs"] == ["B"]
    sessions = [
        {"id": "U1", "kind": "unrelated", "turns": ["Phiếu gửi xe là gì?", UNRELATED[0]]},
        {"id": "F1", "kind": "follow_up", "turns": ["Phiếu gửi xe là gì?", FOLLOW_UPS[0]]},
    ]
    passed, report = follow_up_gate.session_gate(sessions)
    assert passed
    assert report["unrelated_changed_off"] == ["U1"] and report["unrelated_changed_on"] == []
    assert report["recognised_off"] == report["recognised_on"] == ["F1"]


def test_the_gate_reads_the_test_teams_format() -> None:
    sessions = [
        {"id": "U1", "type": "independent", "turns": [{"question": "Phiếu gửi xe là gì?"},
                                                      {"question": UNRELATED[0]}]},
        {"id": "F1", "type": "follow_up", "turns": [{"question": "Phiếu gửi xe là gì?"},
                                                    {"question": FOLLOW_UPS[0], "rewritten": "x"}]},
    ]  # fmt: skip
    passed, report = follow_up_gate.session_gate(sessions)
    assert passed and report["unrelated_changed_off"] == ["U1"]
    assert report["recognised_on"] == ["F1"]


def test_known_limit_an_if_follow_up_is_not_recognised_with_the_flag() -> None:
    # "If" alone is no cue (rule 3), so "If I lose my card..." stays unrelated, and this goes too
    before = ("Leave policy?",)
    assert resolve("If working 5 years then what?", *before, strict=False).context_dependent
    assert not resolve("If working 5 years then what?", *before, strict=True).context_dependent


def test_the_flag_is_on_by_default_after_gate_2() -> None:
    assert Settings(_env_file=None).rag_follow_up_strict_cues_enabled is True
