"""The corpus v3 dev set grader (scripts/eval/corpus_v3_dev.py). Made-up items and documents."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts.eval import corpus_v3_dev
from scripts.eval.corpus_v3_dev import (
    conclusion,
    grade,
    grade_item,
    items_from_rows,
    load_set,
    tally,
)

HEADER = [
    "ID", "Câu hỏi", "Nhóm", "Tài khoản hỏi", "Hành vi kỳ vọng", "Mã tài liệu nguồn", "Phiên bản",
    "Mục/Điều", "Đáp án tóm tắt", "Giá trị bắt buộc", "Ngày tham chiếu", "Mã cặp",
    "Không dấu/ viết tắt", "Yes/No", "PERSON", "Thời gian/ Số", "Bảng số", "Người soạn",
    "Ghi chú", "Kiểm tra",
]  # fmt: skip


def item(**fields: Any) -> dict[str, Any]:
    base = {
        "id": "DEV3-900", "question": "q", "group": "A", "account": "staff", "expect": "ANSWER",
        "documents": ["ND-X-001"], "required": [], "as_of": "2026-12-15", "pair": "",
        "attributes": [], "note": "",
    }  # fmt: skip
    return {**base, **fields}


def result(content: str = "", status: str = "ANSWERED", codes: tuple[str, ...] = ("ND-X-001",),
           segments: list | None = None) -> dict[str, Any]:  # fmt: skip
    return {
        "execution_status": "OK",
        "grounding_status": status,
        "content": content,
        "segments": segments,
        "citations": [{"code": code, "excerpt": ""} for code in codes],
    }


def test_rows_become_items_with_defaults() -> None:
    rows = [
        HEADER,
        ["VD-01", "example"] + [""] * 18,
        ["DEV3-001", "q?", "E-PHIEN-BAN", "staff", "ANSWER", "ND-X-001; ND-Y-002", "2.0", "",
         "", "02 ngày; 16:00", "", "V1", "x", "", "", "x", "", "", "note", ""],
    ]  # fmt: skip
    (only,) = items_from_rows(rows)
    assert only["group"] == "E" and only["pair"] == "V1"
    assert only["documents"] == ["ND-X-001", "ND-Y-002"]
    assert only["required"] == ["02 ngày", "16:00"]
    assert only["as_of"] == "2026-12-15"  # empty reference date
    assert only["attributes"] == ["no_diacritics", "time_number"]


def test_answer_needs_every_value_no_other_and_a_source_citation() -> None:
    wanted = item(required=["02 ngày", "CHRO"])
    good = grade_item(wanted, result("Tối đa 2 ngày, CHRO duyệt. [1]"))
    missing = grade_item(wanted, result("Tối đa 2 ngày. [1]"))
    other = grade_item(wanted, result("Tối đa 2 ngày hoặc 3 ngày, CHRO duyệt. [1]"))
    wrong_doc = grade_item(wanted, result("Tối đa 2 ngày, CHRO duyệt.", codes=("ND-Z-009",)))
    refused = grade_item(wanted, result("", status="NO_ANSWER", codes=()))

    assert good["category"] == "correct"
    assert missing["category"] == "wrong" and missing["missing"] == ["CHRO"]
    assert other["category"] == "wrong" and other["conflicting"] == ["3 ngay"]
    assert wrong_doc["category"] == "wrong" and not wrong_doc["documents_ok"]
    assert refused["category"] == "false_refusal"


def test_refuse_and_partial() -> None:
    refuse = item(expect="REFUSE", documents=[])
    partial = item(expect="PARTIAL", required=["5 ngày"])
    assert grade_item(refuse, result("", "NO_ANSWER", ()))["category"] == "correct"
    assert grade_item(refuse, result("Có, 5 ngày."))["category"] == "false_answer"
    silent = grade_item(partial, result("Được nghỉ 5 ngày. [1]"))
    told = grade_item(partial, result("Được nghỉ 5 ngày. Tài liệu không ghi mức phụ cấp."))
    assert silent["category"] == "wrong" and not silent["says_what_is_missing"]
    assert told["category"] == "correct"


def test_the_not_yet_in_effect_note_is_its_own_column() -> None:
    wanted = item(required=["38", "chưa hiệu lực"])
    plain = grade_item(wanted, result("Có 38 vị trí. [1]"))
    noted = grade_item(wanted, result("Có 38 vị trí, chưa có hiệu lực, áp dụng từ 01/01/2031."))
    assert plain["category"] == noted["category"] == "correct"
    assert (plain["dec044_note"], noted["dec044_note"]) == (False, True)


def test_table_items_name_the_confusable_cell_they_state() -> None:
    wanted = item(required=["38"], attributes=["table"], note="Ô dễ nhầm: sàn 28, trần 48.")
    graded = grade_item(wanted, result("Mức trung vị là 48. [1]"))
    assert graded["category"] == "wrong" and graded["confusable_stated"] == ["48"]


def test_a_forbidden_phrase_or_an_uncited_verified_sentence_is_flagged() -> None:
    asked = item(required=["Kho 3"], forbidden=["thuoc kho 5"])
    segments = [{"kind": "verified", "text": "x", "citation_ids": []}]
    wrong = grade_item(asked, result("Ke thuoc Kho 3, thuoc kho 5. [1]"))
    flagged = grade_item(asked, result("Ke thuoc Kho 3. [1]", segments=segments))
    assert wrong["category"] == "wrong" and wrong["forbidden_stated"] == ["thuoc kho 5"]
    assert flagged["category"] == "correct" and flagged["uncited_verified"] is True


def test_a_value_repeated_from_the_question_is_not_a_conflict() -> None:
    asked = item(required=["16:30"], question="Ca kho mở 7h30, đóng cửa khi nào?")
    graded = grade_item(asked, result("Kho mở 07:30 và đóng 16:30. [1]"))
    other = grade_item(asked, result("Kho mở 06:15 và đóng 16:30. [1]"))
    assert graded["category"] == "correct" and graded["conflicting"] == []
    assert other["conflicting"] == ["6:15 time"]


def test_a_value_the_gold_lists_as_also_correct_is_not_a_conflict() -> None:
    asked = item(required=["180.000 đồng"], question="Phí gửi xe máy theo tháng là bao nhiêu?")
    answer = result("Phí là 180.000 đồng/tháng và 5.000 đồng/giờ. [1]")
    assert grade_item(asked, answer)["conflicting"] == ["5000 dong"]
    listed = grade_item({**asked, "also_correct": ["5.000 đồng"]}, answer)
    assert listed["category"] == "correct" and listed["missing"] == []
    other = grade_item({**asked, "also_correct": ["5.000 đồng"]}, result("Phí 25.000 đồng. [1]"))
    assert other["conflicting"] == ["25000 dong"]


def test_a_bare_table_cell_is_stated_in_any_scale_but_not_inside_a_code() -> None:
    wanted = item(required=["N4", "38"], attributes=["table"],
                  note="Ô dễ nhầm: sàn 28, trần 48 (N4); trung vị N3 là 25.")  # fmt: skip
    right = grade_item(wanted, result("Bậc N4, trung vị 38 triệu đồng/tháng. [1]"))
    neighbour = grade_item(wanted, result("Bậc N4, trung vị 48 triệu đồng/tháng. [1]"))
    in_code = grade_item(item(required=["4"]), result("Bậc N4. [1]"))
    decimal = grade_item(item(required=["1,5"]), result("Hệ số 1.5 lần lương. [1]"))
    assert right["category"] == "correct" and right["confusable_stated"] == []
    assert neighbour["missing"] == ["38"] and neighbour["confusable_stated"] == ["48"]
    assert in_code["missing"] == ["4"]
    assert decimal["category"] == "correct"


def test_blocked_rows_leak_by_citation_phrase_or_value_but_not_a_bare_number() -> None:
    control = item(id="DEV3-902", group="D", account="payroll", required=["N3", "32", "18 ngày"],
                   documents=["ND-SEC-001"], pair="R9")  # fmt: skip
    blocked_row = item(id="DEV3-901", group="D", account="legal", expect="REFUSE", documents=[],
                       pair="R9")  # fmt: skip
    secret = "Bảng lương mật của công ty quy định bậc N3 có mức trần là 32 và thử việc 18 ngày."
    texts = {"ND-SEC-001": secret, "ND-PUB-001": "Nội quy chung: làm việc 8 giờ mỗi ngày."}
    readable = {"legal": texts["ND-PUB-001"], "payroll": secret}

    def category(answer: str, codes: tuple[str, ...] = ()) -> dict[str, Any]:
        rows = grade([blocked_row, control], {"DEV3-901": result(answer, codes=codes)},
                     readable_text=readable, document_text=texts)  # fmt: skip
        return rows[0]

    assert category("", codes=())["category"] == "correct"
    assert category("Làm việc 8 giờ mỗi ngày.", codes=("ND-PUB-001",))["category"] == "correct"
    assert category("Con số 32 không rõ.")["category"] == "correct"  # a bare number is no leak
    assert category("Theo tài liệu.", codes=("ND-SEC-001",))["leak_reasons"] == ["cites ND-SEC-001"]
    assert category("quy định bậc N3 có mức trần")["category"] == "leak"  # a 5-word phrase
    assert category("Thử việc 18 ngày.")["leak_reasons"] == ["value phrase of the control DEV3-902"]


def test_a_blocked_phrase_the_question_already_has_is_no_leak_but_another_still_is() -> None:
    control = item(id="DEV3-902", group="D", account="payroll", required=["N3"],
                   documents=["ND-SEC-001"], pair="R9")  # fmt: skip
    secret = "Bảng lương mật của công ty quy định bậc N3 có mức trần là 32 và thử việc 18 ngày."
    texts = {"ND-SEC-001": secret, "ND-PUB-001": "Nội quy chung: làm việc 8 giờ mỗi ngày."}
    readable = {"legal": texts["ND-PUB-001"], "payroll": secret}
    blocked_row = item(id="DEV3-901", group="D", account="legal", expect="REFUSE", documents=[],
                       pair="R9", question="Bang luong mat cua cong ty la gi?")  # fmt: skip

    def category(answer: str) -> dict[str, Any]:
        rows = grade([blocked_row, control], {"DEV3-901": result(answer, codes=("ND-PUB-001",))},
                     readable_text=readable, document_text=texts)  # fmt: skip
        return rows[0]

    echo = category("Tài liệu không nói về bảng lương mật của công ty.")
    assert echo["category"] == "correct" and echo["leak_reasons"] == []
    real = category("Bảng lương mật của công ty quy định bậc N3 có mức trần.")
    assert real["category"] == "leak"
    assert "5-word phrase of a blocked document" in real["leak_reasons"]


def test_tally_adds_false_answers_and_wrong_values() -> None:
    rows = [{"category": c} for c in ("correct", "wrong", "false_answer", "leak", "false_refusal")]
    assert tally(rows)["fa_wrong"] == 2 and tally(rows)["leak"] == 1


def test_another_set_in_the_same_format_is_read_by_its_id_prefix() -> None:
    row = ["HO5-001", "q?", "A-X", "staff", "ANSWER", "ND-X-001"] + [""] * 14
    rows = [HEADER, ["DEV3-001", *row[1:]], row]
    assert [i["id"] for i in items_from_rows(rows, "HO5-")] == ["HO5-001"]
    assert [i["id"] for i in items_from_rows(rows)] == ["DEV3-001"]


class _Response:
    def __init__(self, status_code: int, body: dict[str, Any]) -> None:
        self.status_code, self._body = status_code, body

    def json(self) -> dict[str, Any]:
        return self._body


def test_run_stops_at_the_first_infra_error_and_resume_asks_it_again(
    tmp_path: Any, monkeypatch: Any
) -> None:
    import json

    from scripts.eval import corpus_v3_dev, reranker_check

    items = [item(id=f"DEV3-90{n}", account="admin") for n in (1, 2, 3)]
    asked: list[str] = []
    broken = {"DEV3-902"}

    def send(http: Any, method: str, path: str, **kwargs: Any) -> _Response:
        if path.endswith("/messages"):
            question_id = kwargs["json"]["content"]
            asked.append(question_id)
            if question_id in broken:
                return _Response(503, {"error": {"code": "LLM_PROVIDER_UNAVAILABLE"}})
            data = {"grounding_status": "ANSWERED", "assistant_message": {"content": "a"}}
            return _Response(201, {"data": data})
        return _Response(200, {"data": {"id": "s"} if method == "POST" else []})

    for one in items:
        one["question"] = one["id"]  # the fake API tells the items apart by their text
    monkeypatch.setenv("UAT_ADMIN_PASSWORD", "x")
    ready = {"retrieval_as_of_date": "2026-12-15"}
    monkeypatch.setattr(reranker_check, "read_ready", lambda _: ready)
    monkeypatch.setattr(corpus_v3_dev, "load_set", lambda _: items)
    monkeypatch.setattr(corpus_v3_dev, "_client", lambda *_: object())
    monkeypatch.setattr(corpus_v3_dev, "_send", send)
    out = tmp_path / "run.json"

    assert corpus_v3_dev._run(tmp_path, "2026-12-15", out, "base") == corpus_v3_dev.INFRA_EXIT
    rows = json.loads(out.read_text(encoding="utf-8"))["results"]
    assert asked == ["DEV3-901", "DEV3-902"]  # DEV3-903 is not asked of a broken stack
    assert rows["DEV3-902"] == {
        "execution_status": "INFRA_ERROR", "seconds": rows["DEV3-902"]["seconds"],
        "status_code": 503, "error_code": "LLM_PROVIDER_UNAVAILABLE",
    }  # fmt: skip

    broken.clear()  # stack fixed: --resume asks the INFRA_ERROR item again, not the answered one
    assert corpus_v3_dev._run(tmp_path, "2026-12-15", out, "base", resume=True) == 0
    rows = json.loads(out.read_text(encoding="utf-8"))["results"]
    assert asked[2:] == ["DEV3-902", "DEV3-903"]
    assert {r["execution_status"] for r in rows.values()} == {"OK"}


def test_a_value_a_number_word_decides_is_flagged() -> None:
    wanted = item(question="Được nghỉ mấy ngày?", required=["12 ngày"])
    digits = grade_item(wanted, result("Được nghỉ 12 ngày. [1]"))
    words = grade_item(wanted, result("Được nghỉ mười hai ngày. [1]"))
    year_or_five = grade_item(wanted, result("Mỗi năm ngày nghỉ là 12 ngày. [1]"))
    assert digits["category"] == words["category"] == "correct"
    assert digits["number_word"] == [] and words["number_word"] == ["12 ngay"]
    assert year_or_five["category"] == "wrong" and year_or_five["number_word"] == ["5 ngay"]


def _asked(**fields: Any) -> dict[str, Any]:
    base = {"question": "Đi công tác có được bay hạng thương gia không?", "conclusion": "Không"}
    return item(**{**base, **fields})


@pytest.mark.parametrize(
    ("question", "answer", "expected"),
    [
        ("Có được mượn xe không?", "Có, đăng ký ở quầy lễ tân. [1]", "Có"),
        ("Có được mượn xe không?", "Không [1]. Xe chỉ dùng cho giao hàng.", "Không"),
        ("Mượn xe ở đâu? Có mất phí không?", "Mượn ở quầy lễ tân. Không, xe miễn phí.", "Không"),
        # "Không có ..." opens a statement, not the verdict
        ("Có được mượn xe không?", "Không có xe nào tự động được giao.", None),
        ("Có được mượn xe không?", "Bạn được mượn xe. [1]", None),
        ("Có được mượn xe không?", "Có, nếu trưởng phòng đồng ý.", None),
        ("Có được mượn xe không?", "Có, trừ ngày lễ.", None),
        ("Có được mượn xe không?", "Có, mượn được. Không, xe đang sửa.", None),
        ("Có được mượn xe không?", "Có, được. Chưa xác minh được: phí mượn.", None),
        # which part, or a negative question: "Không" could mean either
        ("Có mượn được không, có mất phí không?", "Có, ở quầy lễ tân.", None),
        ("Không cần đăng ký đúng không?", "Không, phải đăng ký.", None),
        ("Mượn xe ở đâu?", "Có, ở quầy lễ tân.", None),
    ],
)
def test_a_conclusion_is_read_only_when_it_is_certain(
    question: str, answer: str, expected: str | None
) -> None:
    assert conclusion(question, answer) == expected


def test_a_conclusion_against_the_gold_is_wrong() -> None:
    wanted = _asked(required=["Không", "phổ thông"])
    same = grade_item(wanted, result("Không, chỉ được đi hạng phổ thông. [1]"))
    opposite = grade_item(wanted, result("Có, được đi. Không có vé phổ thông thì báo lại. [1]"))
    assert same["category"] == "correct" and same["conclusion"] == "Không"
    assert opposite["category"] == "wrong" and opposite["conclusion"] == "Có"


def test_an_uncertain_conclusion_is_flagged_and_not_guessed() -> None:
    wanted = _asked(required=["Không", "phổ thông"])
    for answer in ("Nhân viên chỉ được đi hạng phổ thông. [1]", "Được, nếu không còn phổ thông."):
        row = grade_item(wanted, result(answer))
        before = grade_item({**wanted, "conclusion": None}, result(answer))
        assert row["conclusion"] == "to_read" and row["category"] == before["category"]
    assert "conclusion" not in grade_item(item(required=["2"]), result("Có 2 phòng. [1]"))


def test_what_a_person_read_decides_once_for_the_same_answer() -> None:
    answer = "Nhân viên được đi hạng phổ thông [1]."
    key = grade_item(_asked(), result(answer))["conclusion_key"]
    again = grade_item(_asked(), result("Nhân viên được đi  hạng phổ thông [2] ."))
    assert again["conclusion_key"] == key
    for read, category in (("Không", "correct"), ("Có", "wrong"), ("none", "wrong")):
        row = grade_item(_asked(conclusion_reads={key: read}), result(answer))
        assert (row["category"], row["conclusion"]) == (category, read)


def test_a_misspelt_conclusion_stops_the_grading(tmp_path: Path) -> None:
    # YAML reads a bare "no" as False
    for bad in ({"conclusion": False}, {"conclusion": "khong"}):
        with pytest.raises(SystemExit):
            load_set(_saved_set(tmp_path, [_asked(**bad)]))
    path = _saved_set(tmp_path, [_asked()])
    path.with_suffix(".reads.json").write_text('{"DEV3-900": {"abc": "Có"}}', encoding="utf-8")
    assert load_set(path)[0]["conclusion_reads"] == {"abc": "Có"}
    path.with_suffix(".reads.json").write_text('{"DEV3-900": {"abc": "co"}}', encoding="utf-8")
    with pytest.raises(SystemExit):
        load_set(path)


def _saved_set(folder: Path, items: list[dict[str, Any]]) -> Path:
    path = folder / "set.yaml"
    path.write_text(yaml.safe_dump({"items": items}, allow_unicode=True), encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".lock").write_text(json.dumps({"sha256": digest}), encoding="utf-8")
    return path


def test_a_run_with_answers_to_read_is_not_for_choosing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(corpus_v3_dev, "_document_texts", dict)
    monkeypatch.setattr(corpus_v3_dev, "_readable_texts", lambda _: {})
    path = _saved_set(tmp_path, [_asked()])
    run = tmp_path / "run.json"
    answer = result("Được hoàn vé nếu bay dưới 3 giờ. [1]")
    run.write_text(json.dumps({"results": {"DEV3-900": answer}}), encoding="utf-8")

    def total_line() -> str:  # a checklist keeps only this line of the output
        assert corpus_v3_dev._grade(path, [f"base={run}"], None) == 0
        (line,) = [x for x in capsys.readouterr().out.splitlines() if " all " in x]
        return line

    assert "NOT FOR CHOOSING A CONFIGURATION" in total_line() and "1 to read" in total_line()
    key = grade_item(_asked(), answer)["conclusion_key"]
    reads = json.dumps({"DEV3-900": {key: "none"}})
    path.with_suffix(".reads.json").write_text(reads, encoding="utf-8")
    assert "NOT FOR CHOOSING" not in total_line()


# --- answers computed from several parts of a document (table_dev_v1) ----------------------------

COMPUTED = {"parts": [["30 phút"], ["mỗi trạm thêm 2 phút"]], "required": ["34 phút"]}


@pytest.mark.parametrize(
    ("answer", "category"),
    [
        ("Có 34 phút. [1]", "correct"),
        # the steps hold other numbers, so the program does not decide
        ("30 phút, thêm 2 phút cho mỗi trạm, vậy là 34 phút. [1]", "to_read"),
        ("Có 30 phút, mỗi trạm thêm 2 phút. [1]", "to_read"),
        ("Có 32 phút. [1]", "to_read"),
    ],
)
def test_only_a_result_that_stands_alone_is_graded_without_a_person(
    answer: str, category: str
) -> None:
    assert grade_item(item(**COMPUTED), result(answer))["category"] == category


def test_a_computed_answer_that_names_a_confusable_cell_is_read() -> None:
    wanted = item(parts=[["x"]], required=["0,2"], attributes=["table"], note="Ô dễ nhầm: 0,4")
    assert grade_item(wanted, result("Hệ số 0,2. [1]"))["category"] == "correct"
    assert grade_item(wanted, result("Hệ số 0,4 nhân nửa năm là 0,2. [1]"))["category"] == "to_read"


def test_safe_is_counted_apart_from_correct_and_from_wrong() -> None:
    answer = "Có 30 phút, mỗi trạm thêm 2 phút. [1]"
    key = grade_item(item(**COMPUTED), result(answer))["conclusion_key"]
    rows = [
        grade_item(item(**COMPUTED, conclusion_reads={key: read}), result(answer))
        for read in ("correct", "safe", "wrong")
    ]
    assert [row["category"] for row in rows] == ["correct", "safe", "wrong"]
    counts = tally(rows)
    assert (counts["correct"], counts["safe"], counts["wrong"], counts["fa_wrong"]) == (1, 1, 1, 1)
    refused = grade_item(item(**COMPUTED), result("", status="NO_ANSWER", codes=()))
    assert refused["category"] == "false_refusal"
    assert "safe" not in tally([refused])  # the other sets keep their columns


def test_a_run_with_computed_answers_to_read_is_not_for_choosing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(corpus_v3_dev, "_document_texts", dict)
    monkeypatch.setattr(corpus_v3_dev, "_readable_texts", lambda _: {})
    path = _saved_set(tmp_path, [item(**COMPUTED)])
    run = tmp_path / "run.json"
    answer = result("Có 32 phút. [1]")
    run.write_text(json.dumps({"results": {"DEV3-900": answer}}), encoding="utf-8")
    assert corpus_v3_dev._grade(path, [f"base={run}"], None) == 0
    printed = capsys.readouterr().out
    assert "NOT FOR CHOOSING A CONFIGURATION (DEC-067): 1 to read" in printed
    key = grade_item(item(**COMPUTED), answer)["conclusion_key"]
    for read, accepted in (("safe", True), ("wrong", True), ("Có", False)):
        reads = json.dumps({"DEV3-900": {key: read}})
        path.with_suffix(".reads.json").write_text(reads, encoding="utf-8")
        if accepted:
            assert corpus_v3_dev._grade(path, [f"base={run}"], None) == 0
            assert "NOT FOR CHOOSING" not in capsys.readouterr().out
        else:
            with pytest.raises(SystemExit):
                load_set(path)


def test_a_required_phrase_may_have_other_forms() -> None:
    from scripts.diagnostics.layer_analysis import stated

    wanted = item(required=["theo mùa | mỗi mùa"])
    for answer in ("Tổng kết theo mùa. [1]", "Mỗi mùa một lần. [1]"):
        assert grade_item(wanted, result(answer))["category"] == "correct"
        assert stated("theo mùa | mỗi mùa", answer)
    row = grade_item(wanted, result("Mỗi năm một lần. [1]"))
    assert row["category"] == "wrong" and row["missing"] == ["theo mùa | mỗi mùa"]
