"""deploy/demo/samples: the document of the demo scene "not yet in force"."""

from datetime import date
from pathlib import Path

import pymupdf

from deploy.demo import build_sample

DEMO_DAY = date(2027, 1, 18)


def test_the_sample_is_the_built_one_and_is_not_in_force_on_the_demo_day() -> None:
    document = build_sample.DOCUMENT
    path = Path(build_sample.__file__).parent / "samples" / build_sample.FILE
    with pymupdf.open(path) as pdf:
        text = " ".join(" ".join(page.get_text() for page in pdf).split())
    lines = [line for page in document["pages"] for line in page if line]
    assert all(line in text for line in lines)
    starts = date.fromisoformat(document["effective_from"])
    assert starts > DEMO_DAY
    assert f"{starts:%d/%m/%Y}" in text
