"""Question fingerprints on made-up questions: matching, refusal on no source, no plain text."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.eval import question_leak as leak
from scripts.eval.question_leak import QuestionSourceError

DEV = [("D1", "Một hai ba bốn năm sáu bảy tám")]
HELDOUT = [("T1", "alpha beta gamma delta epsilon")]
EXPECTED = {"dev": 1, "heldout": 1}


def _files(tmp_path: Path, payload: object, sha: str = "abc") -> tuple[Path, Path]:
    path = tmp_path / "fingerprints.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps({"sha256": sha}), encoding="utf-8")
    return path, lock


def _payload(dev=DEV, heldout=HELDOUT) -> dict:
    return leak.build_payload(dev, heldout, "abc")


def test_folding_makes_diacritics_case_and_escapes_compare_equal() -> None:
    plain = leak.words("Được nghỉ PHÉP năm")
    assert plain == ["duoc", "nghi", "phep", "nam"]
    assert leak.words(r"Được nghỉ phép năm") == plain


def test_payload_holds_no_question_text() -> None:
    text = json.dumps(_payload())
    for word in ("alpha", "epsilon", "bốn", "bon", "Một"):
        assert word not in text


def test_a_line_sharing_a_4_gram_is_a_hit_and_names_only_the_source_and_id() -> None:
    lines = [
        ("app/a.py", 7, 'x = "ALPHA beta GAMMA delta"'),
        ("app/a.py", 8, 'y = "alpha beta gamma"'),
        ("app/b.py", 3, "# hai ba bon nam"),
    ]
    assert leak.find_hits(_payload(), lines) == [
        ("app/a.py", 7, "heldout", "T1"),
        ("app/b.py", 3, "dev", "D1"),
    ]


def test_short_question_still_gets_a_fingerprint() -> None:
    assert len(leak.fingerprint("hai từ")) == 1
    assert leak.fingerprint("!!!") == []


def test_a_line_holding_a_whole_short_question_is_a_hit() -> None:
    payload = _payload(heldout=[("T2", "Omega là gì?")])
    lines = [("app/a.py", 1, 'x = "Omega la gi?"'), ("app/a.py", 2, 'y = "Omega la')]
    assert leak.find_hits(payload, lines) == [("app/a.py", 1, "heldout", "T2")]


def test_stale_held_out_v2_lock_fails(tmp_path: Path) -> None:
    payload = leak.build_payload(DEV, HELDOUT, "abc", heldout_v2=HELDOUT, lock_v2_sha256="v2")
    path, lock = _files(tmp_path, payload)
    lock_v2 = tmp_path / "lock_v2.json"
    lock_v2.write_text(json.dumps({"sha256": "other"}), encoding="utf-8")
    expected = {**EXPECTED, "heldout_v2": 1}
    with pytest.raises(QuestionSourceError, match="held-out v2"):
        leak.load_fingerprints(path, lock, expected, lock_v2)
    lock_v2.write_text(json.dumps({"sha256": "v2"}), encoding="utf-8")
    assert leak.load_fingerprints(path, lock, expected, lock_v2)


def test_stale_held_out_v3_lock_fails(tmp_path: Path) -> None:
    payload = leak.build_payload(DEV, HELDOUT, "abc", heldout_v3=HELDOUT, lock_v3_sha256="v3")
    path, lock = _files(tmp_path, payload)
    lock_v3 = tmp_path / "lock_v3.json"
    lock_v3.write_text(json.dumps({"sha256": "other"}), encoding="utf-8")
    expected = {**EXPECTED, "heldout_v3": 1}
    with pytest.raises(QuestionSourceError, match="held-out v3"):
        leak.load_fingerprints(path, lock, expected, lock_v3=lock_v3)
    lock_v3.write_text(json.dumps({"sha256": "v3"}), encoding="utf-8")
    assert leak.load_fingerprints(path, lock, expected, lock_v3=lock_v3)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"sources": {}},
        {"sources": {"dev": {"items": {}}, "heldout": {"items": {"T1": ["x"]}}}},
        {"sources": {"dev": {"items": {"D1": []}}, "heldout": {"items": {"T1": []}}}},
    ],
)
def test_empty_or_broken_source_fails(tmp_path: Path, payload: dict) -> None:
    path, lock = _files(tmp_path, payload)
    with pytest.raises(QuestionSourceError):
        leak.load_fingerprints(path, lock, EXPECTED)


def test_missing_file_and_stale_lock_fail(tmp_path: Path) -> None:
    path, lock = _files(tmp_path, _payload(), sha="other")
    with pytest.raises(QuestionSourceError, match="another held-out"):
        leak.load_fingerprints(path, lock, EXPECTED)
    with pytest.raises(QuestionSourceError, match="missing"):
        leak.load_fingerprints(tmp_path / "absent.json", lock, EXPECTED)
    lock.unlink()
    with pytest.raises(QuestionSourceError, match="lock missing"):
        leak.load_fingerprints(path, lock, EXPECTED)


def test_valid_file_loads(tmp_path: Path) -> None:
    path, lock = _files(tmp_path, _payload())
    assert leak.load_fingerprints(path, lock, EXPECTED)["sources"]["dev"]["count"] == 1


def test_no_source_exits_2_never_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    real = leak.load_fingerprints
    monkeypatch.setattr(leak, "load_fingerprints", lambda: real(tmp_path / "x", tmp_path / "y", {}))
    assert leak.main(["check"]) == 2
    assert leak.main(["overlap"]) == 2
    assert "fingerprint file missing" in capsys.readouterr().err


def test_check_exit_codes_for_a_hit_and_clean_diff(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(leak, "load_fingerprints", _payload)
    monkeypatch.setattr(leak, "added_lines", lambda *_: [("app/a.py", 1, "alpha beta gamma delta")])
    assert leak.main(["check"]) == 1
    out = capsys.readouterr().out
    assert "heldout T1" in out
    assert "alpha" not in out
    monkeypatch.setattr(leak, "added_lines", lambda *_: [("app/a.py", 1, "other words only here")])
    assert leak.main(["check"]) == 0


def test_scan_fails_a_folder_holding_a_question_and_names_only_the_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(leak, "load_fingerprints", _payload)
    (tmp_path / "summary.md").write_text("| legacy | run1 | 3 | 1 |\nT1 near_duplicate\n", "utf-8")
    (tmp_path / "private-results.tar.gz.age").write_bytes(bytes(range(256)) * 64)
    assert leak.main(["scan", str(tmp_path)]) == 0
    (tmp_path / "grading").mkdir()
    (tmp_path / "grading" / "grading.md").write_text(
        "**Question**: Alpha beta gamma delta?\n", "utf-8"
    )
    assert leak.main(["scan", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "grading/grading.md:1: heldout T1" in out and "gamma" not in out
    assert leak.main(["scan", str(tmp_path / "missing")]) == 2


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_added_lines_reads_real_diff_line_numbers(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    (tmp_path / "app").mkdir()
    source = tmp_path / "app" / "a.py"
    source.write_text("one\ntwo\n", encoding="utf-8")
    git("init")
    git("add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-m", "base")
    source.write_text("one\nnew line\ntwo\n", encoding="utf-8")
    assert leak.added_lines(tmp_path, "HEAD", False, "app") == [("app/a.py", 2, "new line")]
    git("add", ".")
    assert leak.added_lines(tmp_path, "HEAD", True, "app") == [("app/a.py", 2, "new line")]

    # T09: Markdown anywhere is read as well, but not the corpus, nor other files
    for name in ("NOTES.md", "docs/eval/run.md", "eval-data/src/ND-1.md", "docs/other.txt"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("written\n", encoding="utf-8")
    git("add", ".")
    found = {file for file, _, _ in leak.added_lines(tmp_path, "HEAD", True, *leak.CHECKED_PATHS)}
    assert found == {"app/a.py", "NOTES.md", "docs/eval/run.md"}


def test_overlap_fails_at_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    same = _payload(dev=[("D1", HELDOUT[0][1])])
    assert leak.max_overlap(same) == (1.0, "D1", "T1")
    monkeypatch.setattr(leak, "load_fingerprints", lambda: same)
    assert leak.main(["overlap"]) == 1
    apart = _payload()
    assert leak.max_overlap(apart)[0] == 0.0
    monkeypatch.setattr(leak, "load_fingerprints", lambda: apart)
    assert leak.main(["overlap"]) == 0


def test_committed_fingerprints_cover_both_sets_without_plain_text() -> None:
    payload = json.loads(leak.FINGERPRINTS.read_text(encoding="utf-8"))
    for name, count in leak.EXPECTED_COUNTS.items():
        items = payload["sources"][name]["items"]
        assert len(items) == count
        assert all(
            len(value) == 16 and set(value) <= set("0123456789abcdef")
            for hashes in items.values()
            for value in hashes
        )


def test_stale_held_out_v3_1_lock_fails(tmp_path: Path) -> None:
    payload = leak.build_payload(DEV, HELDOUT, "abc", heldout_v3_1=HELDOUT, lock_v3_1_sha256="v31")
    path, lock = _files(tmp_path, payload)
    lock_v31 = tmp_path / "lock_v31.json"
    lock_v31.write_text(json.dumps({"sha256": "other"}), encoding="utf-8")
    expected = {**EXPECTED, "heldout_v3_1": 1}
    with pytest.raises(QuestionSourceError, match="held-out v3.1"):
        leak.load_fingerprints(path, lock, expected, lock_v3_1=lock_v31)
    lock_v31.write_text(json.dumps({"sha256": "v31"}), encoding="utf-8")
    assert leak.load_fingerprints(path, lock, expected, lock_v3_1=lock_v31)


# --- the person who holds a held-out set checks it on their own machine --------------------------


@pytest.fixture
def workbook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from scripts.eval import heldout_v3

    rows = [
        ["ID", "Câu hỏi", "Nhóm"],
        ["VD-01", "một hai ba bốn năm sáu bảy tám", ""],  # an example row
        ["HO9-001", "Mot hai ba bon nam sau bay tam", ""],
        ["HO9-002", "không giống câu nào ở đây cả", ""],
    ]
    monkeypatch.setattr(heldout_v3, "read_sheet", lambda path, name: rows)
    monkeypatch.setattr(leak, "load_fingerprints", _payload)
    path = tmp_path / "heldout_v9.xlsx"
    path.write_bytes(b"")
    return path


def test_the_holder_of_a_held_out_set_gets_ids_and_a_file_without_text(
    workbook: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert leak.main(["heldout", str(workbook)]) == 1
    printed = capsys.readouterr().out
    kept, _, to_send = printed.partition("Send only the lines below")
    assert "2 questions" in kept and "HO9-001 dev D1 1.000" in kept
    assert "dev: largest overlap 1.000, repeated: D1" in to_send
    assert "heldout: largest overlap 0.000, repeated: none" in to_send
    assert "HO9" not in to_send  # which held-out question it is stays with the holder
    written = workbook.with_suffix(".fingerprints.json").read_text(encoding="utf-8")
    assert json.loads(written)["items"].keys() == {"HO9-001", "HO9-002"}
    for word in ("bon", "bốn", "khong", "không"):
        assert word not in printed and word not in written


def test_a_held_out_set_that_repeats_nothing_passes(
    workbook: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(leak, "load_fingerprints", lambda: _payload(dev=HELDOUT))
    assert leak.main(["heldout", str(workbook)]) == 0


def test_a_held_out_workbook_stays_outside_the_repository(
    workbook: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert leak.main(["heldout", str(tmp_path / "absent.xlsx")]) == 2
    monkeypatch.setattr(leak, "ROOT", tmp_path)
    assert leak.main(["heldout", str(workbook)]) == 2
    assert not workbook.with_suffix(".fingerprints.json").exists()


def test_a_workbook_without_its_questions_proves_nothing(
    workbook: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.eval import heldout_v3

    for rows in ([["ID", "Nhóm"], ["HO9-001", "A"]], [["ID", "Câu hỏi"], ["VD-01", "ví dụ"]]):
        monkeypatch.setattr(heldout_v3, "read_sheet", lambda path, name, rows=rows: rows)
        assert leak.main(["heldout", str(workbook)]) == 2
