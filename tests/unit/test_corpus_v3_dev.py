"""The corpus v3 dev set grader (scripts/eval/corpus_v3_dev.py). Made-up items and documents."""

from __future__ import annotations

from typing import Any

from scripts.eval.corpus_v3_dev import grade, grade_item, items_from_rows, tally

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
