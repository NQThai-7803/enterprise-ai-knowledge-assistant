from __future__ import annotations

import json
from datetime import UTC, date, datetime

from scripts.ops.pilot_report import day_range, denied_requests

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
