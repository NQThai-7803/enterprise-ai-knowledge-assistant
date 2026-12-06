"""Pilot checks (DEC-048) for the 10 pilot accounts, through the stack's nginx.

Run in the backend image on the API container's network (deploy/pilot/pilot.ps1 check), with
the repository at /src, PILOT_P01_PASSWORD .. PILOT_P10_PASSWORD, UAT_ADMIN_PASSWORD (admin.uat's
pilot password, to list every document) and DEMO_ADMIN/MANAGER/STAFF_PASSWORD in the environment.
Prints ids, codes, statuses and times only, never a password, token or answer text.

1. Each account logs in, lists exactly the documents of its corpus v3 twin, and gets 403 or 404
   for the detail and preview of every other document.
2. --matrix <corpus v3 dev yaml> [ids]: each account asks each question (by id; the text stays
   in the private file), one line before and one after each ("[3/50] p04 DEV3-011"). An answer
   citing a document the account cannot list, an error, or no answer within 300 s fails, by name.
   With --matrix, the first question also checks the stream, through --base too:
   - POST .../messages/stream?include_status=true read to its end: every event arrives on time
     (the API sends a heartbeat every 15 s while it works, so a gap of more than 30 s, the first
     event included, means something on the way held the events back), and it ends in
     message.completed without the connection being cut;
   - the background answer: a second stream is closed after `stream.started`, and
     GET /chat/messages/{id}/events with Last-Event-ID must go on after that event and end in
     message.completed.
3. The login limit: 6 wrong logins in a row for one unused address; the 6th must be 429, and a
   pilot account must still log in (the limit is per account: behind Funnel every client has one
   address).
4. nginx answers the host (no 444), and every cookie the stack sets is Secure on HTTPS (it sets
   none: the token stays in the browser's memory).
5. The UAT accounts (DEC-050): manager.uat and staff.uat are locked (their demo password gets 403
   USER_INACTIVE) and admin.uat no longer takes its demo password (401).
--base <url>: check through that URL (the Funnel one, https://eaka.<tailnet>.ts.net) instead of
the stack's own nginx.
--quick: the matrix asks 5 answers only, one per account of 5 roles (staff, manager, hr, legal,
  ceo), so a check through Funnel stays well under 15 minutes; the rest is the same.
--latency (with --matrix): only times 10 different questions through the stream (the first 10 of
  the file, or the ids given), each as the pilot twin of its account: p50, p95, the slowest.
--warmup: only two answers through the stream as admin.uat, about two listed documents, so the
  LLM and the chat worker's models are loaded (pilot-open.ps1 runs it before opening Funnel).
usage: python deploy/pilot/check_pilot.py [--base <url>] [--quick | --latency | --warmup]
           [--matrix <yaml> [DEV3-xxx ...]]
"""

from __future__ import annotations

import json
import math
import os
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.eval import bootstrap_corpus_v3 as v3  # noqa: E402

# The nginx of the stack, as a browser reaches it (server_name localhost).
BASE = "http://frontend:8080"
HOST = {"Host": "localhost"}
# One organization question, then one per restricted document (ND-COMP-001, ND-HR-010,
# ND-HR-007, ND-EXEC-001): most accounts must refuse those or answer without them.
DEFAULT_IDS = ("DEV3-011", "DEV3-047", "DEV3-049", "DEV3-051", "DEV3-053")
RESULTS: list[bool] = []
COOKIES: list[str] = []
TERMINAL = {"message.completed", "stream.error", "stream.cancelled"}
QUESTION_SECONDS = 300  # longer fails by name instead of waiting on in silence
EVENT_GAP_SECONDS = 30  # twice the API's heartbeat (LLM_STREAM_HEARTBEAT_SECONDS, 15)
QUICK_ACCOUNTS = ("p01", "p03", "p04", "p06", "p09")  # staff, manager, hr, legal, ceo
LATENCY_COUNT = 10


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}".rstrip(), flush=True)


def _record_cookies(response: httpx.Response) -> None:
    COOKIES.extend(response.headers.get_list("set-cookie"))


def new_client(timeout: float) -> httpx.Client:
    hooks = {"response": [_record_cookies]}
    return httpx.Client(
        base_url=BASE, headers=HOST, timeout=timeout, trust_env=False, event_hooks=hooks
    )


def client(email: str, password: str) -> httpx.Client:
    http = new_client(600)
    login = http.post("/api/v1/auth/login", json={"email": email, "password": password})
    login.raise_for_status()
    http.headers["Authorization"] = f"Bearer {login.json()['data']['access_token']}"
    return http


def check_documents(
    clients: dict[str, httpx.Client], documents: list[tuple[str, str]]
) -> dict[str, set[str]]:
    """documents: (code, id) of every document, both versions of a code included."""
    manifest = v3.load_manifest()
    seen = {}
    for key, http in clients.items():
        listed = {
            d["document_code"] for d in http.get("/api/v1/documents?page_size=100").json()["data"]
        }
        seen[key] = listed
        expected = v3.manifest_codes(manifest, key)
        twin = v3.ACCOUNTS[key]["twin"]
        check(
            f"{key} lists its twin's documents", listed == expected, f"twin={twin} n={len(listed)}"
        )
        refused = [
            http.get(f"/api/v1/documents/{document_id}{path}").status_code in (403, 404)
            for code, document_id in documents
            if code not in listed
            for path in ("", "/preview")
        ]
        check(f"{key} is refused the others", all(refused), f"{len(refused)} requests")
    return seen


def yaml_items(set_path: Path) -> dict[str, dict]:
    import yaml

    return {i["id"]: i for i in yaml.safe_load(set_path.read_text(encoding="utf-8"))["items"]}


def check_matrix(clients, seen, codes: dict[str, str], items: dict, pairs: list) -> None:
    """pairs: (account key, question id), in the order they are asked."""
    total = len(pairs)
    print(f"\nmatrix: {total} answers (grounding status, cited codes, seconds)", flush=True)
    for done, (key, item_id) in enumerate(pairs, 1):
        http = clients[key]
        label = f"[{done}/{total}] {key} {item_id}"
        print(f"      {label} ...", flush=True)
        sid = http.post("/api/v1/chat/sessions", json={"title": "pilot check"}).json()["data"]["id"]
        started = time.monotonic()
        question = {"content": items[item_id]["question"]}
        path = f"/api/v1/chat/sessions/{sid}/messages"
        try:
            reply = http.post(path, json=question, timeout=QUESTION_SECONDS)
        except httpx.TransportError as error:  # a timeout too: the answer may still run
            seconds = time.monotonic() - started
            check(label, False, f"{type(error).__name__} after {seconds:.0f}s")
            continue
        seconds = time.monotonic() - started
        data = reply.json()["data"] if reply.status_code < 400 else {}
        citations = (data.get("assistant_message") or {}).get("citations") or []
        cited = {codes.get(c.get("document_id"), "?") for c in citations}
        status = data.get("grounding_status", reply.status_code)
        # A leak (a cited document the account cannot list) fails the run.
        check(label, reply.status_code < 400 and cited <= seen[key],
              f"{status} {sorted(cited)} {seconds:.0f}s")  # fmt: skip
        http.delete(f"/api/v1/chat/sessions/{sid}")


def check_host() -> None:
    with new_client(60) as http:
        try:
            codes = [http.get(path).status_code for path in ("/health/live", "/")]
        except httpx.TransportError as error:  # 444 closes the connection without an answer
            codes = [type(error).__name__]
    check("nginx answers this host", codes == [200, 200], f"{BASE} {codes}")


def check_cookies() -> None:
    secure = all("secure" in cookie.lower().replace(" ", "").split(";") for cookie in COOKIES)
    https = BASE.startswith("https://")
    check("cookies", secure or not https, f"{len(COOKIES)} Set-Cookie, all Secure: {secure}")


def sse_events(stream: httpx.Response, started: float):
    """(event, id, data, seconds since started) of each whole SSE event, as it arrives."""
    fields: dict[str, str] = {}
    for line in stream.iter_lines():
        if line:
            name, _, value = line.partition(":")
            fields[name] = value.strip()
        elif "event" in fields:
            yield fields["event"], fields.get("id"), fields.get("data"), time.monotonic() - started
            fields = {}


def _stream_timeout() -> httpx.Timeout:
    # Heartbeats come every 15 s: a read that waits 60 s is a cut or stuck connection.
    return httpx.Timeout(QUESTION_SECONDS, read=60)


def stream_answer(http: httpx.Client, question: str) -> tuple[list[tuple[str, float]], str]:
    """(event, seconds) of one answer's whole stream with include_status, and a transport error."""
    sid = http.post("/api/v1/chat/sessions", json={"title": "pilot check"}).json()["data"]["id"]
    path = f"/api/v1/chat/sessions/{sid}/messages/stream"
    events: list[tuple[str, float]] = []
    error = ""
    started = time.monotonic()
    try:
        query = {"include_status": "true"}
        with http.stream(
            "POST", path, params=query, json={"content": question}, timeout=_stream_timeout()
        ) as stream:
            for event, _, _, seconds in sse_events(stream, started):
                events.append((event, seconds))
                if event in TERMINAL or seconds > QUESTION_SECONDS:
                    break
    except httpx.TransportError as failure:
        error = f", then {type(failure).__name__} after {time.monotonic() - started:.0f}s"
    http.delete(f"/api/v1/chat/sessions/{sid}")
    return events, error


def check_stream(http: httpx.Client, question: str) -> None:
    """The whole stream through this base URL, with the time of each event."""
    events, error = stream_answer(http, question)
    times = [seconds for _, seconds in events]
    gap = max((b - a for a, b in zip([0.0, *times], times, strict=False)), default=float("inf"))
    when = {event: seconds for event, seconds in reversed(events)}  # the first of each
    beats = sum(event == "heartbeat" for event, _ in events)
    first = f"stream.started at {when.get('stream.started', -1):.1f}s"
    check(
        f"stream events arrive as they happen (no gap over {EVENT_GAP_SECONDS} s)",
        gap <= EVENT_GAP_SECONDS,
        f"{first}, {beats} heartbeats, largest gap {gap:.1f}s",
    )
    last = events[-1] if events else ("no event", 0.0)
    check(
        "the stream ends in message.completed",
        last[0] == "message.completed" and not error,
        f"{len(events)} events, {last[0]} at {last[1]:.1f}s{error}",
    )


def check_background_stream(http: httpx.Client, question: str) -> None:
    """Close the stream after its first event, then resume it with Last-Event-ID."""
    sid = http.post("/api/v1/chat/sessions", json={"title": "pilot check"}).json()["data"]["id"]
    path = f"/api/v1/chat/sessions/{sid}/messages/stream"
    message_id = seen_id = None
    events: list[tuple[str, str | None, float]] = []
    error = ""
    try:
        with http.stream("POST", path, json={"content": question}, timeout=_stream_timeout()) as s:
            for _, event_id, data, _ in sse_events(s, time.monotonic()):
                message_id, seen_id = json.loads(data or "{}").get("message_id"), event_id
                break  # the stream closes here; the answer goes on in the chat worker
    except httpx.TransportError as failure:
        error = f", the first stream: {type(failure).__name__}"
    if message_id and seen_id:
        resume = {"Last-Event-ID": seen_id}
        try:
            with http.stream(
                "GET",
                f"/api/v1/chat/messages/{message_id}/events",
                headers=resume,
                timeout=_stream_timeout(),
            ) as stream:
                for event, event_id, _, seconds in sse_events(stream, time.monotonic()):
                    events.append((event, event_id, seconds))
                    if event in TERMINAL or seconds > QUESTION_SECONDS:
                        break
        except httpx.TransportError as failure:
            error = f", then {type(failure).__name__}"
    http.delete(f"/api/v1/chat/sessions/{sid}")
    last = events[-1] if events else ("no event", None, 0.0)
    replayed = any(event_id == seen_id for _, event_id, _ in events)
    check(
        "the answer goes on after its stream closes; Last-Event-ID resumes after the event read",
        last[0] == "message.completed" and not replayed and not error,
        f"{len(events)} events resumed after {seen_id}, replayed: {replayed}, "
        f"{last[0]} at {last[2]:.1f}s{error}",
    )


def latency_summary(done: list[tuple[float, str]]) -> str:
    """p50, p95 (nearest rank) and the slowest of (seconds, question id)."""
    if not done:
        return "no answer completed"
    times = sorted(seconds for seconds, _ in done)
    p95 = times[math.ceil(0.95 * len(times)) - 1]
    slowest = max(done)
    return (
        f"p50 {statistics.median(times):.1f}s, p95 {p95:.1f}s, "
        f"slowest {slowest[1]} {slowest[0]:.1f}s"
    )


def latency(clients: dict[str, httpx.Client], items: dict, ids: list[str]) -> None:
    """Different questions through the stream, each as the pilot twin of its account."""
    twin_key = {account["twin"]: key for key, account in v3.ACCOUNTS.items()}
    ids = ids or list(items)[:LATENCY_COUNT]
    print(f"\nlatency: {len(ids)} questions through the stream", flush=True)
    done: list[tuple[float, str]] = []
    for n, item_id in enumerate(ids, 1):
        key = twin_key[items[item_id]["account"]]
        events, error = stream_answer(clients[key], items[item_id]["question"])
        last, seconds = events[-1] if events else ("no event", 0.0)
        print(
            f"      [{n}/{len(ids)}] {key} {item_id}: {last} at {seconds:.1f}s{error}", flush=True
        )
        if last == "message.completed" and not error:
            done.append((seconds, item_id))
    detail = latency_summary(done)
    check(f"latency: {len(ids)} answers completed", len(done) == len(ids), detail)


def warmup(admin: httpx.Client, listed: list[dict]) -> None:
    """Two answers about two listed documents load the LLM and the chat worker's models."""
    codes = list(dict.fromkeys(d["document_code"] for d in listed))[:2]
    titles = {d["document_code"]: d["title"] for d in listed}
    for code in codes:
        question = f'Tài liệu "{titles[code]}" quy định những nội dung chính nào?'
        events, error = stream_answer(admin, question)
        last, seconds = events[-1] if events else ("no event", 0.0)
        check(f"warmup {code}", last == "message.completed" and not error,
              f"{last} at {seconds:.1f}s{error}")  # fmt: skip


def check_login_limit(account: tuple[str, str]) -> None:
    codes = []
    with new_client(60) as http:
        for _ in range(6):
            wrong = {"email": "limit.check@example.test", "password": "wrong-0"}
            codes.append(http.post("/api/v1/auth/login", json=wrong).status_code)
        email, password = account
        other = http.post("/api/v1/auth/login", json={"email": email, "password": password})
    check(
        "login limit 5 per 60 s per account",
        all(c != 429 for c in codes[:5]) and codes[5] == 429 and other.status_code == 200,
        f"{codes}, then another account: {other.status_code}",
    )


def check_uat_accounts() -> None:
    expected = {"manager": 403, "staff": 403, "admin": 401}
    with new_client(60) as http:
        codes = {
            role: http.post(
                "/api/v1/auth/login",
                json={
                    "email": f"{role}.uat@example.test",
                    "password": os.environ[f"DEMO_{role.upper()}_PASSWORD"],
                },
            ).status_code
            for role in expected
        }
    check(
        "manager.uat, staff.uat locked; admin.uat not on its demo password",
        codes == expected,
        str(codes),
    )


def main(argv: list[str]) -> int:
    global BASE, HOST
    modes = {mode for mode in ("--quick", "--latency", "--warmup") if mode in argv}
    argv = [arg for arg in argv if arg not in modes]
    if "--base" in argv:
        at = argv.index("--base")
        BASE, HOST = argv[at + 1].rstrip("/"), {}
        argv = argv[:at] + argv[at + 2 :]
    v3.use_pilot_accounts()
    check_host()
    admin = client("admin.uat@example.test", os.environ["UAT_ADMIN_PASSWORD"])  # already open
    listed = admin.get("/api/v1/documents?page_size=100").json()["data"]
    if "--warmup" in modes:
        warmup(admin, listed)
    admin.close()
    rest = argv[argv.index("--matrix") + 1 :] if "--matrix" in argv else []
    if "--warmup" not in modes:
        clients = {key: client(a["email"], v3._password(key)) for key, a in v3.ACCOUNTS.items()}
        if "--latency" in modes:
            latency(clients, yaml_items(Path(rest[0])), rest[1:])
        else:
            check_all(clients, listed, rest, quick="--quick" in modes)
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


def check_all(clients: dict[str, httpx.Client], listed: list[dict], rest: list[str], quick: bool):
    """Permissions, the matrix and the stream (with --matrix), the login limit, UAT, cookies."""
    documents = [(d["document_code"], d["id"]) for d in listed]
    seen = check_documents(clients, documents)
    if rest:
        codes = {document_id: code for code, document_id in documents}
        wanted = rest[1:] or list(DEFAULT_IDS)
        items = yaml_items(Path(rest[0]))
        if quick:
            pairs = list(zip(QUICK_ACCOUNTS, wanted, strict=False))
        else:
            pairs = [(key, item_id) for item_id in wanted for key in clients]
        check_matrix(clients, seen, codes, items, pairs)
        first_client, question = next(iter(clients.values())), items[wanted[0]]["question"]
        check_stream(first_client, question)
        check_background_stream(first_client, question)
    first = next(iter(v3.ACCOUNTS))
    check_login_limit((v3.ACCOUNTS[first]["email"], v3._password(first)))
    check_uat_accounts()
    check_cookies()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
