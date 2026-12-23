from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime
from pathlib import Path

from scripts.ops.pilot_report import (
    day_range,
    denied_requests,
    log_lines,
    mask_address,
    unusual_access,
)

ROOT = Path(__file__).resolve().parents[2]

UUID = "1b4e28ba-2fa1-11d2-883f-0016d3cca427"


def test_day_range_covers_whole_local_days() -> None:
    start, end = day_range(date(2026, 12, 17), date(2026, 12, 23), 7)

    assert start.astimezone(UTC) == datetime(2026, 12, 16, 17, tzinfo=UTC)
    assert end.astimezone(UTC) == datetime(2026, 12, 23, 17, tzinfo=UTC)


def test_denied_requests_count_per_route_in_range_and_keep_no_client_data() -> None:
    start, end = day_range(date(2026, 12, 17), date(2026, 12, 17), 7)
    access = '2026-12-17T{} INFO:     172.18.0.6:51234 - "{} {} HTTP/1.1" {}'
    lines = [
        access.format("03:00:00.123456789Z", "GET", f"/api/v1/documents/{UUID}?q=secret", "404"),
        access.format("03:00:01Z", "GET", f"/api/v1/documents/{UUID}", "404 Not Found"),
        access.format("04:00:00Z", "POST", f"/api/v1/chat/sessions/{UUID}/messages", "403"),
        access.format("05:00:00Z", "GET", "/api/v1/h%E1%BB%8Fi-l%C6%B0%C6%A1ng", "404"),
        access.format("05:00:00Z", "GET", "/api/v1/documents", "200 OK"),  # not denied
        access.format("17:00:00Z", "GET", "/api/v1/documents/1", "404"),  # the next local day
        "a line that is not an access log line 404",
    ]

    report = denied_requests(lines, start, end)

    assert report["404"] == {
        "total": 3,
        "by_route": {"GET /api/v1/documents/{id}": 2, "GET /api/v1/{x}": 1},
    }
    assert report["403"] == {
        "total": 1,
        "by_route": {"POST /api/v1/chat/sessions/{id}/messages": 1},
    }
    dumped = json.dumps(report)
    assert "172.18" not in dumped and "secret" not in dumped and UUID not in dumped


def test_addresses_keep_their_first_two_parts_only() -> None:
    assert mask_address("203.0.113.45") == "203.0.x.x"
    assert mask_address("2405:4803:c860:4320:a958:80d2:85fc:718a") == "2405:4803:x"
    assert mask_address("198.51.100.7, 100.99.80.112") == "198.51.x.x"  # the first, the client
    assert mask_address("") == "?" and mask_address("not-an-address") == "?"


def _nginx(time: str, path: str, *, auth: str = "none", ua: str = "curl/8", status: int = 200):
    return json.dumps(
        {"time": time, "client": "203.0.113.45", "peer": "192.168.16.1", "method": "GET",
         "path": path, "status": status, "auth": auth, "ua": ua, "bytes": 1, "seconds": 0.001}
    )  # fmt: skip


def test_unusual_access_counts_requests_without_a_token_and_hides_addresses() -> None:
    start, end = day_range(date(2026, 12, 17), date(2026, 12, 17), 7)
    lines = [
        _nginx("2026-12-17T03:00:00+00:00", "/wp-login.php", ua="scanner", status=200),
        _nginx("2026-12-17T03:00:01+00:00", f"/api/v1/documents/{UUID}", status=401),
        _nginx("2026-12-17T03:00:02+00:00", "/api/v1/documents", auth="bearer"),  # logged in
        _nginx("2026-12-17T18:00:00+00:00", "/robots.txt"),  # the next local day
        "not json",
    ]

    report = unusual_access(lines, start, end)

    assert report["requests"] == 2
    assert report["by_user_agent"] == {"scanner": 1, "curl/8": 1}
    assert report["by_route"] == {"GET /wp-login.php": 1, "GET /api/v1/documents/{id}": 1}
    assert report["by_status"] == {"200": 1, "401": 1}
    assert report["by_client_masked"] == {"203.0.x.x": 2}
    dumped = json.dumps(report)
    assert "113.45" not in dumped and UUID not in dumped


def test_the_api_file_log_is_read_with_its_rotated_days(tmp_path: Path) -> None:
    """deploy/pilot/api-logging.json writes lines pilot_report reads, in every rotated file."""
    config = json.loads((ROOT / "deploy/pilot/api-logging.json").read_text(encoding="utf-8"))
    file_format = config["formatters"]["file"]
    assert config["handlers"]["file"]["backupCount"] == 0  # nothing is deleted
    formatter = logging.Formatter(file_format["format"], file_format["datefmt"])
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
        ("172.18.0.6:51234", "GET", f"/api/v1/documents/{UUID}", "1.1", 404), None,
    )  # fmt: skip
    record.created = datetime(2026, 12, 17, 3, tzinfo=UTC).timestamp()
    record.msecs = 0
    line = formatter.format(record)
    # The container runs in UTC; the formatter writes the local time with a Z.
    line = line.replace(line.split(" ")[0], "2026-12-17T03:00:00.000Z")
    (tmp_path / "api.log.2026-12-17").write_text(line + "\n", encoding="utf-8")
    (tmp_path / "api.log").write_text(line + "\n", encoding="utf-8")
    (tmp_path / "frontend-2026-12-17.log").write_text("not an api line 404\n", encoding="utf-8")
    start, end = day_range(date(2026, 12, 17), date(2026, 12, 17), 7)

    report = denied_requests(log_lines(tmp_path, "api.log*"), start, end)

    assert report["404"] == {"total": 2, "by_route": {"GET /api/v1/documents/{id}": 2}}
