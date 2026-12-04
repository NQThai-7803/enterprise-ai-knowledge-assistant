"""Pilot checks (DEC-048) for the 10 pilot accounts, through the stack's nginx.

Run in the backend image on the API container's network (deploy/pilot/pilot.ps1 check), with
the repository at /src, PILOT_P01_PASSWORD .. PILOT_P10_PASSWORD and UAT_ADMIN_PASSWORD (to
list every document) in the environment.
Prints ids, codes, statuses and times only, never a password, token or answer text.

1. Each account logs in, lists exactly the documents of its corpus v3 twin, and gets 403 or 404
   for the detail and preview of every other document.
2. --matrix <corpus v3 dev yaml> [ids]: each account asks each question (by id; the text stays
   in the private file). An answer citing a document the account cannot list fails the run.
3. The login limit: 6 wrong logins in a row for one unused address; the 6th must be 429.
usage: python deploy/pilot/check_pilot.py [--matrix <yaml> [DEV3-xxx ...]]
"""

from __future__ import annotations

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


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}".rstrip(), flush=True)


def client(email: str, password: str) -> httpx.Client:
    http = httpx.Client(base_url=BASE, headers=HOST, timeout=600, trust_env=False)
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


def check_matrix(clients, seen, codes: dict[str, str], set_path: Path, wanted: list[str]) -> None:
    import yaml

    items = {i["id"]: i for i in yaml.safe_load(set_path.read_text(encoding="utf-8"))["items"]}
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


def check_login_limit() -> None:
    codes = []
    with httpx.Client(base_url=BASE, headers=HOST, timeout=60, trust_env=False) as http:
        for _ in range(6):
            wrong = {"email": "limit.check@example.test", "password": "wrong-0"}
            codes.append(http.post("/api/v1/auth/login", json=wrong).status_code)
    check(
        "login limit 5 per 60 s", all(c != 429 for c in codes[:5]) and codes[5] == 429, str(codes)
    )


def main(argv: list[str]) -> int:
    v3.use_pilot_accounts()
    admin = client("admin.uat@example.test", os.environ["UAT_ADMIN_PASSWORD"])  # already open
    listed = admin.get("/api/v1/documents?page_size=100").json()["data"]
    admin.close()
    documents = [(d["document_code"], d["id"]) for d in listed]
    clients = {key: client(a["email"], v3._password(key)) for key, a in v3.ACCOUNTS.items()}
    seen = check_documents(clients, documents)
    if "--matrix" in argv:
        rest = argv[argv.index("--matrix") + 1 :]
        codes = {document_id: code for code, document_id in documents}
        check_matrix(clients, seen, codes, Path(rest[0]), rest[1:] or list(DEFAULT_IDS))
    check_login_limit()
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
