# Pilot: known limits (for the pilot report, 2026-12-17 to 23)

The pilot runs DEC-058's configuration: `qwen3.5-text:4b` with the four Việc 9 flags on. The limits below were known before the pilot started. The pilot report lists them so that a wrong answer or a refusal of one of these kinds is not read as a new finding. Item IDs and mechanisms only, never a question, gold or answer.

| ID | Known limit | What a pilot user may see | Evidence | Status in the pilot |
|---|---|---|---|---|
| L17 | **An invented number can pass.** In an answer of two parts, a number that no cited source gives passes when the other part is supported. A number repeated from the question is checked only against the bound in the sentence the claim rests on, not against a bound in another sentence of the source. | An answer that cites a document but has one number that is in no document. | Held-out v5 reported one such item (HO5-039, mechanism only). The invented tests in `tests/unit/test_invented_numbers_blocked.py` reproduce it. | Fix behind `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, **off in the pilot built before rental 4**; on by default in `main` since rental 4 (DEC-059). |
| E (L7, L10) | **Versions:** a question about a document with two versions is refused, including the part that is the same in both versions. | A no-answer. | v5 group E: 2 of 6 correct. | Phase B, first. |
| B (L9, L15) | **Several documents:** the answer uses one source, then says the other part "không có" (does not exist) in the documents. | A partial answer that wrongly says a part is missing. | v5 group B: 7 of 11 correct. | Phase B, second. |
| L16 | A percentage threshold is compared wrongly. | A wrong "yes"/"no" or a wrong band for a percentage. | v5 mechanism. | Phase B. |
| Table | Table columns are mixed up. | A value from the wrong column or row. | v5 mechanism; dev DEV3-077, 080, RH-002. | Phase B. |
| Yes/no, person | Lower accuracy on yes/no questions and on questions that ask who. | Refusals or a wrong yes/no. | v5: yes/no 6 of 11 correct, person 1 of 4. | Phase B, after E and B. |
| L14 | A value is left out when the question needs several. | An incomplete answer. | Dev DEV3-006, 040, 041, 053. | Phase B. |
| Unit guard | The answer unit guard reads number words without diacritics ("sau ngày" counts as a number of days). Claim validation still runs after it. | Rare: an answer without the number asked for is not retried. | Strict-xfail `test_answer_unit_guard_reads_number_words_with_diacritics`. | After v5, not yet fixed. |
| Latency | One answer at a time (`--concurrency=1`). The first answer after idle or after `up` is slower. | Warm p50 22 s and p95 46 s. About 30 s more after 30 minutes idle. Questions asked together wait in turn. | `docs/ops/pilot-latency.md`. | Unchanged. `pilot-open.ps1` warms up first. |
| Measurement | Held-out v5 ran once, on a rented RTX 5080, not on the pilot machine. Small groups have wide intervals. | n/a | `docs/eval/heldout-v5-report.md`, "Limits". | v5 is spent; the next measurement needs v6. |
| Session | After a "who" question, "Nó …" takes the whole question ("Ai là …") as its topic. A follow-up typed without diacritics after one with them keeps its words without diacritics. | An answer about the wrong thing, or a refusal. | Invented questions (`docs/design/session-context-analysis.md`). | Not fixed by DEC-063. |

## Seen in the smoke test, 2026-12-13: for analysis after the pilot

The owner's smoke test on the 10 pilot accounts: 10 of 10 logged in and got answers, 0 leaks. Four answers were wrong. They are **not fixed before the pilot** (owner, 2026-12-13): the same situations are in the pilot script, so pilot users may meet them. The smoke test's chat history was deleted, so there is no trace; after the pilot, ask them again on a dev stack, never on the pilot. Topic and account only, never a question or an answer.

| ID | Topic (document) | Accounts | What the user saw | Group for the analysis |
|---|---|---|---|---|
| SMK-1 | Support for buying ergonomic equipment (ND-HR-006, section 6.3) | p01, p02 | A no-answer. Not permissions (owner): p02 answered another question. | False refusal |
| SMK-2 | Support when a relative dies | p04 | A no-answer. | False refusal |
| SMK-3 | A gift from a customer | p02 | A no-answer. | False refusal |
| SMK-4 | Who approves sharing data | p06 | A general answer that names no approver. | Person (the row "Yes/no, person" above) |
