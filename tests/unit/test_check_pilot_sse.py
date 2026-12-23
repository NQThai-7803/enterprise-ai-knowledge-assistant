"""deploy/pilot/check_pilot.py reads SSE events whole, with their id and data (DEC-050)."""

from types import SimpleNamespace

from deploy.pilot import check_pilot


def test_sse_events_yield_each_whole_event_with_its_id() -> None:
    lines = [
        "id: 1-0",
        "event: stream.started",
        'data: {"message_id":"m"}',
        "",
        "event: heartbeat",
        "data: {}",
        "",
        "id: 1-1",
        "event: message.completed",
        "data: {}",
        "",
        "event: cut",  # no blank line: the connection ended inside an event
    ]
    stream = SimpleNamespace(iter_lines=lambda: iter(lines))

    events = [event[:3] for event in check_pilot.sse_events(stream, 0.0)]

    assert events == [
        ("stream.started", "1-0", '{"message_id":"m"}'),
        ("heartbeat", None, "{}"),
        ("message.completed", "1-1", "{}"),
    ]


def test_latency_summary_gives_the_median_the_95th_nearest_rank_and_the_slowest() -> None:
    done = [(float(seconds), f"DEV3-{seconds:03d}") for seconds in (5, 1, 9, 3, 7, 2, 8, 4, 6, 10)]

    assert check_pilot.latency_summary(done) == "p50 5.5s, p95 10.0s, slowest DEV3-010 10.0s"
    assert check_pilot.latency_summary([]) == "no answer completed"
