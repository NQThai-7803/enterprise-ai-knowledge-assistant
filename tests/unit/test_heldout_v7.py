"""scripts/eval/heldout_v7.py and its overlay (docs/ops/heldout-v7.md): nothing of a question,
an answer or a password leaves the memory of the run's own stack."""

import io
import json
import tarfile
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from scripts.eval import corpus_v3_dev
from scripts.eval import heldout_v7 as v7

ROOT = Path(__file__).resolve().parents[2]
LOCK = {"image_id": "sha256:demo", "settings": {"RAG_ANSWER_MODE": "simple"}}


def _container(service: str, **host: object) -> dict:
    return {
        "Image": "sha256:demo",
        "Config": {
            "Labels": {"com.docker.compose.service": service},
            "Env": ["RAG_ANSWER_MODE=simple", "SECRET_KEY=s3cret"],
        },
        "HostConfig": {
            "LogConfig": {"Type": "none"},
            "Memory": 512,
            "MemorySwap": 512,
            "PortBindings": {},
            **host,
        },
        "Mounts": [
            {"Type": "volume", "Name": "eaka-heldout7_private", "RW": True},
            {"Type": "volume", "Name": "eaka-pilot_model_cache", "RW": False},
            {"Type": "bind", "Source": "/src", "RW": False},
            {"Type": "tmpfs", "Destination": "/data", "RW": True},
        ],
    }


def _stack() -> list[dict]:
    volume = {
        "Name": "eaka-heldout7_private",
        "Driver": "local",
        "Options": {"type": "tmpfs", "device": "tmpfs", "o": "size=64m,noswap"},
    }
    return [_container("api"), _container("vault"), volume]


def test_a_stack_in_memory_with_the_settings_of_the_lock_has_no_problem() -> None:
    assert v7.problems(_stack(), LOCK) == []


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda s: s[0]["HostConfig"].update(LogConfig={"Type": "json-file"}), "log driver"),
        (lambda s: s[0]["HostConfig"].update(MemorySwap=1024), "swap"),
        (lambda s: s[0]["HostConfig"].update(Memory=0, MemorySwap=0), "swap"),
        (lambda s: s[0]["HostConfig"].update(PortBindings={"8000/tcp": [{}]}), "port"),
        (lambda s: s[0]["Mounts"][1].update(RW=True), "eaka-pilot_model_cache"),
        (lambda s: s[0]["Mounts"][2].update(RW=True), "/src"),
        (lambda s: s[2].update(Options=None), "eaka-heldout7_private"),
        (lambda s: s[2]["Options"].update(o="size=64m"), "eaka-heldout7_private"),
        (lambda s: s[0].update(Image="sha256:other"), "image"),
        (lambda s: s[0]["Config"].update(Env=["RAG_ANSWER_MODE=legacy"]), "RAG_ANSWER_MODE"),
        (lambda s: s[0]["Config"]["Env"].append("RAG_NEW_ENABLED=true"), "RAG_NEW_ENABLED"),
        (lambda s: s.pop(0), "api"),
    ],
)
def test_each_way_out_of_memory_or_off_the_lock_is_named(change, said: str) -> None:
    stack = deepcopy(_stack())
    change(stack)
    found = v7.problems(stack, LOCK)
    assert found and said in " ".join(found)
    assert "s3cret" not in " ".join(found)


def test_the_settings_of_a_lock_hold_what_changes_an_answer_and_no_secret() -> None:
    env = [
        "RAG_ANSWER_MODE=simple",
        "LLM_MAX_OUTPUT_TOKENS=512",
        "KEYWORD_MIN_RANK=0.1",
        "LLM_OPENAI_API_KEY=k",
        "LLM_OLLAMA_BASE_URL=http://x",
        "SECRET_KEY=s",
        "POSTGRES_PASSWORD=p",
        "EVAL_AS_OF_DATE=2026-12-15",
    ]
    assert v7.settings(env) == {
        "KEYWORD_MIN_RANK": "0.1",
        "LLM_MAX_OUTPUT_TOKENS": "512",
        "RAG_ANSWER_MODE": "simple",
    }


def test_an_error_shows_its_type_and_the_item_ids_and_keeps_its_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "env.json").write_text('{"V3_STAFF_PASSWORD": "pw"}', encoding="utf-8")
    monkeypatch.setenv("V3_STAFF_PASSWORD", "")

    def fail(argv: list[str]) -> int:
        raise ValueError("HO7-002: the hidden question")

    monkeypatch.setattr(corpus_v3_dev, "main", fail)
    assert v7.call(["run"], tmp_path) == 1
    shown = "".join(capsys.readouterr())
    assert "ValueError" in shown and "HO7-002" in shown
    assert "hidden" not in shown
    assert "the hidden question" in (tmp_path / "errors.txt").read_text(encoding="utf-8")


def test_the_exit_code_of_a_stopped_run_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "env.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(corpus_v3_dev, "main", lambda argv: corpus_v3_dev.INFRA_EXIT)
    assert v7.call(["run"], tmp_path) == corpus_v3_dev.INFRA_EXIT


def test_the_made_up_workbook_passes_the_real_import(tmp_path: Path) -> None:
    book, out = tmp_path / "book.xlsx", tmp_path / "set.yaml"
    word = v7.fake_workbook(book)
    assert corpus_v3_dev.main(["import", str(book), str(out), "--id-prefix", "HO7-", "--count",
                               str(len(v7.FAKE_ITEMS))]) == 0  # fmt: skip
    items = corpus_v3_dev.load_set(out)
    assert {item["as_of"] for item in items} == {"2026-12-15", "2027-01-15"}
    assert len(word) >= 12 and all(word in item["question"] for item in items)
    assert v7.fake_workbook(tmp_path / "again.xlsx") != word


def test_a_wrong_date_passes_the_import_and_is_stopped_by_dates_every_time(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    book, out = tmp_path / "book.xlsx", tmp_path / "set.yaml"
    assert v7.main(["fake", str(book), "--wrong-date"]) == 0
    word = capsys.readouterr().out.strip()
    assert corpus_v3_dev.main(["import", str(book), str(out), "--id-prefix", "HO7-", "--count",
                               str(len(v7.FAKE_ITEMS))]) == 0  # fmt: skip
    capsys.readouterr()
    for _ in range(2):
        assert v7.main(["dates", str(out)]) == 1
        shown = "".join(capsys.readouterr())
        assert "HO7-003" in shown and "HO7-001" not in shown and word not in shown


def _run_block() -> str:
    script = (ROOT / "scripts/eval/heldout_v7.ps1").read_text(encoding="ascii")
    return script[script.index("\n    'run' {") : script.index("\n    'seal' {")]


@pytest.mark.parametrize(
    "check", ["-ne $lockData.sha256", "'dates', $Set", "Assert-Stack", "Assert-Ollama $lockData"]
)
def test_a_check_before_the_first_question_is_made_by_every_run(check: str) -> None:
    """Not only by the run that imports the workbook: `run` is also the command that goes on."""
    before = _run_block().split("Start-MemoryLog")[0]
    lines = [line for line in before.splitlines() if check in line]
    assert len(lines) == 1
    assert len(lines[0]) - len(lines[0].lstrip()) == 8  # the block's own level, inside no `if`


def test_run_refuses_a_stack_whose_prepare_did_not_finish() -> None:
    """`prepare` alone compares the text chunks and the access matrix with what is expected."""
    script = (ROOT / "scripts/eval/heldout_v7.ps1").read_text(encoding="ascii")
    prepare = script[script.index("\n    'prepare' {") : script.index("\n    'run' {")]
    marked = prepare.index("touch /private/prepared")
    assert marked > max(prepare.index(check) for check in ("bootstrap_corpus_v3", "$want", "-Gpu"))
    assert "Test-Private 'prepared'" in _run_block().split("$import")[0]


def test_wipe_trusts_only_a_sealed_file_that_was_checked() -> None:
    """A sealed file that is cut short must not open the way to `wipe`."""
    script = (ROOT / "scripts/eval/heldout_v7.ps1").read_text(encoding="ascii")
    seal = script[script.index("\n    'seal' {") : script.index("\n    'wipe' {")]
    assert '-o `"$Sealed`"' not in seal
    assert seal.index("-le $size") < seal.index("Move-Item")


def test_the_sealed_results_hold_no_password_and_not_the_workbook(tmp_path: Path) -> None:
    for name in ("env.json", v7.BOOK, "heldout_v7.yaml", "graded.json", "errors.txt"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    with tarfile.open(fileobj=io.BytesIO(v7.pack(tmp_path).read_bytes())) as tar:
        names = {Path(name).name for name in tar.getnames()}
    assert names == {"heldout_v7.yaml", "graded.json", "errors.txt"}


class _Loader(yaml.SafeLoader):
    """Compose's !override and !reset tags, read as the plain value they carry."""


def _plain(loader: yaml.SafeLoader, _suffix: str, node: yaml.Node) -> object:
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node, deep=True)
    return loader.construct_sequence(node, deep=True)


_Loader.add_multi_constructor("!", _plain)


def _services(path: str) -> dict[str, dict]:
    return yaml.load((ROOT / path).read_text(encoding="utf-8"), _Loader)["services"]


def test_every_service_that_can_start_is_sealed_by_the_overlay() -> None:
    overlay = _services("scripts/eval/compose.heldout-v7.yaml")
    base = {**_services("compose.yaml"), **_services("compose.uat-corpus-v2.yaml")}
    can_start = {name for name, service in base.items() if not service.get("profiles")}
    assert can_start <= set(overlay)
    for name, service in overlay.items():
        assert service["logging"] == {"driver": "none"}, name
        assert service["memswap_limit"] == service["mem_limit"], name
        assert service["restart"] == "no", name
        assert not service.get("ports"), name


def test_the_volumes_of_the_overlay_are_in_memory_and_cannot_be_swapped() -> None:
    overlay = yaml.load(
        (ROOT / "scripts/eval/compose.heldout-v7.yaml").read_text(encoding="utf-8"), _Loader
    )
    own = {name: v for name, v in overlay["volumes"].items() if not v.get("external")}
    assert set(own) == {"private", "uploads_data"}
    for volume in own.values():
        assert volume["driver_opts"]["type"] == "tmpfs"
        assert "noswap" in volume["driver_opts"]["o"]


def test_the_script_is_ascii_so_windows_powershell_reads_it_right() -> None:
    (ROOT / "scripts/eval/heldout_v7.ps1").read_bytes().decode("ascii")


def test_a_lock_is_made_from_the_demo_api_without_a_secret() -> None:
    api = _container("api")
    api["Config"]["Image"] = "eaka-backend:demo-abc1234"
    lock = v7.make_lock(
        api, sha256="a" * 64, items=60, recipient="age1x", model_digest="d", chunks="99 f00"
    )
    assert lock["image_id"] == "sha256:demo" and lock["image"] == "eaka-backend:demo-abc1234"
    assert lock["settings"] == {"RAG_ANSWER_MODE": "simple"}
    assert "s3cret" not in json.dumps(lock)
