"""Pilot checks (DEC-048) for the 10 pilot accounts, through the stack's nginx.

Run in the backend image on the API container's network (deploy/pilot/pilot.ps1 check), with
the repository at /src, PILOT_P01_PASSWORD .. PILOT_P10_PASSWORD, UAT_ADMIN_PASSWORD (admin.uat's
pilot password, to list every document) and DEMO_ADMIN/MANAGER/STAFF_PASSWORD in the environment.
Prints ids, codes, statuses and times only, never a password, token or answer text.

1. Each account logs in, lists exactly the documents of its corpus v3 twin, and gets 403 or 404
   for the detail and preview of every other document.
2. --matrix <corpus v3 dev yaml> [ids]: each account asks each question (by id; the text stays
   in the private file). An answer citing a document the account cannot list fails the run.
   With --matrix, the first question also checks the background answer: its stream is closed
   after `stream.started`, and GET /chat/messages/{id}/events must still end in message.completed.
3. The login limit: 6 wrong logins in a row for one unused address; the 6th must be 429, and a
   pilot account must still log in (the limit is per account: behind Funnel every client has one
   address).
4. nginx answers the host (no 444), and every cookie the stack sets is Secure on HTTPS (it sets
   none: the token stays in the browser's memory).
5. The UAT accounts (DEC-050): manager.uat and staff.uat are locked (their demo password gets 403
   USER_INACTIVE) and admin.uat no longer takes its demo password (401).
--base <url>: check through that URL (the Funnel one, https://eaka.<tailnet>.ts.net) instead of
the stack's own nginx.
usage: python deploy/pilot/check_pilot.py [--base <url>] [--matrix <yaml> [DEV3-xxx ...]]
"""

from __future__ import annotations

import json
import os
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


def check_matrix(clients, seen, codes: dict[str, str], set_path: Path, wanted: list[str]) -> None:
    items = yaml_items(set_path)
    print("\nquestion x account (grounding status, cited codes, seconds):")
    for item_id in wanted:
        row = []
        for key, http in clients.items():
            session = http.post("/api/v1/chat/sessions", json={"title": "pilot check"}).json()
            sid = session["data"]["id"]
            started = time.monotonic()
            question = {"content": items[item_id]["question"]}
            reply = http.post(f"/api/v1/chat/sessions/{sid}/messages", json=question)
            seconds = time.monotonic() - started
            data = reply.json()["data"] if reply.status_code < 400 else {}
            citations = (data.get("assistant_message") or {}).get("citations") or []
            cited = {codes.get(c.get("document_id"), "?") for c in citations}
            RESULTS.append(reply.status_code < 400 and cited <= seen[key])  # a leak fails the run
            status = data.get("grounding_status", reply.status_code)
            row.append(f"{key}={status}{sorted(cited)} {seconds:.0f}s")
            http.delete(f"/api/v1/chat/sessions/{sid}")
        print(f"  {item_id:<8} " + " | ".join(row), flush=True)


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


def check_background_stream(http: httpx.Client, question: str) -> None:
    sid = http.post("/api/v1/chat/sessions", json={"title": "pilot check"}).json()["data"]["id"]
    message_id = None
    path = f"/api/v1/chat/sessions/{sid}/messages/stream"
    with http.stream("POST", path, json={"content": question}) as stream:
        for line in stream.iter_lines():
            if line.startswith("data:") and "message_id" in line:
                message_id = json.loads(line[5:])["message_id"]
                break  # the stream closes here; the answer goes on in the chat worker
    events: list[tuple[str, float]] = []
    started = time.monotonic()
    if message_id:
        with http.stream("GET", f"/api/v1/chat/messages/{message_id}/events") as stream:
            for line in stream.iter_lines():
                if line.startswith("event:"):
                    events.append((line[6:].strip(), time.monotonic() - started))
                    if events[-1][0] in TERMINAL:
                        break
    http.delete(f"/api/v1/chat/sessions/{sid}")
    last = events[-1] if events else ("none", 0.0)
    detail = f"{len(events)} events resumed, first after {events[0][1] if events else 0:.1f}s"
    check(
        "the answer goes on after its stream closes",
        last[0] == "message.completed",
        f"{detail}, {last[0]} after {last[1]:.1f}s",
    )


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
    if "--base" in argv:
        at = argv.index("--base")
        BASE, HOST = argv[at + 1].rstrip("/"), {}
        argv = argv[:at] + argv[at + 2 :]
    v3.use_pilot_accounts()
    check_host()
    admin = client("admin.uat@example.test", os.environ["UAT_ADMIN_PASSWORD"])  # already open
    listed = admin.get("/api/v1/documents?page_size=100").json()["data"]
    admin.close()
    documents = [(d["document_code"], d["id"]) for d in listed]
    clients = {key: client(a["email"], v3._password(key)) for key, a in v3.ACCOUNTS.items()}
    seen = check_documents(clients, documents)
    if "--matrix" in argv:
        rest = argv[argv.index("--matrix") + 1 :]
        codes = {document_id: code for code, document_id in documents}
        wanted = rest[1:] or list(DEFAULT_IDS)
        check_matrix(clients, seen, codes, Path(rest[0]), wanted)
        items = yaml_items(Path(rest[0]))
        check_background_stream(next(iter(clients.values())), items[wanted[0]]["question"])
    first = next(iter(v3.ACCOUNTS))
    check_login_limit((v3.ACCOUNTS[first]["email"], v3._password(first)))
    check_uat_accounts()
    check_cookies()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
