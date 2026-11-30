#!/bin/sh
# The SAST scan of TC-SEC-11 (OWASP Top 10 + secrets), as the testers run it, from the repo root:
#
#   sh scripts/test/semgrep.sh                 # text report
#   sh scripts/test/semgrep.sh --json > out    # any further semgrep option is passed on
#
# .semgrepignore applies (held-out data is never read). --timeout 60: Semgrep's default of 5 s
# per rule and file times out on app/services/grounded_answer_service.py (12k lines) in a full
# scan, so that file was silently not scanned; --timeout-threshold 0 keeps trying every rule.
# Known false positives carry a "nosemgrep: <rule>" comment with the reason on the line.
set -eu
exec docker run --rm -v "$(pwd):/src:ro" -w /src semgrep/semgrep \
  semgrep scan --config p/owasp-top-ten --config p/secrets --metrics=off \
  --timeout 60 --timeout-threshold 0 "$@"
