"""deploy/demo/samples: the documents of the demo scenes "not yet in force" and "ended"."""

from datetime import date
from pathlib import Path

import pymupdf
import pytest

from deploy.demo import build_sample

DEMO_DAY = date(2027, 1, 18)
SAMPLES = Path(build_sample.__file__).parent / "samples"


@pytest.mark.parametrize("file", build_sample.DOCUMENTS)
def test_the_sample_is_the_built_one_and_its_dates_are_in_its_text(file: str) -> None:
    document = build_sample.DOCUMENTS[file]
    with pymupdf.open(SAMPLES / file) as pdf:
        text = " ".join(" ".join(page.get_text() for page in pdf).split())
    lines = [line for page in document["pages"] for line in page if line]
    assert all(line in text for line in lines)
    days = [document["effective_from"], *filter(None, [document.get("effective_to")])]
    assert all(f"{date.fromisoformat(day):%d/%m/%Y}" in text for day in days)
    assert file.startswith(document["code"])


def test_on_the_demo_day_one_sample_has_not_started_and_the_other_has_ended() -> None:
    coming, ended = build_sample.DOCUMENTS.values()
    assert date.fromisoformat(coming["effective_from"]) > DEMO_DAY
    assert "effective_to" not in coming
    assert date.fromisoformat(ended["effective_to"]) < DEMO_DAY
