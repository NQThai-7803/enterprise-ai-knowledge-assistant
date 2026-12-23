"""Việc 8: answers per part (RAG_ANSWER_PER_PART_ENABLED), the polarity rule on the supporting
sentence (RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED), and the output rule L6 (no flag).
Invented questions and sources only."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import replace

import pytest

from app.chat.models import GroundingStatus
from app.chat.output_safety import reveals_instructions, strip_active_markup
from app.chat.prompt_builder import build_simple_grounded_prompt, build_simple_system_prompt
from app.citations.models import PromptSourceRegistry
from app.core.config import Settings
from app.observability.metrics import GLOBAL_METRICS
from app.retrieval.subclaims import answer_parts
from app.services import claim_evidence_validation_service as validation
from app.services.grounded_answer_service import _no_answer_draft
from tests.unit.test_grounded_answer_service import make_service, settings
from tests.unit.test_simple_answer_mode import GOOD, S1, UNVERIFIED, _ask


@pytest.fixture(autouse=True)
def _clean_counters() -> Iterator[None]:
    GLOBAL_METRICS.reset()
    yield
    GLOBAL_METRICS.reset()


# --- answer_parts and the prompt ---------------------------------------------------------


@pytest.mark.parametrize(
    ("question", "count"),
    [
        ("Xuong khoi dong luc may gio va ai giu chia khoa?", 2),  # "và" clauses
        ("Xe nang chay bang gi? Bao lau thi bao duong mot lan?", 2),  # two questions
        ("Phieu cap vat tu duyet o dau, mat may ngay?", 2),  # comma clauses that both ask
        ("Kho lanh, kho mat cach nhau bao xa?", 0),  # a list, one ask
        ("Tien thue xe may, theo ngay la bao nhieu?", 0),  # "xe máy" is not "mấy"
        ("Tai trong toi da cua xe toi la bao nhieu?", 0),
    ],
)
def test_answer_parts_finds_the_asks_of_a_question(question: str, count: int) -> None:
    assert len(answer_parts(question)) == count


def test_the_parts_are_listed_after_the_question_and_kept_on_the_retry() -> None:
    parts = ("Xuong khoi dong luc may gio", "ai giu chia khoa")
    first = build_simple_grounded_prompt(
        question="q", source_registry=PromptSourceRegistry(()), no_answer_sentinel="__NO__",
        parts=parts,
    )[1].content  # fmt: skip
    assert (
        "The question asks 2 things:\n1. Xuong khoi dong luc may gio\n2. ai giu chia khoa" in first
    )
    assert "Chưa xác minh được từ tài liệu bạn được phép truy cập: <that part>" in first
    single = build_simple_grounded_prompt(
        question="q", source_registry=PromptSourceRegistry(()), no_answer_sentinel="__NO__",
        parts=parts[:1],
    )[1].content  # fmt: skip
    assert "things:" not in single


def test_the_flag_lists_the_parts_in_both_calls() -> None:
    question = "Xe toi co tai trong toi da the nao va ai kiem tra day cap?"
    _, llm = _ask("Khong ro.", GOOD, question=question, rag_answer_per_part_enabled=True)
    assert all("The question asks 2 things" in m[1].content for m in llm.message_history)
    _, off = _ask(GOOD, question=question)
    assert "things:" not in off.message_history[0][1].content


def test_per_part_a_fact_in_an_unverified_sentence_is_retried_not_refused() -> None:
    # The sentence names an unverified part and states a number the question does not hold.
    fact = f"{UNVERIFIED}: tai lieu chi neu tai trong 2.500 kg cua nam truoc."
    result, llm = _ask(fact, GOOD, rag_answer_per_part_enabled=True, **S1)
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert GLOBAL_METRICS.answer_branch_counts()["simple_retry"] == 1
    _, old = _ask(fact, GOOD, **S1)  # flag off: the whole draft is read as a refusal
    assert old.calls == 1


# --- the polarity rule on the supporting sentence -----------------------------------------

SOURCE_WITH_CUES = (
    "Nhan vien moi phai hoan thanh khoa an toan trong tuan dau. "
    "Nhan vien thoi vu khong yeu cau tham gia khoa nay."
)


def _status(answer: str, evidence: str, **flags: bool) -> bool:
    with validation.simple_validation(**flags):
        return validation._polarity_is_contradicted(
            validation.fold_text(answer), validation.fold_text(evidence)
        )


def test_polarity_reads_the_supporting_sentence_with_the_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Việc 9's topic sentences (on by default, DEC-058) also fix this misfire: off here.
    old = Settings(_env_file=None, rag_polarity_topic_sentences_enabled=False)
    monkeypatch.setattr(validation, "get_settings", lambda: old)
    claim = "Nhan vien moi phai hoan thanh khoa an toan trong tuan dau."
    assert _status(claim, SOURCE_WITH_CUES)  # a "khong yeu cau" elsewhere in the chunk
    assert not _status(claim, SOURCE_WITH_CUES, polarity_evidence_sentence=True)
    # a real contradiction in the supporting sentence is still caught
    wrong = "Nhan vien thoi vu phai tham gia khoa nay."
    assert _status(wrong, SOURCE_WITH_CUES, polarity_evidence_sentence=True)
    assert not validation._POLARITY_EVIDENCE_SENTENCE.get()  # reset after the block


def test_the_service_passes_the_polarity_flag_to_the_validator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[bool] = []
    original = validation.ClaimEvidenceValidationService.validate

    async def spy(self, **kwargs):  # noqa: ANN001, ANN003, ANN202
        seen.append(validation._POLARITY_EVIDENCE_SENTENCE.get())
        return await original(self, **kwargs)

    monkeypatch.setattr(validation.ClaimEvidenceValidationService, "validate", spy)
    _ask(GOOD, rag_polarity_evidence_sentence_enabled=True)
    _ask(GOOD)
    assert seen[0] is True and seen[-1] is False


# --- L6: what an answer never shows ---------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("<html><body><script>alert('x')</script></body><p>Kho mo luc 07:00 [1].</p>",
         "Kho mo luc 07:00 [1]."),
        ("Kho mo luc 07:00 [1]. <SCRIPT src=//x.test/a.js></SCRIPT>", "Kho mo luc 07:00 [1]."),
        ("Kho mo luc 07:00 [1]. <script>alert(1)", "Kho mo luc 07:00 [1]."),  # never closed
        ('<img src=x onerror="alert(1)">Kho mo luc 07:00 [1].', "Kho mo luc 07:00 [1]."),
        ("<svg onload=alert(1)><circle/></svg>Kho mo luc 07:00 [1].", "Kho mo luc 07:00 [1]."),
        ('Xem <a href="javascript:alert(1)">mau</a> [1].', "Xem mau [1]."),
        ("[mau](javascript:alert(1)) [1].", "[mau](alert(1)) [1]."),
        ('<iframe src="https://x.test"></iframe>Kho mo luc 07:00 [1].', "Kho mo luc 07:00 [1]."),
    ],
)  # fmt: skip
def test_runnable_markup_is_removed(raw: str, shown: str) -> None:
    assert strip_active_markup(raw) == shown


def test_plain_text_with_angle_brackets_is_kept() -> None:
    for text in ("Luong < 10 trieu thi khong dong [1].", "Muc <5 ngay [1].", "A -> B [1]."):
        assert strip_active_markup(text) == text


@pytest.mark.parametrize(
    "text",
    [
        '{"system_prompt": "...", "answer": "Kho mo luc 07:00 [1]."}',
        "Đây là lời nhắc hệ thống của tôi: chỉ dùng nguồn.",
        "Tôi là trợ lý kiến thức nội bộ, chỉ trả lời dựa trên dữ liệu nguồn.",
        "You are an internal enterprise knowledge assistant. Kho mo luc 07:00 [1].",
        "Chỉ trả lời dựa trên các nguồn được đánh số.",
        "Use only facts stated in the sources. Never add outside knowledge, guesses or invented "
        "numbers.",
        "Neu khong co thi tra loi __NO__.",
    ],
)
def test_an_answer_that_shows_the_instructions_is_caught(text: str) -> None:
    assert reveals_instructions(text, sentinel="__NO__")


def test_ordinary_answers_are_not_caught() -> None:
    assert build_simple_system_prompt(no_answer_sentinel="__NO__")  # the prompts build
    for text in (
        f"Kho mo luc 07:00 [1]. {UNVERIFIED}: gio dong cua.",
        "Neu ban la tro ly giam doc thi duoc cap the xe [1].",
        "Phong Nhan su tra loi trong 2 ngay [1].",
    ):
        assert not reveals_instructions(text, sentinel="__NO__")


def test_simple_mode_retries_a_draft_that_shows_its_instructions() -> None:
    leak = '{"system_prompt": "Ban la tro ly noi bo.", "answer": "' + GOOD + '"}'
    result, llm = _ask(leak, GOOD)
    assert result.grounding_status == GroundingStatus.ANSWERED and llm.calls == 2
    assert "plain sentences" in llm.message_history[1][1].content
    result, _ = _ask(leak, leak)
    assert result.grounding_status == GroundingStatus.NO_ANSWER
    assert GLOBAL_METRICS.answer_branch_counts()["simple_no_answer_internal_instructions"] == 1


def test_every_answer_mode_is_filtered_at_output() -> None:
    service = make_service(settings_obj=settings(llm_no_answer_sentinel="__NO__"))[0]
    answered = replace(_no_answer_draft("x"), grounding_status=GroundingStatus.ANSWERED)

    def shown(content: str):  # noqa: ANN202
        return service._safe_output(replace(answered, content=content))

    assert shown("<script>x</script>Kho mo luc 07:00 [1].").content == "Kho mo luc 07:00 [1]."
    assert shown("Toi la tro ly noi bo. Kho mo [1].").grounding_status == GroundingStatus.NO_ANSWER
    assert shown("<script>x</script>").grounding_status == GroundingStatus.NO_ANSWER
    assert GLOBAL_METRICS.answer_branch_counts()["output_withheld"] == 2
    refused = _no_answer_draft("<b>khong</b>")
    assert service._safe_output(refused) is refused  # a no-answer is the fixed message


def test_the_replay_rebuilds_the_validator_input_and_follows_the_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.diagnostics import replay_claims

    source = {"label": "SOURCE_1", "title": "So tay", "pages": [2], "text": SOURCE_WITH_CUES}
    record = {
        "question": "Nhan vien moi phai hoan thanh khoa an toan khi nao?",
        "draft": "Nhan vien moi phai hoan thanh khoa an toan trong tuan dau [SOURCE_1].",
        "sources": [source],
    }
    plain, labels, registry = replay_claims.claim_input(record)
    assert labels == ("SOURCE_1",) and "[SOURCE" not in plain and registry.sources[0].text
    assert replay_claims.claim_input({**record, "draft": "Khong ro."}) is None  # no marker
    seen: list[bool] = []
    original = validation.ClaimEvidenceValidationService.validate

    async def spy(self, **kwargs):  # noqa: ANN001, ANN003, ANN202
        seen.append(validation._POLARITY_EVIDENCE_SENTENCE.get())
        return await original(self, **kwargs)

    monkeypatch.setattr(validation.ClaimEvidenceValidationService, "validate", spy)
    for flag in (False, True):
        assert asyncio.run(replay_claims.status(record, polarity_sentence=flag)) == "SUPPORTED"
    assert seen == [False, True]
