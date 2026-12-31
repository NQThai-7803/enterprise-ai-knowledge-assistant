"""The invented set of docs/design/version-retrieval.md, part 1: a botanical garden's rules.

It proves that the mechanism works and is never reported as accuracy. The unit tests run the cases
on an in-memory library, the integration tests on PostgreSQL, both through the service's simple
answer path. Part 4 (the filter inside the query) runs them too, without case 14."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from app.llm.models import LLMGenerationResult

AS_OF = date(2031, 6, 15)
QUESTION = "Xin thông tin."  # shares no word with the documents: only the vectors rank them
TOP_K = 6
PART_1 = "rag_version_counterpart_enabled"
PART_4 = "rag_version_filter_in_query_enabled"


@dataclass(frozen=True)
class Version:
    code: str
    number: str
    text: str
    replaces: str | None = None
    starts: date | None = None
    ends: date | None = None
    lifecycle: str = "ACTIVE"
    ready: bool = True

    @property
    def key(self) -> str:
        return f"{self.code} {self.number}"

    @property
    def title(self) -> str:
        return f"Sổ tay {self.code}"

    @property
    def chunks(self) -> tuple[str, str]:
        return self.text, f"Phần hai của {self.code}. {self.text}"


VERSIONS: dict[str, Version] = {
    v.key: v
    for v in (
        Version("SK-HAT", "1.0", "Mỗi lượt được mượn 3 gói hạt giống.", None,
                date(2029, 3, 1), lifecycle="SUPERSEDED"),
        Version("SK-HAT", "2.0", "Mỗi lượt được mượn 5 gói hạt giống.", "SK-HAT 1.0",
                date(2030, 3, 1), lifecycle="SUPERSEDED"),
        Version("SK-HAT", "3.0", "Mỗi lượt được mượn 8 gói hạt giống.", "SK-HAT 2.0",
                date(2031, 3, 1)),
        Version("SK-DEN", "1.0", "Nhà kính tắt đèn lúc 19 giờ.", None, date(2030, 1, 1)),
        Version("SK-DEN", "2.0", "Nhà kính tắt đèn lúc 21 giờ.", "SK-DEN 1.0", date(2031, 9, 1)),
        Version("SK-ONG", "1.0", "Mỗi khu đặt được 4 thùng ong."),
        Version("SK-ONG", "2.0", "Mỗi khu đặt được 6 thùng ong.", "SK-ONG 1.0"),
        Version("SK-TUOI", "1.0", "Vườn lan được tưới 2 lượt mỗi ngày."),
        Version("SK-TUOI", "2.0", "Vườn lan được tưới 7 lượt mỗi ngày.", "SK-TUOI 1.0",
                date(2031, 9, 1)),
        Version("SK-GHE", "1.0", "Người chèo ghe mặc áo phao màu cam."),
        Version("SK-GHE", "2.0", "Ghe được trả về bến trước 17 giờ.", "SK-GHE 1.0"),
        Version("SK-LOA", "1.0", "Theo bản cũ, loa cầm tay được dùng trong 45 phút."),
        Version("SK-LEU", "1.0", "Lều được dựng tối đa 2 đêm.", None, date(2030, 1, 1)),
        Version("SK-LEU", "2.0", "Lều được dựng tối đa 9 đêm.", "SK-LEU 1.0", date(2031, 1, 1),
                lifecycle="ARCHIVED"),
        Version("SK-XE", "1.0", "Xe đẩy chở tối đa 40 kg.", None, date(2030, 1, 1)),
        Version("SK-XE", "2.0", "Xe đẩy chở tối đa 60 kg.", "SK-XE 1.0", date(2031, 1, 1),
                date(2031, 5, 31)),
        Version("SK-ANH", "1.0", "Buổi chụp ảnh kéo dài 90 phút.", lifecycle="SUPERSEDED"),
        Version("SK-CAU", "1.0", "Hồ sen cho đặt 12 cần câu.", None, date(2030, 1, 1)),
        Version("SK-CAU", "2.0", "Hồ sen cho đặt 15 cần câu.", "SK-CAU 1.0", date(2031, 1, 1),
                lifecycle="DRAFT"),
        Version("SK-VONG", "1.0", "Vòng hoa có 10 bông.", "SK-VONG 2.0"),
        Version("SK-VONG", "2.0", "Vòng hoa có 14 bông.", "SK-VONG 1.0"),
    )
}  # fmt: skip
FILLERS = tuple(
    Version(f"SK-PHU{n}", "", f"Phụ lục {n} mô tả {n}{n} loài cây.") for n in range(1, 6)
)
_NEWEST = {v.code: v.key for v in VERSIONS.values()}


def may_read(account: str, version: Version) -> bool:
    if account == "all" or version in FILLERS:
        return True
    if account == "old":
        return version.number == "1.0"
    if account == "new":
        return _NEWEST[version.code] == version.key
    assert account == "ends"
    return version.key in {"SK-HAT 1.0", "SK-HAT 3.0"}


@dataclass(frozen=True)
class Case:
    """`retrieved`: the versions the question itself finds. `expected`: the versions in the
    prompt. `searches`: the retrievals, 2 when the version that applies was looked up."""

    number: int
    retrieved: tuple[str, ...]
    account: str
    expected: tuple[str, ...]
    searches: int
    as_of: date = AS_OF
    changes: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    prompt_has: str | None = None
    answer_has: str | None = None
    search_fails: bool = False
    like_flag_off: bool = False

    def __str__(self) -> str:
        return f"case{self.number}"

    @property
    def family(self) -> dict[str, Version]:
        code = self.retrieved[0].split()[0]
        return {
            key: replace(version, **self.changes.get(key, {}))
            for key, version in VERSIONS.items()
            if version.code == code
        }

    @property
    def hidden(self) -> tuple[str, ...]:
        return tuple(k for k, v in self.family.items() if not may_read(self.account, v))


CASES = (
    Case(1, ("SK-HAT 1.0",), "all", ("SK-HAT 3.0",), 2),
    Case(2, ("SK-HAT 1.0", "SK-HAT 2.0"), "all", ("SK-HAT 3.0",), 2),
    Case(3, ("SK-HAT 1.0", "SK-HAT 3.0"), "all", ("SK-HAT 3.0",), 1),
    Case(4, ("SK-HAT 1.0", "SK-HAT 3.0"), "ends", ("SK-HAT 3.0",), 1),
    Case(5, ("SK-HAT 1.0", "SK-HAT 3.0"), "ends", ("SK-HAT 1.0",), 1, as_of=date(2030, 6, 15)),
    Case(6, ("SK-HAT 1.0",), "old", ("SK-HAT 1.0",), 1, like_flag_off=True),
    Case(7, ("SK-DEN 2.0",), "all", ("SK-DEN 1.0",), 2),
    Case(8, ("SK-DEN 2.0",), "new", ("SK-DEN 2.0",), 1,
         answer_has="chưa có hiệu lực, áp dụng từ 01/09/2031", like_flag_off=True),
    Case(9, ("SK-DEN 1.0",), "all", ("SK-DEN 1.0",), 1, like_flag_off=True),
    Case(10, ("SK-ONG 1.0",), "all", ("SK-ONG 2.0",), 2),
    Case(11, ("SK-TUOI 2.0",), "all", ("SK-TUOI 1.0",), 2),
    Case(12, ("SK-GHE 1.0",), "all", ("SK-GHE 2.0",), 2),
    Case(13, ("SK-LOA 1.0",), "all", ("SK-LOA 1.0",), 1, like_flag_off=True),
    Case(14, ("SK-HAT 1.0",), "all", ("SK-HAT 1.0",), 2, search_fails=True, like_flag_off=True),
    Case(15, ("SK-VONG 1.0", "SK-VONG 2.0"), "all", ("SK-VONG 1.0", "SK-VONG 2.0"), 1),
    Case(21, ("SK-LEU 1.0", "SK-LEU 2.0"), "all", ("SK-LEU 2.0",), 1,
         prompt_has="lifecycle: ARCHIVED", like_flag_off=True),
    Case(22, ("SK-LEU 1.0",), "all", ("SK-LEU 2.0",), 2, prompt_has="lifecycle: ARCHIVED"),
    Case(23, ("SK-XE 1.0",), "all", ("SK-XE 2.0",), 2, prompt_has="no longer in force"),
    Case(24, ("SK-XE 1.0",), "old", ("SK-XE 1.0",), 1, like_flag_off=True),
    Case(25, ("SK-ANH 1.0",), "all", ("SK-ANH 1.0",), 1, like_flag_off=True),
    Case(26, ("SK-CAU 1.0",), "all", ("SK-CAU 1.0",), 1, like_flag_off=True),
    Case(27, ("SK-ONG 2.0",), "new", ("SK-ONG 2.0",), 1),
    Case(28, ("SK-HAT 1.0",), "all", ("SK-HAT 2.0",), 2,
         changes={"SK-HAT 3.0": {"ready": False}}),
)  # fmt: skip
HIDDEN_CASES = tuple(case for case in CASES if case.hidden)
# Part 4 has no second retrieval. These 13 cases hold as written.
FILTER_CASES = tuple(case for case in CASES if case.searches == 1)
# In these 9 the question misses the version that applies: the set ranks it below the fillers, so
# that part 1 has something to look up. A filter does not lift it, so they follow the criterion the
# owner amended on 2026-12-31 (part 4, point 1) and run in two situations.
# 1. As written: the question misses that version.
MISSED_CASES = tuple(case for case in CASES if case.searches == 2 and not case.search_fails)
# 2. The question finds it: both versions are retrieved.
FOUND_CASES = tuple(
    replace(case, retrieved=case.retrieved + case.expected, searches=1) for case in MISSED_CASES
)
# Both versions already retrieved: not cases of the set, but prompts that must not move.
BOTH_RETRIEVED = tuple(
    Case(100 + n, (f"{code} 1.0", f"{code} 2.0"), "all", (f"{code} {kept}",), 1, like_flag_off=True)
    for n, (code, kept) in enumerate(
        (("SK-DEN", "1.0"), ("SK-ONG", "2.0"), ("SK-TUOI", "1.0"), ("SK-GHE", "2.0"),
         ("SK-XE", "2.0"))
    )
)  # fmt: skip


def without_hidden(case: Case) -> dict[str, Version]:
    """The family as if the hidden versions had never existed: the version after a hidden one
    replaces the one before it directly."""
    family = case.family

    def older(version: Version) -> str | None:
        seen, key = {version.key}, version.replaces
        while key is not None and key in case.hidden and key not in seen:
            seen.add(key)
            key = family[key].replaces
        return None if key in case.hidden else key

    return {k: replace(v, replaces=older(v)) for k, v in family.items() if k not in case.hidden}


def similarities(case: Case, version: Version) -> tuple[float, float]:
    """One per chunk. A version the question should not find ranks below the fillers; a hidden
    one ranks first, so only the permission filter keeps it out."""
    if version in FILLERS:
        n = FILLERS.index(version)
        return 0.90 - n / 50, 0.30
    if version.key in case.retrieved:
        n = case.retrieved.index(version.key)
        return 0.97 - n / 100, 0.89 - n / 1000
    return (0.99, 0.98) if version.key in case.hidden else (0.60, 0.55)


class EchoLLM:
    """States the first line of SOURCE_1, cited; keeps every prompt."""

    def __init__(self) -> None:
        self.prompts: list[tuple[tuple[str, str], ...]] = []

    async def generate(
        self, *, messages: Iterable[Any], temperature: float, max_output_tokens: int
    ) -> LLMGenerationResult:
        self.prompts.append(tuple((m.role, m.content) for m in messages))
        source = re.search(
            r"--- SOURCE_1 START ---.*?Content:\n(.+?)\n", self.prompts[-1][1][1], re.S
        )
        assert source is not None
        return LLMGenerationResult(
            content=f"{source[1].rstrip('.')} [SOURCE_1].", model="fake", finish_reason="stop",
            prompt_tokens=1, completion_tokens=1, response_time_ms=1,
        )  # fmt: skip


@dataclass(frozen=True)
class Outcome:
    """Everything a run shows. Two runs with equal outcomes cannot be told apart."""

    prompts: tuple[tuple[tuple[str, str], ...], ...]
    answer: str
    status: str
    citations: int
    searches: int
    counters: tuple[tuple[str, int], ...]
    logs: tuple[str, ...]

    @property
    def everything(self) -> str:
        return "\n".join([*(c for p in self.prompts for _, c in p), self.answer, *self.logs])


def shown(case: Case, outcome: Outcome) -> set[str]:
    prompt = outcome.prompts[0][1][1]
    return {key for key, version in case.family.items() if version.text in prompt}


def check(case: Case, outcome: Outcome) -> None:
    prompt = outcome.prompts[0][1][1]
    assert shown(case, outcome) == set(case.expected)
    assert outcome.searches == case.searches
    assert case.prompt_has is None or case.prompt_has in prompt
    assert outcome.status == "ANSWERED"
    if case.answer_has:
        assert case.answer_has in outcome.answer
    else:
        assert "Lưu ý" not in outcome.answer
    for key in case.hidden:
        version = case.family[key]
        for trace in (version.text, f"{version.code} v{version.number}"):
            assert trace not in outcome.everything, (key, trace)


def counters() -> tuple[tuple[str, int], ...]:
    from app.observability.metrics import GLOBAL_METRICS

    return tuple(sorted((k, n) for k, n in GLOBAL_METRICS.answer_branch_counts().items() if n))


def logged(records: Iterable[Any]) -> tuple[str, ...]:
    """Every log line with its extras, without the times."""
    standard = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}
    return tuple(
        re.sub(r'(_ms"?: )\d+', r"\1-", r.getMessage())
        + str({k: v for k, v in vars(r).items() if k not in standard})
        for r in records
    )
