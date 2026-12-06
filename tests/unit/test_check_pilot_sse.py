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
