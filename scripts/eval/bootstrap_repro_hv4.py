"""Load the repro_hv4_dev documents (eval-data/repro-hv4, built by build_repro_hv4.py) through
the normal API as the UAT admin, on a stack of their own, all ACTIVE and ORGANIZATION-wide as
the testers' steps upload them (the draft too: HV4-F1).

    docker run --rm --network container:<project>-api-1 -v <repo>:/src:ro -e UAT_ADMIN_PASSWORD \
      --entrypoint python <backend image> /src/scripts/eval/bootstrap_repro_hv4.py

Checks every file against SHA256SUMS, uploads each document once (keyed by code and version),
waits for READY, and refuses a stack that holds any other document.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval.bootstrap_corpus_v3 import BASE, _wait_ready  # noqa: E402

CORPUS = ROOT / "eval-data" / "repro-hv4"


def main() -> int:
    from scripts.eval import run_rbac_dev as rbac

    for line in (CORPUS / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        if hashlib.sha256((CORPUS / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match SHA256SUMS")
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))["documents"]
    admin = rbac._Admin(BASE, os.environ["UAT_ADMIN_PASSWORD"])
    present = {
        (d.get("document_code"), d.get("document_version")): d["id"]
        for d in admin.get("/api/v1/documents?page_size=100")
    }
    wanted = {(doc["code"], doc["version"]) for doc in manifest}
    if set(present) - wanted:
        raise SystemExit(f"this stack holds other documents: {sorted(set(present) - wanted)}")
    for doc in manifest:
        key = (doc["code"], doc["version"])
        if key not in present:
            with (CORPUS / doc["file"]).open("rb") as handle:
                present[key] = admin.post(
                    "/api/v1/documents/upload",
                    data={
                        "title": doc["title"],
                        "description": "repro_hv4_dev, self-made from the testers' steps",
                        "access_scope": doc["visibility"],
                        "document_code": doc["code"],
                        "document_version": doc["version"],
                        "lifecycle_status": doc["lifecycle_status"],
                        "effective_from": doc["effective_from"],
                    },
                    files={"file": (doc["file"], handle, "application/pdf")},
                )["id"]
        _wait_ready(admin, present[key], doc["code"])
        print(f"{doc['code']} {doc['version']}: READY", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
