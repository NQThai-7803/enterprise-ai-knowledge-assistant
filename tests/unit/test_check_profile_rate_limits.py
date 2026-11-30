"""FN-F1: deploy/demo/check_profile.py reports RATE_LIMIT_* settings that differ from the code
defaults (those of .env.example and production), as it does for RAG_* flags."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "deploy/demo/check_profile.py"
# The test image leaves deploy/ out; CI runs these from the checkout.
pytestmark = pytest.mark.skipif(not SCRIPT.is_file(), reason="deploy/ is not in this image")


def profile(tmp_path: Path, **env: str) -> dict:
    clean = {k: v for k, v in os.environ.items() if not k.startswith("RATE_LIMIT_")}
    run = subprocess.run(
        [sys.executable, str(SCRIPT)],
        env={**clean, "PYTHONPATH": str(ROOT), **env},
        cwd=tmp_path,  # no .env of a developer's checkout
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(run.stdout)


def test_defaults_report_no_rate_limit(tmp_path: Path) -> None:
    result = profile(tmp_path)

    assert result["rate_limit_differs"] == {}
    assert result["rate_limits"] >= 10  # every RATE_LIMIT_* setting is compared


def test_the_corpus_v2_overlays_login_limit_is_reported(tmp_path: Path) -> None:
    result = profile(tmp_path, RATE_LIMIT_LOGIN_REQUESTS="1000", RATE_LIMIT_UPLOAD_REQUESTS="1000")

    assert result["rate_limit_differs"] == {
        "RATE_LIMIT_LOGIN_REQUESTS": {"value": 1000, "default": 5},
        "RATE_LIMIT_UPLOAD_REQUESTS": {"value": 1000, "default": 10},
    }
