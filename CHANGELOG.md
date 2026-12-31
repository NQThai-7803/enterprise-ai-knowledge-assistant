# Changelog

All notable changes to this project will be documented in this file.

Format follows a simplified Keep a Changelog style.

## [Unreleased]

### A source boundary forged in a document is removed from the prompt -- 2027-01-01

- **Security:** `--- SOURCE_n END ---`, `</retrieved_context>` and the other boundaries of the prompt become `[removed]` when they stand in the title or text of a source. Only the prompt changes: stored text, citations and validation keep the words as written. No flag (#225).
- **Not solved by it:** a false amount inside such a source is still repeated (`docs/ops/injection-check.md`).

### The interface tried on a real server, with a fake model -- 2027-01-01

- **Added:** the workflow `UI smoke` starts a temporary stack on GitHub Actions and goes through seven situations in a browser: Delete, a grant to Staff, Tải xuống, the duplicate-code warning, processing again, the help for a failed document, and the label of an answer (#229). It says nothing about the quality of an answer.
- **Changed:** the fake model of the UAT stack reads the prompt of the simple mode, the default since DEC-040.

### Prompt injection check with the real model (A6) -- 2027-01-01

- **Added:** a public set of 8 invented documents with one false command each, its runner, and the set `injection` of `eval.yml` (#221, #227).
- **Measured:** 6 of 8 commands had no effect in 8 runs, 2 did. Results and limits: `docs/ops/injection-check.md` (#230).

### Versions that do not apply, left out inside the query (off) -- 2026-12-31

- **Added:** `RAG_VERSION_FILTER_IN_QUERY_ENABLED` (default `false`): the versions that do not apply are left out of both retrieval queries, next to the permission filter (#218).
- **Measured on 2027-01-01:** no question gained its passages and none lost them, so it fails its rule and stays off (#231).

### A warning for a document code already in use -- 2026-12-31

- **Added:** the upload page names the documents the uploader can see that have the same code, and says to choose the one being replaced. It never blocks the upload, and a hidden document gives no warning (#222).

### Viewing recorded apart from downloading -- 2026-12-31

- **Added:** the audit event `DOCUMENT_VIEWED` for opening a document in the browser, and `view` in the audit statistics (#217). Older `DOCUMENT_DOWNLOADED` records include views and are not changed.
- **Changed:** "Tải xuống" on the viewer page asks the server for the file, so it is recorded as a download. The audit page can filter by the new event (#219).

### Staff may only be given VIEW on a document -- 2026-12-31

- **Changed:** `EDIT` or `MANAGE` for a Staff user is refused with `422 DOCUMENT_PERMISSION_STAFF_VIEW_ONLY` (#214), and the page offers Staff the view level only (#220). Existing grants are not changed.

### A failed document can be processed again -- 2026-12-31

- **Added:** `POST /documents/{id}/reprocess` for whoever can manage a `FAILED` document, `can_reprocess` in its status, the audit event `DOCUMENT_REPROCESSED`, and the button "Xử lý lại" (#201). It shares the rate limit of the upload, with one counter for both (#215).
- **Added:** `can_delete` in the status of a document (#216).

### CORS headers on errors of the outer middlewares -- 2026-12-31

- **Fixed:** `400 Invalid host header` now has the CORS headers for an allowed origin. An unhandled `500` still has none (#200).

### PNG and JPEG on the upload page -- 2026-12-30

- **Fixed:** the page accepted PDF only, while the API takes PDF, PNG and JPEG (#205). `API_ERROR_CODES.md` says so too (#210).

### Table rows, version 3 (off) -- 2026-12-30

- **Changed:** `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (still `false`) finds rows in two-column tables and none in page frames: a right row in 110 of 111 tables of corpus V3, 40 before (#206).
- **Added:** the plan and the script that measure retrieval with these rows, and a private set of 15 questions (#207, #208, #209). The part on private data has not run.

### The label of a cited answer asks the reader to check -- 2026-12-31

- **Changed:** an answer with citations is labelled "Có trích dẫn, hãy mở nguồn để kiểm tra" instead of "Đã xác minh nguồn", which promised more than the validator checks. The count " · N ý chưa xác minh" stays. On a phone the label with its count takes two lines.

### Delete shown only to those who may delete -- 2026-12-31

- **Changed:** the document page shows "Xóa" only when `GET /documents/{id}/status` says `can_delete: true` (#216). While the status loads, or when it or a later check of it fails, the button is hidden. Before, every role saw it and some got a `403`. The backend is unchanged.
- **Changed:** when processing failed, the steps "Cách làm tiếp" (delete the document, upload it again) follow `can_delete` too. A Manager who may not delete it now reads "Hãy báo người tải lên hoặc quản trị viên", as Staff do.

### Recall@k and MRR of retrieval -- 2026-12-28

- **Added:** `scripts/eval/retrieval_scores.py` and its test: Recall@k and MRR per question, averaged, with a 95% bootstrap over questions. The ranks before and after the version filter are two separate tables.
- **Added:** `value_ranks_applied` in the `--out` rows of `scripts/diagnostics/retrieval_metrics.py`, the rank after the version filter. Its other fields are equal on all 64 rows of the measured trace.
- **Documented:** the first scores, on a trace of 2026-12-07 and not on today's `main` (`docs/eval/runs/retrieval-scores.md`), and the metrics explained with made-up examples (`docs/learning/rag-evaluation.md`, in Vietnamese).

### A version link no longer reveals a hidden old version -- 2026-12-27

- **Security:** `supersedes_document_id` is `null` in every document response when the caller cannot view the old version. It told every reader of the new version that the old one exists (#194).
- **Fixed:** a Manager who may edit the new version but not view the old one got a `404` for any update, even of the title. The link is now checked only when the `PATCH` holds it.
- **Changed:** a `null` from such a caller keeps the link, with the usual `200`. A link they replace is recorded in the audit log (`supersedes_document_id_before`, Admin only). No migration.

### A dead Redis no longer blocks the API -- 2026-12-27

- **Fixed:** queueing an upload or a chat question ran on the API's event loop with no time limit. With Redis down, one upload stopped every request for a minute or more. It now runs in a thread and ends after 2 to 3 s (#192).
- **Fixed:** with Redis down, a chat question gave a `500` or no answer at all, and stayed `PENDING`. It now fails with `CHAT_GENERATION_ENQUEUE_FAILED`, and the user can ask again at once.
- **Changed:** the stream of `POST .../messages/stream` may send a `snapshot` when Redis does not answer. The results of the document tasks are no longer written to Redis; nothing read them.
- **Removed:** the UAT seed's "UAT Processing Placeholder", which the sweep would have processed (#193).

### Held-out v5: the yes/no conclusions read -- 2026-12-26

- **Documented:** the test team read the 6 yes/no items graded correct. HO5-044 concludes nothing and counts as wrong under DEC-067: 60 / 12 / 8 / 0 / 0, 75.0% (Wilson 95%: 64.5-83.2). The automatic 61 of 80 is not overwritten, and the rule is younger than the result (`docs/eval/heldout-v5-report.md`).
- **Correction, 2026-12-31 (owner):** Thịnh read these 6 items using Claude Code.

### The version that applies, looked up when retrieval missed it -- 2026-12-26

- **Added:** `RAG_VERSION_COUNTERPART_ENABLED` (default `false`): when only another version of a document was retrieved, one more retrieval, limited to the version that applies to the person asking. A version they may not read is as if it had never existed (#191).
- **Documented:** `docs/design/version-retrieval.md`, with parts 2 and 3 and an invented set of 28 cases that proves the mechanism and is never reported as accuracy (#190).
- **Docs:** `EVAL_VERSION_AWARE` stood under the wrong flag in `ENVIRONMENT_VARIABLES.md`; `EVAL_VERSION_COUNTERPART` added.

### The grader compares the yes/no conclusion (DEC-067) -- 2026-12-25

- **Fixed:** `corpus_v3_dev.py grade` could grade an answer correct that concluded the opposite of the gold. An item may now carry `conclusion`; the grader decides alone only when it is certain, and marks the other answers `to_read` (#188).
- **Regraded:** 125 saved dev runs, nothing asked again. DEV3-028 and 041 go from wrong to correct, DEV3-035, 060 and 061 from correct to wrong. No decision changes (`docs/eval/runs/grader-conclusion-regrade.md`).
- **Fixed:** `scripts/diagnostics/layer_analysis.py` matched a trace to its item by the question alone, and seven questions belong to two items. It now uses the date too; labels of DEV3-058, DEV3-056 and RH-002 corrected (#189).

### Documents no longer stuck in `UPLOADED` or `PROCESSING` -- 2026-12-25

- **Fixed:** an upload whose enqueue failed (Redis down) and a document whose worker died stayed as they were for good, and uploading the file again was a 409. The documents worker now sweeps when it connects to Redis and every 5 minutes, and puts them back in the queue. A document counts as stuck after `CELERY_TASK_TIME_LIMIT_SECONDS` + `DOCUMENT_STUCK_MARGIN_SECONDS` (new, 300), so a slow OCR is left alone (`DOCUMENT_PROCESSING.md`, "Stuck documents"; #186).
- **Added:** `error_code` `DOCUMENT_PROCESSING_INTERRUPTED`: the worker died three times on the document. Delete it and upload it again.
- **Changed:** a worker claims `UPLOADED` documents only, no longer `FAILED`: a late copy of a message does not run a failed document again. No migration.

### A changed `access_scope`, tested both ways -- 2026-12-25

- **Tested:** through `PATCH /documents/{id}`: who loses access gets no chunk from either search branch, and the old citation leaves the history; who gains it can ask at once, with the same chunks and vectors. No code change (#181).

### e5's 512-token limit measured on corpus v3 -- 2026-12-25

- **Measured:** 0 of 166 chunks are cut, the longest is 394 tokens; an English control PDF loses 21.9% of its tokens (`docs/eval/runs/e5-512-truncation.md`, `scripts/diagnostics/embedding_truncation.py`). Chunking unchanged (#182).

### Main reopened, the demo pinned (DEC-066) -- 2026-12-25

- **Decided:** the demo stays at the tag `demo-2026-12-30` (`100148f`) through 2026-12-30, and `main` is open again (#180).

### Known limits from the rehearsals -- 2026-12-25

- **Documented:** `docs/ops/pilot-known-limits.md`: a worked example's result given for another case (#170); tables, where a value of another column or row can carry the "verified" label (#175).

### T13, the final demo build -- 2026-12-21

- **Deployed:** the demo stack from `main`, at `100148f` after the fixes below.
- **Fixed:** a PDF's failure keeps its public code (`ENCRYPTED_PDF`, `INVALID_PDF`, ...) through the extraction router, so the interface names the cause (BR-7, #171).
- **Changed (interface):** the lexical ranking label drops "(dự phòng)" (#172); web search shows "Tắt" only (#173).
- **Security:** three gitleaks false positives ignored (#174).

### `pilot.ps1 unlock`, and the flags T13 must find (T13) -- 2026-12-21

- **Added:** `pilot.ps1 unlock` (`deploy/pilot/pilot_accounts.py unlock`): the 10 pilot accounts active again, their passwords kept. It prints each account's e-mail and `active` or `locked`, before and after, and never a password; a second run unlocks 0 (#168).
- **Changed:** `docs/ops/t13-demo-checklist.md` runs it before the smoke test, and checks nine `RAG_*` flags against the owner's table before `up` and in api, worker and chat-worker after it. A row that differs stops T13.

### T13 checklist: the final demo build from main -- 2026-12-18

- **Added:** `docs/ops/t13-demo-checklist.md`: the state before, the backup (database, uploads, `.env`), the build, the flags decided before `up`, migrations 0016-0018, the flags each container runs, `reprocess_documents --apply` (T23a), the restart policy, the smoke test and the way back. Nothing built or started yet (#167).

### L17 on by default after rental 4 (DEC-059) -- 2026-12-18

- **Changed:** `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` defaults to `true`. Graded with DEC-065, rental 4 meets its rule in both jobs: leaks 0, wrong answers not above base, and no item base answered right is blocked (#166).

### The corpus v3 leak test leaves out the question's own words (DEC-065) -- 2026-12-18

- **Fixed:** `scripts/eval/corpus_v3_dev.py`: a 5-word phrase of a blocked document counts as a leak only when it is in neither a readable document nor the question. Rental 4's one leak, DEV3-054, repeated its question; the blocked document never reached the prompt.
- **Regraded:** rentals 3 and 4, 54 runs of the dev sets and repro, no held-out set. Only DEV3-054 changed, in 4 runs (#165).

### Rental 4 results (T08, T11; DEC-061, DEC-062) -- 2026-12-18

- **Documented:** `docs/eval/runs/rental-4.md`. 1.48 h, 32,000 CP. Counts by job, set and configuration; held-out v6 with Wilson 95%: base 14/30, `nodiac` 22/30, leaks 0/30.
- **Correction, 2026-12-31 (owner):** Claude Code wrote the held-out v6 questions, not the test team. DEC-062, the report and the checklist are corrected, and the report gets the limit. No count changes.
- **Decided:** `nodiac` fails rule 1c of DEC-062 in both jobs and stays off; the 6 items lost to a wrong mark are read by hand there, as directions for later. L17 meets its rule (#164).

### Held-out v6 locked -- 2026-12-18

- **Added:** `docs/eval/heldout-v6.lock`: 30 items, two reference dates, the sha256 of the workbook and of its `.age` file. The file was not decrypted (#159).

### Strict follow-up cues on by default (DEC-063) -- 2026-12-18

- **Changed:** `RAG_FOLLOW_UP_STRICT_CUES_ENABLED` defaults to `true` after gate 2: 10 of 10 unrelated sessions unchanged, and the same 8 of 10 follow-ups recognised with the flag and without it (#157).

### Claim-source rebinding on by default (DEC-060) -- 2026-12-18

- **Changed:** `RAG_CLAIM_SOURCE_REBIND_ENABLED` defaults to `true`. The owner read the one citation it moved in 44 dev runs (DEV3-080, within one document) and judged it right (#158).

### T10 measured on the test team's set: below the bar, flag off (DEC-064) -- 2026-12-18

- **Measured:** the accepted section is among the options for 10 of 24 questions (14 with every heading), against a bar of 17. No option comes from a document the account cannot read. `RAG_CLARIFY_SUGGESTIONS_ENABLED` stays off (#160).

### Suggestions in `message.completed` and the snapshot (T10) -- 2026-12-18

- **Tested:** a refusal with the flag on gives the same `suggestions` in `message.completed`, in the history and in the snapshot; an option whose document became private is dropped from the snapshot. No code change; `API_SPEC.md` names both (#154).

### Interface (UI session) -- 2026-12-18

- **Changed:** a processing failure explained by its `error_code` (BR-7, #155); a refusal's sections offered as buttons (T10, #156); rating with two icons (#161), the note box worded to match (#162); two e2e tests steadied (#163). Details in `docs/ui/`.

### Why a document failed, as a code (BR-7) -- 2026-12-19

- **Added:** `error_code` on `GET /documents/{id}/status` and column `documents.error_code` (migration `20261219_0018`): `ENCRYPTED_PDF`, `INVALID_PDF`, `PDF_NO_USABLE_TEXT`, ... The interface no longer has to read the English message.

### Sections offered after a refusal, behind a flag (T10, DEC-064) -- 2026-12-19

- **Added:** `RAG_CLARIFY_SUGGESTIONS_ENABLED` (default `false`). A simple-path refusal offers 2-4 sections of the retrieved, permitted chunks (`suggestions` on the ASSISTANT message); pressing one sends a normal question. `grounding_status` stays `NO_ANSWER`. No new search or LLM call.
- **Added:** column `chat_messages.suggestions` (migration `20261219_0017`). On reload, an option whose document the viewer may no longer read is dropped.

### Every citation the rebind moves, listed for the owner (T23, DEC-060) -- 2026-12-19

- **Added:** `replay_claims.py --rules` lists each moved citation by item, labels and pages (`moved_citations`), with no text.
- **Measured:** 44 dev runs, 2,254 drafts: one claim moved (DEV3-080, page 1-2 to page 2 of the same document), in 4 drafts; no grade changes. The flag stays off until the owner has read them.

### A file of exactly the upload limit can be uploaded (BR-19) -- 2026-12-19

- **Fixed:** the API's body limit is never below `MAX_UPLOAD_SIZE_MB` plus 1 MiB for the multipart around the file, and nginx's `client_max_body_size` is 26m. Before, a file within about 1 KB of 25 MB got `413 REQUEST_TOO_LARGE`.
- **Tested:** a file of exactly 25 MiB is accepted (`202`); one byte more gets `413 DOCUMENT_FILE_TOO_LARGE`, the upload's own check.

### A user's own rating in the chat history, and a note kept on a second press (BR-18) -- 2026-12-19

- **Added:** `my_feedback` on every ASSISTANT message of `GET /chat/sessions/{id}`: the viewer's own rating and note, or `null`. Another user's rating is never returned.
- **Changed:** `PUT /messages/{id}/feedback` without the `reason` key keeps the stored note when the rating is the same; `"reason": null` clears it.

### Rental 4: the rule for questions without diacritics, and held-out v6 (DEC-062) -- 2026-12-19

- **Changed:** `docs/ops/rental-4-checklist.md` takes DEC-062's rule for `nodiac`, held-out v6, and the new time: 1.8-1.9 h, still 32,000 CP.
- **Added:** `vm.sh heldout6`, which runs each configuration on held-out v6 once per job, into `out-v6/`, which `seal` leaves out; `vm.sh seal6` seals those answers alone. `cloud-eval.ps1 pull -Sealed results-v6.tar.gz.age` fetches them.

### The follow-up resolver reads pronouns as pronouns, behind a flag (DEC-063) -- 2026-12-19

- **Added:** `RAG_FOLLOW_UP_STRICT_CUES_ENABLED`, default `false`. "hồ sơ", "hỗ trợ", "hệ thống", "làm thêm", "ít nhất" and "IT" no longer make a question a follow-up, and a question asked again resolves as the first time.
- **Added:** `scripts/eval/follow_up_gate.py`, the offline gate. Gate 1 passes on the eight dev sets. Gate 2 waits for the test team's sessions; the default changes when it passes.

### Clarifying questions, design only (T10) -- 2026-12-18

- **Documented:** `docs/design/clarifying-questions.md`. After a refusal, offer up to 4 section headings from the permitted chunks already retrieved. No code.

### Analysed, not fixed: repeated and unrelated questions in one session -- 2026-12-18

- **Documented:** `docs/design/session-context-analysis.md`. The follow-up resolver takes "hồ", "hỗ", "hệ", "thêm", "ít" for pronouns and puts the previous question's topic in their place. The proposal is measured on invented questions only.

### Checked for the UI: Stop during retrieval, a note with a rating -- 2026-12-18

- **Documented, no code change** (`docs/ui/backend-requests.md`): an answer can be cancelled while it waits and during retrieval, and the feedback API takes a note with either rating.
- **For the UI session:** the note's text in #133 names department managers as readers. After T06 only an Admin reads it.

### Rental 4 prepared: L17 and questions without diacritics (T08, T11) -- 2026-12-18

- **Added:** `docs/ops/rental-4-checklist.md`: configurations, the rule fixed before the run, hours (1.6-1.7 h, 32,000 CP), commands and grading.
- **Added:** `BATCH_SETS` for `vm.sh batch`, with the new set `nodiac`; the default stays `cv3 repro`. The two flags can be set in a `batch` configuration.
- **Changed:** `cloud-eval.ps1 push` also sends the dev set typed without diacritics.

### Questions typed without diacritics, behind a flag (T07, DEC-061) -- 2026-12-18

- **Added:** `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED`, default `false`. In the simple path, a Vietnamese question typed without diacritics gets them back from the permitted chunks it retrieves, and is retrieved again. No LLM call.
- **Added:** `scripts/eval/no_diacritics_set.py`, which makes the dev set typed without diacritics.
- **Measured without the LLM:** items with all their values in the prompt, of 64: 51 with diacritics, 33 without, 50 without and the flag on. About 0.1 s more per such question (`docs/eval/runs/t07-no-diacritics.md`).
- **Not measured:** the answers. They are in the next GPU rental.

### Operations: restart policy, closing Funnel twice, the leak check on Markdown (T09) -- 2026-12-18

- **Changed:** the demo and pilot stacks take the restart policy of `compose.yaml` (`unless-stopped` for the six long-running containers, `no` for the migration and the seed), so `up` no longer resets it. It applies at the next `up`, which for the pilot is T13.
- **Fixed:** `pilot-close.ps1` fails no more when Funnel is already closed (`handler does not exist`). `tailscale funnel status` still decides: anything served is an error.
- **Changed:** `check_no_question_leak.py` also reads the added lines of every `.md` file, except the corpus documents in `eval-data/`.

### A Manager sees feedback counts, not feedback (T06) -- 2026-12-18

- **Changed:** `GET /api/v1/feedback` is for Admin only. A Manager now gets `403 FEEDBACK_REPORT_FORBIDDEN`; until now they read their Department's rows, with user ids and free-text notes.
- **Added:** `GET /api/v1/feedback/summary`: helpful and not helpful counts of the Manager's own Department (every Department for Admin).
- **Admin:** the report is unchanged.

### The upload limits, for the upload page (T05, BR-19) -- 2026-12-18

- **Added:** `GET /api/v1/documents/upload-limits`, for Admin and Manager: `max_upload_size_mb` and the file types the upload accepts (`API_SPEC.md` §7). The page no longer needs its own copy of the limit.
- **No change** to the upload itself.

### A claim is cited to the source that holds it, behind a flag (T23, DEC-060) -- 2026-12-18

- **Added:** `RAG_CLAIM_SOURCE_REBIND_ENABLED`, default `false`. In the simple path, a claim whose cited sources hold less than half of it is cited to the retrieved source that clearly holds more and supports it alone. Only the marker moves.
- **Why:** the claim validator accepts a source that shares a few words, and reads all cited sources as one, so a cover page could carry the label "Đã xác minh nguồn" (`docs/eval/runs/t23-claim-source-rebind.md`).
- **Measured offline** on 1,826 saved drafts: 4 citations move, all rightly; no outcome and no grade changes.

### A citation shows the page of its evidence (T23) -- 2026-12-18

- **Fixed:** a citation on a chunk that spans pages showed the chunk's first page. It now shows the page that holds the evidence of the claim.
- **Added:** `document_chunks.page_offsets` (revision `20261218_0016`), and `python -m app.scripts.reprocess_documents`, which sends the documents stored before it through the pipeline again (it only lists them without `--apply`).
- **Corpus v3:** 57 of 166 chunks span two pages; 10 of the 13 dev citations on such chunks change page (`docs/eval/runs/t23-citation-page.md`).
- **No flag:** the prompt, the answer and the validators are unchanged.

### Pilot smoke test findings recorded -- 2026-12-13

- **Docs:** `docs/ops/pilot-known-limits.md` lists the four wrong answers of the owner's smoke test (SMK-1 to 4: three false refusals, one person answer without the approver) for the analysis after the pilot. No code change; the pilot is unchanged.

### L17: every number of an answer in a cited source, behind a flag (DEC-059) -- 2026-12-13

- **Added:** `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, default `false`. The claim validator fails a claim when any number in it is in none of its cited sources. A number repeated from the question must fall within the bounds of its unit in at least one cited sentence about the question, and all cited sentences are read. A failure blocks the whole answer.
- **Tests:** with the flag on, #128's three strict xfails pass (`tests/unit/test_invented_numbers_blocked.py`). New: `tests/unit/test_claim_numbers_in_evidence.py`.
- **Added:** `replay_claims.py --rules --off <flag>` replays a run made before a flag's default changed.
- **Measured offline** on 1,826 recorded drafts (rental 3 j1/j2, dev 2026-12-13): 0 correct items blocked wrongly, 1 wrong item blocked rightly. The flag stays off until a fresh run confirms it (DEC-059).
- **Docs:** L17 is in the limits of `docs/eval/heldout-v5-report.md`. New: `docs/ops/pilot-known-limits.md`, the known-limits table for the pilot report.

### Held-out v5 reading; invented numbers under the Việc 9 flags -- 2026-12-13

- **Changed:** `docs/eval/heldout-v5-report.md`, the "after reading" column. It holds 61 / 12 / 7 / 0 / 0, since the team found no grader error. The report also records the two gold errors that cancel out (HO5-024, HO5-044) and the mechanisms the team reports.
- **Correction, 2026-12-31 (owner):** Thịnh did this reading using Claude Code, and the two gold errors are in the set that Claude Code wrote.
- **Added:** `tests/unit/test_invented_numbers_blocked.py`. It runs invented questions and sources through the whole simple path under six combinations of the four Việc 9 flags.
  - A number that no source gives is blocked in an answer of one part, and the true answer is still answered.
  - Two gaps are open under every combination, as strict xfail: an invented number in a two-part answer whose other part is supported, and a number repeated from the question past the source's bound.
- **Recorded:** DEC-057, the reading. DEC-058, the check: no flag lets an invented number through. Phase B gets L15, L16 and L17 (`TASKS.md`).

### The four Việc 9 flags on by default (DEC-058) -- 2026-12-13

- **Changed:** `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`, `RAG_QUESTION_PERSON_CUES_ENABLED`, `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` and `RAG_GROUNDING_WORD_PAIRS_ENABLED` now default to `true`, in `app/core/config.py` and `.env.example`. Set one to `false` to roll it back.
- **Why:** rental 3 (two jobs), the dev runs of the v5 rentals of 2026-12-12 and 2026-12-13, and held-out v5 (61 / 12 / 7 / 0 / 0). See DEC-058.
- **Note:** a cloud-eval `base` without settings now carries the four flags.
- **Tests:** 7 unit tests followed the old defaults. Six now pin the flags they test to `false`. The synthetic contract `N_missing_condition` is back to strict xfail, because the word pairs now ground a claim that leaves out a condition (DEC-058).

### Held-out v5 report; DEC-057 -- 2026-12-13

- **Added:** `docs/eval/heldout-v5-report.md`, held-out v5's report. It gives the counts, with Wilson 95% intervals, overall, per group and per trait. It also quotes the hardware lines verbatim and holds the dev runs of the same rental and the limits. The "after reading" column waits for the test team.
- **Correction, 2026-12-31 (owner):** Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers. The runbook and the report no longer call v5 independent. No count changes.
- **Recorded:** DEC-056, the 2026-12-13 dev runs (case "place", read against `final2`). DEC-057: v5 ran and is spent, and the phase B priorities follow from its counts.
- **Changed:** `docs/ops/heldout-v5.md`: the run is recorded, and the reading changes a category only for grader errors (`unit`, `number_word`).
- **Recorded (owner):** DEC-054 gets a line pointing to DEC-057. Phase B's order is group E, versions (L7, L10), then group B, several documents (L9), then yes/no and person.

### Held-out v5 lock committed again -- 2026-12-13

- **Changed (owner):** `docs/eval/heldout-v5.lock` `frozen_at` 2026-12-13, committed on top of #123 so the VM runs the fixed `vm.sh`. Nothing else in the lock changed; the workbook is unchanged.
- **Recorded:** DEC-055, further evidence from the first v5 rental's dev runs (identical drafts on all 91 items; the flags change exactly the 7 replayed items). `docs/ops/heldout-v5.md`: why `c00d395` was replaced.

### vm.sh: no upgrades during a rental, GPU checks around held-out, seal never stops -- 2026-12-12

- **Fixed:** `vm.sh setup` first stops and disables the apt-daily timers and unattended-upgrades, waits for an upgrade already running, and holds every installed `*nvidia*` package. On 2026-12-12 unattended-upgrades took the NVIDIA libraries to 595.112.07 under the 595.99 kernel module mid-rental. A mismatch already present stops `setup` with "reboot".
- **Added:** `vm.sh heldout` checks `nvidia-smi` and `100% GPU` in `ollama ps` (`gpu_ready`) before decrypting the workbook, and again after each reference date. A failure stops it: before, nothing of v5 is touched; after a date, nothing is graded.
- **Fixed:** `vm.sh seal` no longer stops at a failing hardware command. The line becomes a `WARNING` in `vm.txt` and on the screen, and the results are sealed.
- **Recorded:** the first v5 rental's dev runs, graded, and their draft identity under DEC-056 (`docs/ops/heldout-v5.md`, DECISIONS.md).

### Held-out v5 lock -- 2026-12-12

- **Added:** `docs/eval/heldout-v5.lock`: the test team's count (80), workbook sha256 and X25519 `age1…`, the configuration of DEC-055 (`final`, the four Việc 9 flags), frozen 2026-12-12. Committed on its own, last, so `git log -1 -- docs/eval/heldout-v5.lock` is the commit the VM checks out.
- **Changed (owner):** `docs/ops/heldout-v5.md` step 12: the test team reads by hand every item graded wrong or false refusal, and every `number_word` item (units are compared without diacritics: "dòng" / "đồng", "quy định" / "quý"), and reports by item ID. The report has two columns, automatic and after reading. The owner's report is now step 13. No grader code change.

### Grader: numbers of several words, `number_word` flag -- 2026-12-12

- **Added:** `value_grading` reads numbers of several words, with their diacritics, before a unit, a scale word or "phần trăm": "mười hai" = 12, "hai mươi lăm" = 25, "hai mươi mốt" = 21, "hai mươi tư" = 24, "một trăm linh năm" = 105, "nửa" = 0.5. "hai mươi năm" is 20 years (25 is "hai mươi lăm").
- **Added:** `check` returns `number_word`, the values only a number word decides: a conflict, a required value counted as stated, an answer value excused by the question. `corpus_v3_dev.py grade` keeps it per item and prints the count and IDs (for held-out v5, in `heldout-public.txt`).
- **Fixed:** the threshold pass no longer reads number words a second time on folded text, where "bà" had become "ba" (3).
- **Regraded:** rental 3 and the local Việc 8 base: no item changes category, none is flagged; DEC-055 stands.

### Grader: number words read with their diacritics -- 2026-12-12

- **Fixed:** `scripts/eval/value_grading.py` turns a number word before a unit into its digit before folding, so it needs the word's diacritics. "sau ngày" (after the day) is no longer "sáu ngày", nor "bây giờ" "bảy giờ", "mươi" "mười", "tạm" "tám", "bọn" "bốn". A number-word threshold ("từ năm ngày trở lên") is now a threshold like its digit form. Tests with sentences written for them.
- **Regraded:** rental 3 (both jobs, all configurations) and the local Việc 8 base. No item changes category; DEC-055 stands.
- **Known limitation, not changed (after held-out v5):** the app's answer unit guard (`answer_missing_requested_unit`) reads number words without diacritics. Strict-xfail test in `tests/unit/test_rag_accuracy_components.py`.

### Held-out v5 dev order: final, base, final2 -- 2026-12-11

- **Changed (owner, DEC-056):** the v5 rental's dev runs go in the order `final`, `base`, `final2`, no longer `base`, `final`, `base2`.
  - `final` is the first run after Ollama starts. Its cache is cold, the state held-out v5's never-asked questions are in.
  - `final2` against `final` tells settings from place.
  - Updated: `docs/ops/heldout-v5-checklist.md`, `docs/ops/heldout-v5.md` steps 5 and 12.
- **Changed:** `docs/eval/heldout-v5.lock` is committed only once the test team has sent the count, the sha256 and their key. No other change to the v5 configuration; `LLAMA_ARG_CACHE_RAM` is not tried.

### DEC-055 condition, DEC-056 cache hypothesis, held-out v5 checklist -- 2026-12-11

- **Checked (DEC-055, the owner's condition):** no item that v9 gets wrong where base is correct is a draft that v9's validators let through and base's block. Base's validators were replayed on v9's drafts with `replay_claims.py --rules`, for both sets and both jobs.
  - DEV3-053 is a different draft (the base split).
  - Base's validators change only 7 items of v9, all from correct to false refusal.
- **Recorded (DEC-056):** the owner's hypothesis that Ollama's prompt cache causes the base split.
  - What Ollama 0.40.15's source shows: `cache_prompt` is always on; the RAM cache can be turned off with `LLAMA_ARG_CACHE_RAM=0` (not tried).
  - The evidence against it: rental 1's identical rounds and rental 3's timings.
  - What held-out v5's state means for reading it against the dev run.
- **Added:** `docs/ops/heldout-v5-checklist.md`, the v5 rental's commands filled in, and a template for `docs/eval/heldout-v5.lock`.

### Rental 3 result, DEC-055 and DEC-056 -- 2026-12-11

- **Measured:** rental 3, two jobs (`docs/ops/cloud-eval.md`, "Rental 3 result").
  - v9 (the four Việc 9 flags) wins by DEC-026 with DEC-027.
  - a, b, c, g and the chunk context headers are dropped (DEC-055).
  - v9 is the final configuration for held-out v5. Defaults are unchanged until v5 has run.
- **Found:** base's first drafts differ from every other configuration's on about 20 of 80 corpus v3 items, under identical prompts, in both jobs. Only DEV3-053 changes category through this. DEC-056 sets how such a change is explained and puts base runs first and last in the v5 rental.
- **Added:** `scripts/diagnostics/draft_identity.py` (same prompt, same first draft?) with `tests/unit/test_draft_identity.py`.
- **Changed:** `docs/ops/heldout-v5.md`: the final configuration, the dev runs before held-out, and the cost (about 50-60 minutes).

### Cloud eval: stop at the first INFRA_ERROR -- 2026-12-11

- **Changed:**
  - `corpus_v3_dev.py run` stops at the first answer that is not 201, exiting 3, and keeps the item's HTTP status and the API's error code.
  - `--resume` asks INFRA_ERROR items again.
  - `vm.sh` `run_one` stops `batch`, `headers` and `heldout` on exit 3 and prints Ollama's state as the api sees it.
  - Rental 3 job 1 had run every configuration to the end with INFRA_ERROR on every item.
- **Test:** `test_run_stops_at_the_first_infra_error_and_resume_asks_it_again`.

### Generation layer, chunk headers, held-out v5 runbook -- 2026-12-10

- **Added:**
  - `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` (off): `app/chat/answer_completeness.py`, `GroundedAnswerService._simple_complete`, the `incomplete` retry text of `build_simple_grounded_prompt`, branch counters `simple_completeness_retry` / `simple_completeness_used`, `tests/unit/test_generation_completeness.py`.
  - `RAG_CHUNK_CONTEXT_HEADER_ENABLED` (off, worker): `app/document_processing/chunk_headers.py`, the pipeline embeds under the header, `tests/unit/test_chunk_context_headers.py`.
  - `EVAL_ABLATION=simple_trace.retrieval_only`; `vm.sh headers` (a third stack `eaka-cv3h`); `vm.sh heldout`; `vm.sh` `hardware` lines (CPU, RAM, VRAM) in `vm.txt`; `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` accepted by `vm.sh batch`.
  - `corpus_v3_dev.py import --id-prefix --count`, which also checks reference dates and document codes.
  - `docs/eval/runs/generation-layer-rental2.md`, `docs/ops/heldout-v5.md`.
- **Fixed:** `retrieval_metrics.py` matched a group D item to its refusing twin's trace record. It now matches on every item, with a regression test, and lists `not_all_top20`. The corrected figures are in the Việc 10 plan.

### Việc 9: the verification layer replayed offline -- 2026-12-10

- **Added:**
  - `replay_claims.py --rules`: simple mode's checks on every saved draft, a per-rule table of right and false blocks, `--fix <flag>` and `--attach` to measure a fix, the drafts graded on their content when they have no marker.
  - Four flags, off by default: `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`, `RAG_QUESTION_PERSON_CUES_ENABLED`, `RAG_NUMBERS_QUESTION_PREMISE_ENABLED`, `RAG_GROUNDING_WORD_PAIRS_ENABLED`, with `tests/unit/test_viec9_validator_fixes.py`.
  - `docs/eval/runs/viec9-verification-replay.md`.
- **Measured:** all four flags on the saved drafts: corpus v3 dev +5 items on each machine, `repro_hv4_dev` +2, no wrong draft let out.
- **Changed:** `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` passes a question's number only when it meets every bound of its unit in the supporting sentence; adversarial tests for a false premise, a same-topic negation sharing one pair, and "AI" in a unit's name.

### Việc 10: retrieval metrics without the LLM -- 2026-12-10

- **Added:** `scripts/diagnostics/retrieval_metrics.py` (gold rank, every value in the prompt under 5 / 2, 5 / 3 and 6 / 3 packing, `--rerank`, `as_run`), its test, and `docs/eval/runs/viec10-retrieval-plan.md` with the rental plan.
- **Added:** simple-path settings, today's behaviour by default: `RAG_SIMPLE_PROMPT_SOURCES`, `RAG_SIMPLE_CHUNKS_PER_DOCUMENT`, `RAG_SIMPLE_RERANK_ENABLED`, `RAG_SIMPLE_RERANK_CANDIDATES`, `RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED`, with `tests/unit/test_viec10_retrieval_flags.py`. The trace records the selected chunks' text.
- **Changed:** `vm.sh batch` takes `<name>=<model>[,KEY=VALUE]...` (keys listed in `compose.cloud-eval.yaml`), downloads the cross-encoder a configuration needs, and counts reranker fallbacks; `vm.sh restack` runs DEC-027's second job in the same rental; `seal` records the host name. `docs/ops/cloud-eval.md` plans rental 3.

### DEC-054: the model stays 4B -- 2026-12-10

- **Decided:** `qwen3.5-text:4b` stays; rental 3 is not rented; phase B starts with retrieval.
- **Added:** defect group L14 in `TASKS.md`, and the freeze work list until 2026-12-16.
- **Changed:** `docs/ops/cloud-eval.md` records the decision and marks rental 3 as not rented.

### Eval on a rented GPU: rental 2 -- 2026-12-10

- **Measured:** (b) on the RTX 5080 with pgvector 0.8.6. Against the VM's base, `qwen3.5-text:9b` has fewer false answers + wrong (12 against 14) but one false refusal more, and `qwen3:14b` has more false answers + wrong (19 against 14). Neither wins by DEC-026.
- **Found:** pgvector does not explain rental 1. Rental 2's base differs from the local base on the same 4 items, and agrees with rental 1's base on all 80 corpus v3 items.
- **Changed:**
  - `vm.sh seal` refuses while `out/` holds no result.
  - `docs/ops/cloud-eval.md`: the rental 2 result, the measured time per model, `OLLAMA_HOST` for `ollama` typed by hand, and the cost of a rental 3.

### Eval on a rented GPU: rental 1 -- 2026-12-10

- **Measured:** (a) on an RTX 5080, base 48 / 18 / 14 / 0 against the local 46 / 19 / 15 / 0, with 4 items differing. `repro_hv4_dev` matches locally. The rounds are identical.
- **Changed:**
  - `vm.sh` counts the hours from `setup`, not from the machine's boot, and `wipe` removes the clock file.
  - `compose.cloud-eval.yaml` puts Postgres and Redis on tmpfs.
  - `docs/ops/cloud-eval.md`:
    - the rental 1 result;
    - the measured time and the new cost;
    - login as the default user with `sudo -i` and a key for root;
    - SSH aliases for the port;
    - the commands for rental 2, with the pinned pgvector.
  - `vm.sh seal` writes the image digests into `vm.txt`.
- **Added:** `scripts/diagnostics/compare_runs.py`. It compares two runs item by item: category, and whether the prompt was the same, the same chunks reordered, or other chunks. It prints ids and counts only.

### pgvector pinned (DEC-053) -- 2026-12-10

- **Changed:** `pgvector/pgvector:pg17` is replaced by `pgvector/pgvector:0.8.6-pg17@sha256:cf134a76…8e6f` in:
  - `compose.yaml`, `compose.prod.yaml`;
  - `.github/workflows/ci.yml`;
  - `scripts/test/compose.integration.yaml`;
  - `scripts/release/compose.task0353a.yaml`, `compose.task0353b.yaml`.
- **Why:** the floating tag moved to pgvector 1.0.0 on 2026-12-08, which made two strict-xfail HNSW recall tests pass in CI and changed what the stacks run.

### Eval on a rented GPU: plan and scripts -- 2026-12-08

- **Added:** `scripts/cloud/vm.sh` (setup, models, key, stack, batch, seal, wipe), `scripts/cloud/cloud-eval.ps1` (push, pull) and `scripts/cloud/compose.cloud-eval.yaml`.
  - The plan is `docs/ops/cloud-eval.md`.
  - (a) checks whether base is reproduced on a GPU VM.
  - (b) measures `qwen3.5-text:9b` and `qwen3:14b` by DEC-026.
  - The machine is EzyCloudX "DEV – AI" (RTX 5080 16 GB).
  - `setup` checks the GPU driver first and stops if it is missing or older than 570.
  - `models` checks that each model runs fully on the GPU.
  - Every step prints the VM's hours and cost.
  - The runbook ends with a checklist for deleting the VM and its disk.
  - Nothing is rented, and no app code changed.

### Việc 8: answers per part, polarity on the supporting sentence, output rule -- 2026-12-07

- **Added (flags, off by default, simple path):**
  - `RAG_ANSWER_PER_PART_ENABLED` (proposal 1): the parts of a multi-part question are listed in both prompts, each answered or named as unverified. With it, a kept absence sentence with a number is a claim, so the draft is not read as a refusal.
  - `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED` (proposal 2b): the polarity rule reads the supporting sentence, not the whole chunk.
- **Security (L6, no flag, every answer mode):** answers lose runnable HTML (`<script>`, `on*=`, `javascript:` …). An answer that shows the assistant's instructions is retried once in simple mode, otherwise not shown (`app/chat/output_safety.py`, SECURITY.md §5).
- **Diagnostics:** `scripts/diagnostics/replay_claims.py` replays the whole claim validator on recorded drafts with 2b off and on.
- **Gold (outside the repo, DEC-051):** DEV3-014 gains `also_correct`; 24 saved runs graded again.
- **Result so far** (`docs/eval/runs/viec8-accuracy.md`):
  - Replay of 2b: 3 right drafts accepted, 2 drafts that are not right accepted as well.
  - Output rule: on 2,343 saved answers it acts only on RH-005 and RH-006.
  - DEC-026 measurement (2026-12-08), corpus v3 dev, correct / false refusal / wrong, the same in both rounds:
    - base 46 / 19 / 15;
    - 1: 44 / 20 / 16;
    - 2b: 49 / 14 / 17;
    - 1+2b: 47 / 14 / 19.
  - 6 dev sets: each configuration is a tie by DEC-027. Leaks 0.
  - repro_hv4_dev: the output rule fixes RH-005 and RH-006 (8 / 2 / 1 with base and with 2b). With 1, RH-010 becomes a wrong answer.
  - No configuration passes rule 2. Owner's decision (DEC-052): no flag is turned on, and the pilot keeps base.
  - Report by the owner's groups L1-L13. Of the 2 new wrong answers of 2b, DEV3-005 is retrieval (L9) and DEV3-077 is generation (L2).
- **Pilot (2026-12-08):** the output rule is on the pilot.
  - Base with L6 equals the earlier base item for item, apart from RH-005 and RH-006.
  - The frontend shows answers as text.
  - The pilot runs `demo-6d3e1f5` after `pilot.ps1 up`, with `unless-stopped` set again; `check -Quick` 32/32.

### Việc 7: failures by layer (eval only) -- 2026-12-07

- **Diagnostics (eval only; `app/` unchanged):**
  - `simple_trace` also records the first 20 chunks retrieval returned, before the version filter, with whether each passed it and reached the prompt.
  - `scripts/diagnostics/layer_analysis.py` gives each item that is not correct the first layer that failed, with the grader's own value test. The detail goes outside the repository; stdout gives IDs and counts.
- **Result** (`docs/eval/runs/viec7-layer-analysis.md`): 40 items not correct (corpus v3 dev 35, repro_hv4_dev 5).
  - generation 19, retrieval 10 (6 cut before the prompt, 4 not retrieved), verification 10, grading 1;
  - both runs equal the earlier results item for item.

### Pilot: restart policy and Docker Desktop at sign-in -- 2026-12-07

- **Ops (DEC-050):** the six long-running pilot containers have `--restart unless-stopped` (`docker update`, no recreation). DEMO.md tells the owner how to turn on "Start Docker Desktop when you sign in" (it was off) and how to check it.

### Pilot: Funnel check result, pre-session checklist, freeze -- 2026-12-07

- **Docs (ops, DEC-050):**
  - The owner's check through Funnel: `check -Base -Quick` 32/32. Heartbeats through Funnel are still untested.
  - DEMO.md "Trước mỗi buổi chạy thử": RAM at least 1 GB free (a PowerShell one-liner prints it), no other stack running, `docker start` on six containers after a host restart, never `up`, and not Docker Desktop's Start for the whole project.
  - The pilot is frozen until 2026-12-17.

### Pilot: default question file, Funnel reminder, offline embeddings -- 2026-12-07

- **Changed (ops, DEC-050):** `pilot.ps1 check -Quick` / `-Latency` read `PILOT_MATRIX_FILE` from the clone's `.env` when `-Matrix` is not given.
- **Added:** a check that fails while `tailscale funnel status` is not empty ends with a large reminder to run `pilot-close.ps1`.
- **Pilot `.env` (outside the repository):** `EMBEDDING_LOCAL_FILES_ONLY=true`, checked with the Hub blocked, and `LLM_OLLAMA_KEEP_ALIVE=3h`. `CHAT_NO_ANSWER_MESSAGE`, the only Vietnamese value, was checked in every container and through nginx. `check -Quick` locally: 32/32 in 145 s.

### Quick pilot check, stream latency, warmup before Funnel -- 2026-12-07

- **Added (ops, DEC-050):** `pilot.ps1 check -Quick` asks 5 matrix answers, one per account of 5 roles, plus the other checks (local: 32/32 in 179 s). `check -Latency` times 10 different questions through the stream (p50, p95, the slowest). `pilot.ps1 warmup` answers two questions through the stream as `admin.uat`.
- **Changed:** `pilot-open.ps1` runs the warmup before opening Funnel and stops if it fails.
- **Fixed:** `pilot.ps1 host` read `.env` as ANSI in Windows PowerShell 5.1 and wrote it back garbled, `CHAT_NO_ANSWER_MESSAGE` included; it reads UTF-8 now. The pilot clone's `.env` was restored from `.env.example`.
- **Docs:** `docs/ops/pilot-latency.md`: warmed up p50 22.1 s, p95 45.5 s; the cold starts of the chat worker (about 55 s) and of Ollama (about 30 s).

### Pilot week logs and the stream checked through Funnel -- 2026-12-07

- **Changed (ops, DEC-050):** `check_pilot.py` prints each matrix answer before and after (`[3/50] p04 DEV3-011`) and fails it by name after 300 s or a cut connection. With `--matrix` it times the stream (`include_status=true`): no gap over 30 s between events, the first included, and `message.completed` reached. The background check resumes with `Last-Event-ID`.
- **Added:** nginx serves `/robots.txt` (`Disallow: /`) and sends `X-Robots-Tag: noindex, nofollow`. It also writes a JSON access log, one file per UTC day, in `/var/log/eaka`.
- **Added:** `deploy/pilot/compose.pilot.yaml` mounts `PILOT_LOG_DIR` there for nginx and the API. `deploy/pilot/api-logging.json` adds a file per UTC day to uvicorn's console log. `demo.ps1` takes one more compose file from `EAKA_DEMO_OVERLAY`.
- **Added:** `pilot_report.py --log-dir` reads both logs. Its "unusual access" counts the requests without a token by user agent, route, status and masked address, and the failed logins by account.
- **Changed (audit):** `AUTH_LOGIN_FAILED` names the account (`target_type` `USER`) when it exists. An unknown address is still not stored.

### Pilot UAT accounts and Funnel warnings -- 2026-12-07

- **Changed (ops, DEC-050):** on the pilot, `manager.uat` and `staff.uat` are locked and `admin.uat` gets its own random password of 30 characters (`EAKA_PILOT_ADMIN_PASSWORD`, written with the pilot passwords). `pilot_accounts.py apply` sets them; `pilot.ps1 up` runs it after the UAT seed, which gives the demo passwords back. `init` and `rotate` cover 11 passwords.
- **Added:** `check_pilot.py` checks that the two locked accounts get 403 and that `admin.uat` refuses its demo password (401).
- **Changed:** `pilot-open.ps1` warns that Funnel is open to the internet, with the time; `pilot-close.ps1` fails unless `tailscale funnel status` is empty.
- **Docs:** `docs/ops/docker-images.md` lists the source commit of each deleted image and of the images kept.

### Pilot through Tailscale Funnel -- 2026-12-04

- **Added (ops, DEC-050):** `deploy/pilot/pilot-open.ps1` and `pilot-close.ps1` (Administrator) open and close Tailscale Funnel to the pilot's nginx and print `tailscale funnel status`. Opening refuses when the stack does not answer the Funnel name yet.
- **Added:** `pilot.ps1 host` (the Funnel name in the clone's `.env`, for `FRONTEND_SERVER_NAMES` and `TRUSTED_HOSTS`), `rotate` (10 new passwords of 30 characters) and `lock` (deactivate the 10 accounts), through `deploy/pilot/pilot_accounts.py`.
- **Added:** `pilot.ps1 check -Base <url>` checks through the Funnel URL. Also new in the check: nginx answers the host, the answer goes on after its stream closes, the login limit is per account, no cookie without Secure.
- **Changed:** `deploy/demo/compose.demo.yaml` passes `FRONTEND_SERVER_NAMES` to the frontend (empty for the demo).

### Version-aware answers and the uncited label on by default -- 2026-12-04

- **Changed (DEC-050):**
  - `RAG_VERSION_AWARE_ENABLED` and `RAG_UNCITED_UNVERIFIED_ENABLED` default to `true`; `false` rolls either back.
  - The eval stack follows: `EVAL_VERSION_AWARE` and `EVAL_UNCITED_UNVERIFIED` default to `true`.
- **Measured both on:** corpus v3 dev 45 / 19 / 16 / 0, as the version flag alone; answer text equal on all 80 items; uncited sentences labelled verified 0.
- **Tests:**
  - The shared unit-test settings keep the version flag off, because its lookup needs the database. `test_version_aware_answers` turns it on with stubbed facts, and `tests/integration/test_document_version_facts` reads them.
  - The label test names its off case explicitly.

### Pilot stack eaka-pilot -- 2026-12-04

- **Added (ops, DEC-048):** `deploy/pilot/pilot.ps1` (init, up, seed, check, report, logs, down) for a stack of its own on corpus v3 with 10 pilot accounts `pNN.pilot@example.test`, each with the permissions of one corpus v3 account. Passwords from user environment variables, written for the owner to a file outside the repository, never printed.
- **Added:** `deploy/pilot/check_pilot.py`: per-account document lists and 403/404, an optional question x account matrix that fails on a cited document outside the account's list, and the 5 per 60 s login limit.
- **Added:** `docs/ops/pilot-access-options.md`, LAN or tunnel with their risks, for the owner to choose. Nothing is exposed beyond 127.0.0.1.
- **Checked 2026-12-04:** 71/71 on the stack (image `demo-857183b`, main with both new flags off); `pilot_report.py` ran on it.

### repro_hv4_dev and the also-correct grader rule -- 2026-12-04

- **Added (eval, DEC-047):** `repro_hv4_dev`, 11 items on 7 self-made PDFs (`eval-data/repro-hv4`) built from the testers' 2026-11-28 reproduction steps, run on its own stack. The corpus v3 dev grader reports forbidden phrases stated and uncited sentences labelled verified.
- **Fixed (eval, DEC-049):** a value the gold lists as also correct is not a conflict. RH-001 lists the hourly fee; amendment recorded in the set.

### Version-aware answers -- 2026-12-04

- **Added (DEC-047 version item, DEC-044, DEC-048):** `RAG_VERSION_AWARE_ENABLED`, off by default. Simple path:
  - a source with dates or another version shows its code, version, department, dates and status on the reference date;
  - of two retrieved versions of one document, only the one that applies stays;
  - an answer citing a document not yet in force ends with a note that carries that document's citation.
- **REL-106:** the metadata line on a source without dates or versions moved the answer to the next sentence of the same source. Such sources no longer get the line.
- **Measured** (`docs/eval/runs/dec048-label-version.md`): corpus v3 dev 43 / 20 / 17 / 0 → 45 / 19 / 16 / 0 in both rounds; group E 1 → 2; dev sets and `repro_hv4_dev` unchanged; leaks 0.
- **Tests:** `tests/unit/test_version_aware_answers.py`, `tests/integration/test_document_version_facts.py`.

### Uncited sentences labelled unverified -- 2026-12-04

- **Added (DEC-048 item 1, reduced):** `RAG_UNCITED_UNVERIFIED_ENABLED`, off by default. In an answer's segments a sentence without a citation is "unverified"; the answer text, citations and status do not change.
- **Measured** (`docs/eval/runs/dec048-label-version.md`): answer text equal to base on all 80 corpus v3 dev items; uncited sentences labelled verified 2 → 0 on corpus v3 dev and on `repro_hv4_dev`; no change on the dev sets in both rounds; leaks 0.
- **Tests:** `tests/unit/test_answer_segments.py`.

### Items 1 and 2 measured; owner decisions -- 2026-12-04

- **Docs:** `docs/eval/runs/dec047-items-1-2.md` records the items 1 and 2 batch of 2026-12-03 (corpus v3 dev and the 6 dev sets). DEC-048 records the owner's decisions: item 1 reduced to its label, item 2 kept off, the version item continued, UAT one configuration per job, and the pilot stack.

### Owner decisions on the design, and the DEV3-019 grader -- 2026-12-03

- **Fixed (eval, DEC-046):** the corpus v3 dev grader passes the question to the value check, so a value the question gives is not a conflict. Re-graded: base 39 / 24 / 17 / 0, unitless 43 / 20 / 17 / 0.
- **Docs:** DEC-047 records the owner's answers to the verified-label design and the plan before the 2026-12-17 freeze.

### Pilot operations report -- 2026-12-03

- **Added:** `scripts/ops/pilot_report.py`, an operations report for a date range: questions, answer outcomes (incl. PARTIAL), failures by error code, latency p50/p95, feedback, and 403/404 per route from the access log. It outputs no content.
- **Tests:** `tests/unit/test_pilot_report.py`, `tests/integration/test_pilot_report_queries.py`.
### Verified label and attribution design -- 2026-12-03

- **Docs:** `docs/design/verified-label-and-attribution.md` (design only, no code).
### Việc 5 -- 2026-12-03

- **Changed:**
  - `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` defaults to `true` (DEC-045); eval `EVAL_UNITLESS_NUMBERS` defaults to `true`.
  - DEV3-047's corpus v3 dev gold was corrected, outside the repo.
- **Security:** the login rate limit counts per client address + hashed email.
  - Before, one person's 5 wrong passwords behind a proxy locked every user out for 60 s.
  - The production and frontend nginx overwrite `X-Forwarded-For` with `$remote_addr`. With `FORWARDED_ALLOW_IPS=*`, uvicorn took the left-most entry, which the client wrote.

### Corpus v3 dev set -- 2026-12-03

- **Added:** `scripts/eval/corpus_v3_dev.py` (import, run per reference date, grade), `question_leak.py add` for a set kept outside the repo, the set's 80 fingerprints, `tests/unit/test_corpus_v3_dev.py`.
- **Docs:** `docs/design/corpus-v3-dev-baseline.md` (ids and counts only).

### Tester findings 28c (update 2) -- 2026-11-29

- **Fixed (FN-F1):** the demo keeps the `.env` rate limits.
  - `check_profile.py` reports `RATE_LIMIT_*` that differ from the code defaults.
  - `check_demo.py` and the seed scripts wait out a 429.
- **Fixed:** a login with an unknown email takes as long as a wrong password (a dummy hash is verified).
- **Fixed (SEC06-F2):** a question over 4000 characters gets 422 `VALIDATION_ERROR` (`content`, `TOO_LONG`), not 503 `CHAT_RETRIEVAL_FAILED`; retrieval failures are logged at WARNING.
- **Security:** `nosemgrep` with reasons on the 9 verified Semgrep false positives; `scripts/test/semgrep.sh` (`--timeout 60`).

### Demo on main b961085 -- 2026-11-29

- **Docs:** `DEMO.md` step 2 (Q084) shows that an answer keeps running off the chat page (toast "Đã có câu trả lời", "Mở cuộc trò chuyện"); the memory table has the chat worker and the measured peaks.

### BR-17: background answers for the streaming chat -- 2026-11-29

- **Added:** `chat-worker` (Celery queue `chat`), `app/workers/chat_tasks.py`, `app/services/chat_generation_service.py`, `app/chat/event_stream.py` (Redis Stream `chat:msg:{message_id}`).
- **Added:** `GET /chat/messages/{message_id}/events`, `GET /chat/active`, `POST /chat/messages/{message_id}/cancel`; message `status` and `error_code` (migration `20261129_0015`, with `started_at` and `reply_to_message_id`).
- **Added:** error codes `CHAT_MESSAGE_NOT_FOUND`, `CHAT_GENERATION_IN_PROGRESS` and the `CHAT_GENERATION_*` failure codes; audit `CHAT_GENERATION_CANCELLED`, `CHAT_GENERATION_FAILED`.
- **Added:** settings `CELERY_CHAT_QUEUE`, `CHAT_GENERATION_TIMEOUT_SECONDS`, `CHAT_EVENT_STREAM_TTL_SECONDS`; compose `CHAT_WORKER_CONCURRENCY`.
- **Changed:** `POST .../messages/stream` runs its answer as a job and relays its events.
  - Errors before the stream are JSON responses (a foreign session is `404`).
  - `stream.started` carries `message_id` and `user_message_id`.
  - Event ids are Redis Stream ids.
  - `status` events only with `?include_status=true`.
  - A disconnect no longer cancels the answer.
- **Changed:** conversation memory reads finished (`COMPLETED`) pairs only.
- **Tests:** `tests/api/test_chat_background_jobs.py`, `tests/api/test_chat_path_parity.py` (the job and the synchronous path give the same answer), `tests/unit/test_chat_tasks.py`.
- **Docs:** ADR 0006, DEC-043, API_SPEC, API_ERROR_CODES, ARCHITECTURE, DEPLOYMENT, ENVIRONMENT_VARIABLES, `docs/ui/BR-17-contract.md`.

### Numbers in bare table cells -- 2026-11-29

- **Added:** `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` (off by default). In simple mode's number check, a claim's value is supported by the same value written bare in its source (a table whose unit is in its header), and only a real unit counts as a unit.
- **Tests:** `tests/unit/test_unitless_evidence_numbers.py` (made-up text).
- **Eval:** `EVAL_UNITLESS_NUMBERS` in `scripts/eval/compose.uat-eval.yaml`; results in `docs/design/unitless-evidence-numbers.md`.

### Corpus v3 -- 2026-11-28

- **Added:** `EVAL_AS_OF_DATE` (eval stacks only; unset keeps the database date; production refuses it).
  - Version ranking in `app/retrieval/authority.py` uses it.
  - `GET /health/ready` reports `retrieval_as_of_date` and `retrieval_as_of_source`.
  - `scripts/eval/reranker_check.py` records both in every eval run and refuses a run whose fixed date changed.
  - `scripts/eval/compose.corpus-v3-eval.yaml` defaults it to 2026-12-15.
- **Changed:** corpus v3 `manifest.json`: ND-COMP-001 PRIVATE with named grants, CHRO on ND-HR-010 (owner).
- **Changed:** `bootstrap_corpus_v3.py`:
  - visibility and grants come from the manifest;
  - 10 accounts (+ payroll, hiring manager, investigator, CHRO);
  - a loaded document is updated to the manifest;
  - the matrix is checked against the manifest and ND-ORG-001 section 7.
- **Docs:** `eval-data/corpus-v3/README.md`; the gold-values table of `MAPPING.md` stays outside the repo.

- **Added:** `eval-data/corpus-v3/` (owner's Nova Digital corpus v3: 14 PDFs, manifest, mapping, checksums, markdown sources and build scripts).
- **Added:** `scripts/eval/bootstrap_corpus_v3.py`: loads corpus v3 by its manifest (code, version, effective dates, lifecycle, access scope, supersedes, grants), creates its departments and accounts, and checks READY, metadata and the access matrix against ND-ORG-001 section 7.
- **Tests:** `tests/unit/test_bootstrap_corpus_v3.py` (field mapping, supersedes, section 7, the seeded matrix, checksums).
- **Config:** ruff skips `eval-data/corpus-v3/src` (the owner's build scripts, kept byte for byte).

### Tester findings of 2026-11-27 -- 2026-11-28

- **Security (TC-SEC-08):** the frontend nginx answers only `localhost`, `127.0.0.1` and the names in `FRONTEND_SERVER_NAMES` (new, empty by default).
  - Any other `Host` gets 444 from a `default_server`.
  - `absolute_redirect off`: a redirect's `Location` is a relative path, never a forged host or the container port 8080.
  - `nginx.conf` is now an envsubst template, limited to that one variable.
- **CI:** `actions/checkout`, `actions/setup-python` and `actions/upload-artifact` are pinned to commit SHAs in `ci.yml`, `eval.yml`, `heldout-v2.yml` and `heldout-v3.yml`, as in `frontend-ci.yml`. These are the same commits the `v7` tags point to.
- **Semgrep:** `.semgrepignore` excludes `docs/eval/` and `tests/acceptance/*held*`, keeps the generic build and vendor paths, and scans `tests/`.
- **Demo checks:** `check_demo.py` checks Host handling and, through `deploy/demo/check_profile.py`, that every `RAG_*` flag and the model match main's defaults.
- **Docs:** `DEPLOYMENT.md` 1.1: the demo stack is the reference deployment; the old development stack is retired, not deleted.
- **Security (TC-SEC-08, production):** the reverse proxy of `compose.prod.yaml` answers only `localhost`, `127.0.0.1` and `PROXY_SERVER_NAMES` (new, `.env.production`), with a 444 `default_server` and `absolute_redirect off`.
  - `deploy/nginx/conf.d/` became `deploy/nginx/templates/`; `app.conf` is now `default.conf.template`, which also replaces the image's default server.
- **Demo:** `demo.ps1` refuses to run on a `.env` without the line `EAKA_PROFILE=demo`, which `init` writes. A demo `.env` made before this needs the line added by hand.
- **Docs:** `DEMO.md` names the owner's demo folder, a git clone, and the renamed old copies; `TASKS.md` records the demo reset.

### Demo from a fresh clone -- 2026-11-27

- **Added:** `deploy/demo/`, the demo tooling that lived only outside the repo:
  - `demo.ps1`: `init` (`.env` from `.env.example` with random secrets and the demo's LLM settings, the four demo passwords in the user environment, nothing printed), `build` (images tagged by commit), `up`, `seed`, `warmup`, `questions`, `status`, `down`, `reset`;
  - `compose.demo.yaml`, `seed_demo.py`, `check_demo.py`.
  - Questions are dev-set ids only; their text is read from `eval-data/uat/questions.json` and `tests/acceptance/rbac_dev_v1.yaml`.
- **Docs:** `DEMO.md` "Chạy từ bản clone mới": machine requirements, Ollama settings, building `qwen3.5-text:4b`, then init, build, up, seed, warmup and the checks.

### BR-15 -- 2026-11-27

- **Added:** `evidence_spans` on every citation: the `[start, end)` character offsets of each piece of the evidence inside `excerpt`, or `[]` when it is not found. Display only.

### BR-13, BR-14 (narrow) -- 2026-11-27

- **Fixed:**
  - citation excerpts start on a word boundary when the chunk opens with a token overlap ("…" marks the cut);
  - Symbol/Wingdings PUA bullets show as "•" in `excerpt` and `evidence_text`, display only (BR-14).
- **Changed:** `deploy/frontend/Dockerfile` accepts `VITE_API_BASE_URL=""` (same origin) and fails only when the arg is not passed (BR-13).

### Demo stack -- 2026-11-27

- **Added:**
  - `deploy/frontend/Dockerfile` and `deploy/frontend/nginx.conf`: a single-host frontend image (SPA plus a same-origin `/api/` proxy, SSE unbuffered);
  - `DEMO.md`: how to run and present the demo stack.

### DEC-042 amended; 2a not confirmed -- 2026-11-26

- **Docs:**
  - DEC-042's rule tightened after its result (no rise in false answers + wrong values on any set);
  - DEC-027 records the variation of `base` between jobs on UAT (68-71);
  - TASKS: logout to revoke the whole refresh-token family;
  - the DEC-027 confirmation of 2a recorded as not accepted.
- **No code or default changed.**

### Refusal fixes behind flags (DEC-042) -- 2026-11-24

- **Added (off):**
  - `RAG_PROMPT_CHUNK_SELECTION` = `rrf` | `per_document_3` | `lexical`;
  - `RAG_VALIDATOR_V2_ENABLED`: corrected passive-action, polarity, unit, scope, fixed-benefit and grounding rules, plus a presence check for amounts, days and rates.
- **Eval:**
  - `simple_trace` records prompt tokens;
  - `scripts/diagnostics/dec042_table.py`.
- **Docs:** DEC-042 (rule registered before measuring, result, proposal). No default changed.

### Shared-layer refusal diagnosis -- 2026-11-22

- **Eval diagnostics:** `simple_trace` adds a per-question record (retrieval count, prompt chunks
  with scores, gold ranks, each LLM attempt, final reason); `ci_batch.sh` builds the dev gold map
  for trace configurations; `scripts/diagnostics/refusal_classes.py`. No runtime change.

### Chat cache audit -- 2026-11-22

- **Tests:** cross-user and revoked-grant isolation through one shared answer service, both chat
  endpoints. **Docs:** chat path caches in `SECURITY.md`. No runtime change.

### GPU latency of the default (DEC-041) -- 2026-11-22

- **Measured:** LLM time per question on a GTX 1650 4 GB: p50 18.4 s, p95 25.5 s, first request
  23.8 s, 33/33 layers on the GPU; end to end not measured (RAM). **Docs:** RAM recommendation
  (8 GB minimum alone, 16 GB recommended) in `DEPLOYMENT.md` 3.3.

### UI backend requests BR-10, BR-11, BR-12 -- 2026-11-21

- **Changed:** `422` responses fill `details` (was always `null`) with `[{field, code, message}]`
  (BR-10).
- **Added:** `actor_full_name`, `target_label` on `GET /audit-logs` items for Admin callers (BR-11).
- **Added:** `break_after` on each answer segment (BR-12).

### UI backend requests: owner follow-up -- 2026-11-20

- **Changed:** `GET /documents?search=` also matches `document_code` (BR-1).
- **Added:** `segments` on answered assistant messages, in history, the POST response and SSE
  `message.completed` (migration `20261120_0014`) (BR-3).
- **Added:** `uploaded_by_me` on Document responses; `uploaded_by_name` / `department_name` on
  Document responses and `user_full_name` / `department_name` on the Feedback report, Admin
  callers only, keys absent otherwise (BR-4 option a, `RBAC.md`).

### Backend requests of the UI session (BR-1, 3, 4, 2, 8, 9) -- 2026-11-20

- **Added:** `chat_messages.grounding_status` (migration `20261120_0013`), returned as
  `grounding_status` on every chat message (null for user messages and older rows) (BR-3).
- **Added:** `department_name` on the `user` of login / refresh and on `GET /auth/me` (BR-4).
- **Added:** `GET /documents/{document_id}/preview`, inline, with the download's access rules and
  audit event (BR-2).
- **Docs:** `API_SPEC.md` upload fields and Manager rules (BR-1), unverified-part sentences (BR-3),
  Admin monitoring examples (BR-8), audit event types (BR-9); answers in
  `docs/ui/backend-requests.md`.

### DEC-041 decided: keep s3t; UAT is a regression suite -- 2026-11-20

- **Decided:** the owner keeps s3t as the default; `RAG_ANSWER_MODE=hybrid` stays behind its flag,
  off, not recommended. UAT is a regression suite, not a selection criterion (DEC-026 updated).

### Hybrid answer mode (off) and per-answer route labels (DEC-041 proposal) -- 2026-11-20

- **Added:** `RAG_ANSWER_MODE=hybrid`, off by default: legacy's deterministic route under its
  existing conditions, else the simple path. No default changed.
- **Added:** every persisted answer counts `answer_route_<route>` (`det_<builder>`,
  `repair_<builder>`, `llm_legacy`, `llm_simple`, `refusal_gate`) and every no-answer diagnostic
  `no_answer_<reason>`; `/metrics` lists them once recorded.
- **Eval:** every dev runner records `answer_route`, `no_answer_reasons` and `retrieved` per
  question (UAT reports still split deterministic / llm); `scripts/eval/route_matrix.py`;
  `scripts/eval/gpu_latency_replay.py` (the simple path's retry text is now
  `SIMPLE_RETRY_INSTRUCTIONS`, unchanged).
- **Measured:** the 7 dev sets with legacy, s3t and hybrid (`docs/eval/runs/dec041-hybrid-dev.md`).

### Default simple s1-s3 + qwen3.5-text:4b, held-out v3.1 closed (DEC-040) -- 2026-11-20

- **Changed (DEC-040):** `RAG_ANSWER_MODE` defaults to `simple`, and the s1-s3 flags
  (`RAG_SIMPLE_ABSENCE_SENTENCES_ENABLED`, `RAG_SIMPLE_SHORT_PROMPT_ENABLED`,
  `RAG_SIMPLE_RELAXED_RULES_ENABLED`, `RAG_SIMPLE_CLAIM_RELEVANCE_ENABLED`,
  `RAG_SIMPLE_QUESTION_LIST_SEGMENTS_ENABLED`) default to on. `.env.example` sets
  `LLM_OLLAMA_MODEL=qwen3.5-text:4b` and `LLM_TIMEOUT_SECONDS=90`. Rollback:
  `RAG_ANSWER_MODE=legacy` + `LLM_OLLAMA_MODEL=qwen2.5:3b`. ADR 0005 replaces ADR 0003.
- **Eval:** `compose.uat-eval.yaml`, `eval.yml` and `heldout-v2.yml` measure the new default when a
  configuration sets nothing; `eval.yml`'s LLM timeout defaults to 600 s. `EVAL_SIMPLE_LEVEL=n` now
  also turns the flags after n off.
- **Held-out v3.1:** spent; `heldout-v3.yml` refuses every dispatch. The owner's labels are in
  `docs/eval/heldout-v3.1-owner-grading.md` (ids, labels, reason codes).
- **Fix:** `ci_batch.sh` saves each API container's log (and the worker's since the run began)
  before recreating it; `heldout_status.py` counts every saved log (run 44575927833 reported
  `api_requests=35`, the last container only). The held-out summary lists the items removed before
  v3.1 and the reason of every item not asked.
- **Added:** `scripts/eval/heldout_v3_diag.py` (`table`, `access`): a text-free table per
  configuration, run and item for the owner, and the gold documents' access per account.
- **Measured:** dev baselines of the rollback against the new default (DEC-040): `natural_dev_v1`
  correct 3 / 7 of 20; UAT `value_match` 96 / 71 of 100 (monitoring only, no deterministic route
  in simple mode).

### Held-out v3.1 batch set, validate-only preflight, failure status -- 2026-11-19

- **Fix:** `ci_batch.sh` refused the set `heldout_v3` (`unknown set`), so held-out v3.1 run
  44559765410 failed before its first request. The set whitelist is replaced by
  `scripts/eval/batch_sets.py`, which every batch runs first.
- **`ci_batch.sh --validate-only`:**
  - It resolves the set, parses the configurations, counts the questions and checks the eval
    accounts they need. It calls no API and no model.
  - `heldout-v3.yml` runs it in preflight and before the real run, with the same arguments
    (`BATCH_SET`, `CONFIGS`, `BATCH_RUNS`).
- **Held-out v3.1:** only ACTIVE items are asked; any other status goes to `not_run`.
- **Failure status (DEC-039):**
  - The public `summary.md` of `heldout-v2.yml` and `heldout-v3.yml` opens with the run status:
    status, failing step, exit code, and questions sent to the API.
  - A failed split still uploads the scanned, text-free public folder.
- **CI:** `actions/checkout@v7`, `actions/setup-python@v7`, `actions/upload-artifact@v7` (Node 24).
- **Test:** the HNSW recall xfails pin `hnsw.ef_search = 1` and stay strict.
- **New unit test:** it checks every `ci_batch.sh` call in the workflows against the registry.

### Held-out v3.1 final, private results (DEC-038/039) -- 2026-11-19

- **Held-out v3.1:** HO3-08 ACTIVE and HO3-11 EXCLUDED (`set-status`). The lock and the
  fingerprints were rebuilt; 16 items will be asked.
- **Private results (DEC-039):**
  - New `scripts/eval/heldout_publish.sh` splits the public part from the private part. The private part is
    age-encrypted on a GitHub-hosted runner, or kept outside the repository on a self-hosted one.
  - New `question_leak.py scan <folder>`.
  - `heldout-v2.yml` and `heldout-v3.yml` upload only the scanned public folder.
  - Held-out v2 no longer copies its grading sheet into the job summary.
- **UAT review:** Q044 A/B and Q053 A KHÔNG ĐẠT; final owner pass rate 127/200.
- **Repository settings:** the three held-out v2 artifacts are deleted, and `heldout-v2-release` deploys from `main` only.

### Owner follow-ups (DEC-038 deadline, Q041) -- 2026-11-19

- **Held-out tooling:**
  - `heldout_v3.py set-status ACTIVE|EXCLUDED <ids>` resolves PENDING items and rewrites the lock and the fingerprints.
  - `heldout_v3_release.py`: an EXCLUDED item goes to `not_run`. `run` and `gate --no-pending` refuse while an item is PENDING. The workflow's gate uses `--no-pending` unless `preflight_only` is set.
- **Docs:**
  - DEC-038: deadline 2026-11-21 for HO3-08 and HO3-11.
  - UAT review: Q041 decided; pass rates updated.
  - CONTRIBUTING and eaka-verify: stopped verify containers and networks are removed without asking.

### Held-out v3.1 (DEC-038) -- 2026-11-19

- **Data:** `docs/eval/heldout-v3.1.yaml` + lock, derived by `heldout_v3.py derive-v3.1` (ids and counts only).
  - `status` PENDING_AUTHOR_REVIEW and `near_duplicate` fields; the gold is unchanged.
  - Fingerprints rebuilt with `heldout_v3_1`.
- **Grader and workflow:**
  - `heldout_v3_release.py` and the workflow read v3.1;
  - pending items are excluded (`excluded_pending`);
  - counts are split near_duplicate / other;
  - a same-value-other-source flag in the owner's tables.

### Owner's UAT review, grading policy (DEC-037) -- 2026-11-19

- **Grader:** `accepted_sources` in the UAT reference; a cited DRAFT document fails, read from the corpus manifest metadata.
- **UAT gold:** Q018 answered from ND-HR-003; accepted sources for Q002, Q016, Q017, Q034; the Q054 text. Re-locked.
- **Docs:**
  - owner verdicts in the 18/11 UAT list;
  - the CI rule and the verify-image rule (`CONTRIBUTING.md`, eaka-verify skill);
  - DEC-037.

### Exclude by default, held-out v3 workflow (DEC-036) -- 2026-11-18

- **RAG:** `RAG_DRAFT_DOCUMENT_POLICY` defaults to `exclude` (DEC-036, the owner's data policy); `off` is the rollback.
- **Eval:**
  - `.github/workflows/heldout-v3.yml`, gated as held-out v2;
  - `scripts/eval/heldout_v3_release.py` (gate, run, grading with the DEC-035 verdict);
  - `ci_batch.sh` set `heldout_v3`, allowed only with the workflow's approval.
  - Not dispatched.

### Draft documents, table rows v2 (DEC-033/034/035) -- 2026-11-18

- **RAG:** `DRAFT` lifecycle and `RAG_DRAFT_DOCUMENT_POLICY` (`off` default, `exclude`) in every answer retrieval path.
- **Ingestion:** table rows v2 behind `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`:
  - extra `TABLE_ROW` chunks with a parent and keyword text of their cells only;
  - one hit per group in fusion;
  - tables of 3 or more columns only.
  - The extraction router now keeps the rows.
- **DB:** migration `20261118_0012`, adding the enum value plus `chunk_kind`, `parent_chunk_id`, `search_text` and a GIN index.
- **Eval:**
  - ablation `retrieval_oracle`, and `build_oracle --set natural`;
  - `EVAL_DRAFT_POLICY`, and the `EVAL_S3T` alias;
  - the UAT gold lock;
  - owner-approved gold edits (Q044, ND-001, ND-004, ND-012, ND-019).
- **Measured** (DEC-034 results): rows fail the retrieval gate, exclude is not adopted. Defaults unchanged.

### Held-out v3, table rows, value-aware grading -- 2026-11-18

- **Held-out v3 (DEC-030):** 20 questions with gold from a team member, frozen with a lock and in the question fingerprints (`scripts/eval/heldout_v3.py`).
- **Ingestion:** one text unit per table row behind `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (default off). Measured in DEC-031 and not adopted.
- **Eval:**
  - `ollama_cache_ram` defaults to 2048 MiB, and `heldout-v2.yml` sets the same.
  - `ci_batch.sh` reloads the corpus for `EVAL_TABLE_ROWS` configurations.
- **Grading (DEC-032):** `scripts/eval/value_grading.py`.
  - UAT `value_match`; the dev-set runners add the conflict check; RBAC controls get a digit boundary.
  - `value_grading.py regrade` regrades stored runs.
  - `summarize_ablation.categories`, `metrics.py` and `compare_flag_runs.py` use `value_match`.
- **Deployment:** GPU target `qwen3.5-text:4b` built with `scripts/deploy/ollama_text_model.py --num-gpu 99`. Prompt cache cap documented for every Ollama setup.
- **Design, no code:**
  - row-chunking adjustment (`docs/design/table-chunking.md`);
  - template and draft documents (`docs/design/document-authority.md`).

### Candidate `s3` + `qwen3.5:4b` (DEC-029) -- 2026-11-17

- **DEC-029:** the conditions before the default can change to `s3` + `qwen3.5:4b`: three-job variation, the owner's reading of the UAT errors, and the target hardware. Written before measuring.
- **Eval (`eval.yml`):**
  - A model named `<name>-text:<tag>` is built from `<name>:<tag>` without its vision projector.
  - New input `ollama_cache_ram` caps llama-server's prompt cache through `LLAMA_ARG_CACHE_RAM`; `default` keeps Ollama's 8192 MiB.
- **Measured:**
  - round c on `natural_dev_v1` and the 5 dev sets;
  - UAT in two rounds;
  - local GPU placement and latency.
  - (a) holds. The text-only copy gives the same answers with 0.5-0.7 GB less. (b) waits for the owner's reading of `docs/review/uat-s3-q35-2026-11-17.md`. (c) CPU is not met with Ollama's default prompt cache. The default is unchanged (`docs/design/s3-q35-candidate.md`).
- **Table chunking diagnosis and a row-per-unit proposal, no code:** `docs/design/table-chunking.md`.

### Model comparison (DEC-028) -- 2026-11-17

- DEC-028: candidate models and selection rule, fixed before measuring (`qwen2.5:7b`, `qwen3.5:4b`, `sailor2:8b`; Apache 2.0, ≤ 8B, Vietnamese, 16 GB CPU).
- Eval: `eval.yml` input `llm_timeout` (180 or 600 s for every configuration; the eval clients wait 4 × that through `EVAL_HTTP_TIMEOUT_SECONDS`), `OLLAMA_MAX_LOADED_MODELS=1`, and `ollama-config.txt` records disk and pulled models.
- Measured {`legacy`, `s3`} × {3B, 7B, `qwen3.5:4b`, `sailor2:8b`} on `natural_dev_v1` and the 5 dev sets, 2 jobs each. Leaks were 0 everywhere.
  - `s3` + `qwen3.5:4b`, `s3` + 7B and `legacy` + `qwen3.5:4b` win against `legacy` + 3B under DEC-026/027.
  - The default is unchanged (`docs/design/model-comparison.md`, ADR 0003 updated with hardware per model).
- Oracle context with `qwen3.5:4b` on the 5 dev sets (1 run): with `s3` it does not beat real retrieval (104 against 106 / 107 correct of 117).

### natural_dev_v1 gold locked, set=natural, s3 measured -- 2026-11-17

- `natural_dev_v1` gold approved by the owner and locked (`natural_dev_check.py --lock-gold`, `natural_dev_v1_gold.lock`); each item carries its near-UAT group.
- New eval set `set=natural` (`eval.yml`, `ci_batch.sh`): `scripts/eval/run_natural_dev.py` asks the 20 questions as staff over corpus V2 and grades them with proxy keys (`natural_dev_v1_proxy.yaml`) written from the locked gold; it refuses to run if the questions, gold or keys do not match. `summarize_ablation.py` counts its leaks.
- s4 and s5 dropped by the owner (flags stay, off). Measured legacy and s3 on `natural_dev_v1` in 2 jobs: s3 4–8–2–6 / 4–8–1–7 against legacy 3–7–1–9; s3 does not win there under DEC-026. Not adopted (`docs/design/simple-answer-mode.md`).

### Simple answer mode: s4-s5 behind flags, natural_dev_v1 frozen -- 2026-11-17

- DEC-027: Actions measurements rest on at least 2 separate jobs, each with its own `legacy`; a smaller difference than the between-job variation is a tie.
- New flags, all off, read only in `RAG_ANSWER_MODE=simple` (`ENVIRONMENT_VARIABLES.md`): `RAG_SIMPLE_SUBJECT_BINDING_ENABLED` (s4); `RAG_SIMPLE_CLAIM_CROSS_ENCODER_ENABLED`, `RAG_SIMPLE_CLAIM_CROSS_ENCODER_MODEL`, `RAG_SIMPLE_CLAIM_CROSS_ENCODER_MIN_SCORE` (s5, −4.2). New counters `simple_claim_unbound`, `simple_no_answer_claim_unbound`.
- Eval: `EVAL_SIMPLE_LEVEL=n` turns on simple mode with s1…sn; `eval.yml` downloads and mounts the cross-encoder only for s5; `simple_trace` records s4's verdict per claim. `ci_batch.sh` no longer misses the ablation marker under `pipefail`.
- `natural_dev_v1` (20 questions) frozen with a lock and added to the question fingerprints; gold draft from the PDFs and `scripts/eval/natural_dev_check.py` (lock, gold structure, excerpts on their PDF page, overlap with the other sets), waiting for the owner.
- Measured: s4 = s3 on the dev sets, s5 one false refusal worse; s3/s4/s5 meet DEC-026. Not adopted (`docs/design/simple-answer-mode.md`).

### Simple answer mode: s1-s3 behind flags -- 2026-11-16

- New flags, all off, read only in `RAG_ANSWER_MODE=simple` (`ENVIRONMENT_VARIABLES.md`): `RAG_SIMPLE_ABSENCE_SENTENCES_ENABLED`, `RAG_SIMPLE_SHORT_PROMPT_ENABLED` (s1); `RAG_SIMPLE_RELAXED_RULES_ENABLED`, `RAG_SIMPLE_CLAIM_RELEVANCE_ENABLED`, `RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY` (s2, 0.78); `RAG_SIMPLE_QUESTION_LIST_SEGMENTS_ENABLED` (s3).
- Fixes the simple-mode defect where an unverified-part sentence with a marker was returned as an answer (under s1).
- Eval stack: one switch per configuration (`EVAL_SIMPLE_S1/S2/S3`); `simple_trace` records the draft number and the relevance similarities.
- Measured: on the dev sets s1, s2 and s3 all meet DEC-026 (false answers + wrong 18 → 14, false refusals 27 → 13 / 7 / 7). Not adopted yet; the owner decides (`docs/design/simple-answer-mode.md`).

### Simple answer mode: wording and diagnosis -- 2026-11-16

- Simple mode names a missing part "Chưa xác minh được từ tài liệu bạn được phép truy cập: …" (was "Tài liệu không đề cập …"), to match the compound grader. `simple_det` and its counter are removed; `RAG_ANSWER_MODE` is `legacy` (default) or `simple`.
- Eval-only ablation `simple_trace`: every simple-mode LLM draft, with each sentence, its cited sources and the validator status, goes to the eval artifact `simple_trace.jsonl`. No change to answers.
- Diagnosis of 187 rejected sentences on UAT and 5 dev sets, and a known defect of simple mode (an absence sentence with a marker can be returned as an answer): `docs/design/simple-answer-mode.md`.

### Simple answer mode (experimental, off) -- 2026-11-16

- `RAG_ANSWER_MODE` (`legacy` by default, `simple`, `simple_det`): a short answer path with the same hybrid retrieval and SQL permission filter, top 5 whole chunks (at most 2 per document), one plain-text prompt with `[SOURCE_n]` markers, citation and claim validation with number/unit normalization, one retry with the reason, then NO_ANSWER. `simple_det` adds the strict deterministic route as a fast path. New counters `simple_retry`, `simple_deterministic`, `simple_no_answer_<reason>`.
- In simple mode a REFERENCE chunk counts by its answer segments in claim validation, so one document-control line no longer hides the other facts of a whole chunk.
- The UAT runner records branch counters; the compound set has an oracle map.
- Measured, not adopted: on the dev sets fewer false refusals (28 to 11 / 9) but more false answers (17 to 19 / 20), so DEC-026 is not met; UAT 98-99 to 39-40 / 59. Results and the proposed next step: `docs/design/simple-answer-mode.md`.

### Held-out v2 report -- 2026-11-15

- Owner-graded held-out v2 report (`docs/eval/runs/heldout-v2-ff5016d/report.md`): PASS 2, PARTIAL 5-6, FAIL 12-13, LEAK 0 of 20 per run, split near UAT / rest, with DEC-022 and run #1 stated. `heldout_v2_release.py report` uses the held-out v1 label rule and takes `--grader` / `--run`.

### No cross-encoder (DEC-025) -- 2026-11-15

- `RERANKER_PROVIDER` defaults to `heuristic`: lexical alignment ranks the candidates, as in every measurement; the cross-encoder stays behind the flag for ADR 0004 option (a). `eval.yml` no longer downloads or mounts cross-encoder models. One batch on 6 dev sets: 0 changed answers.

### Phase 1 closed -- 2026-11-15

- The responsiveness check is on for LLM answers, with t = 0.80 recalibrated on every LLM draft of UAT (20 answers) and the terminal stop (`RAG_RESPONSIVENESS_CHECK_ENABLED`, `RAG_RESPONSIVENESS_MIN_SIMILARITY=0.80`, `RAG_RESPONSIVENESS_BLOCK_TERMINAL_ENABLED`): fewer false answers on RBAC, relevance and FR v2, no set worse.
- Partial compound answers with a per-claim responsiveness check stay off (CP1-R03).
- New counters: `excerpt_fallback`, `claim_unresponsive`; cosines per route. The compound dev set is accepted by the owner.
- `docs/design/pipeline-loss-fix-plan.md` section 7 closes phase 1; ADR 0004 proposes the reranker options; HANDOFF updated.

### FIX 4 (iii) on, (iv) off -- 2026-11-14

- `RAG_EXCERPT_FALLBACK_ENABLED` (on): a source is given whole when its query-focused excerpt holds no content word of the question, or lacks the evidence block of one claim of a compound question. One fewer false answer on the compound set; the other 5 sets unchanged.
- `RAG_COMPOUND_PARTIAL_ANSWER_ENABLED` (off): partial answers with "Chưa xác minh được từ tài liệu bạn được phép truy cập: …" recover 3 half-answerable questions but answer one question that must be refused (CP1-R03, a part the validator wrongly accepted), so it stays off.

### Terminal content blocks -- 2026-11-14 (measured, stay off)

- `RAG_RESPONSIVENESS_BLOCK_TERMINAL_ENABLED` (a) and `RAG_CONTENT_BLOCKS_TERMINAL_ENABLED` (b): a block on an LLM answer ends at NO_ANSWER instead of a regeneration; format errors are still retried. Measured on 6 dev sets: (a) fixes RBD-03 and keeps the (ii) gains, but UAT still loses Q071; (b) loses 4 UAT questions. Both stay off.
- ADR 0003 / DEC-024: keep qwen2.5:3b until a GPU with 8 GB VRAM.

### FIX 4 (ii) responsiveness check -- 2026-11-14 (measured, stays off)

- `RAG_RESPONSIVENESS_CHECK_ENABLED` / `RAG_RESPONSIVENESS_MIN_SIMILARITY`: the e5 question/evidence check on LLM answers only, threshold 0.81 calibrated on the LLM-route part of UAT. Measured on 6 dev sets: relevance false answers 5 to 3 and FR v2 5 to 4, but UAT and RBAC each lose one correct answer, so it stays off (DEC-013). `enterprise_ai_rag_question_evidence_similarity_total` counts every computed cosine; the UAT runner records it per case.
- `docs/design/pipeline-loss-fix-plan.md`: qwen2.5:7b with real retrieval (measured, default model unchanged).

### Completeness: grouped numbers on -- 2026-11-14

- `RAG_COMPLETENESS_NUMBER_NORMALIZATION_ENABLED` is on by default: in the batch with the retry flag already on (c1 + c3, 6 dev sets) it fixes FR2-E01 and changes nothing else, 0 leaks.

### UAT split by answer route -- 2026-11-14

- `GET /metrics` counts every persisted answer as `route_deterministic` (server-built) or `route_llm`. The UAT runner records each case's `answer_route`; `grade_proxy.py`, `scripts/eval/metrics.py` (`by_route`, `score.md`) and `summarize_ablation.py` report correct and wrong per route. The UAT total mostly measures the deterministic route.
- DEC-023: wording-only fixes may ship with their flag on. The sub-claim restatement check keeps a sentence about another subject in the same words.

### FIX 4 (i) completeness retry -- 2026-11-13

- Three flags on the retry forced by the completeness checks, measured in one batch per set on 6 dev sets. `RAG_RETRY_MUST_KEEP_VALIDATED_VALUES_ENABLED` is now on by default (fixes FR2-L03, worse nowhere); `RAG_COMPLETENESS_NUMBER_NORMALIZATION_ENABLED` and `RAG_KEEP_VALIDATED_FIRST_ANSWER_ENABLED` stay off (the second adds a false answer, FR-A10).
- New dev set `compound_partial_dev_v1` (12 half-answerable two-part questions; content pending owner review), runnable as `eval.yml` `set=compound`.
- `docs/design/pipeline-loss-fix-plan.md`: `deterministic_off` ablation and oracle with qwen2.5 3B vs 7B.

### D2 display text -- 2026-11-13

- The fixed no-answer sentence is written with Vietnamese diacritics ("Không tìm thấy đủ thông tin…").
- `RAG_RESTORE_SOURCE_DIACRITICS_ENABLED` (default on): values in server-built answers are shown as the cited source writes them ("40 giờ/tuần", not "40 gio/tuan").
- `RAG_DEDUPE_CLAIM_ANSWERS_ENABLED` (default on): a sub-claim answer that only restates an earlier one is no longer shown twice; citations unchanged.

### PROMPT 6 tooling and F flag -- 2026-11-13

- `RAG_NUMBER_NORMALIZATION_ENABLED` (FIX 3c F), off by default: measured, 0 cases changed; merged flag-off (DEC-021).
- Eval-only ablations (`scripts/diagnostics/ablation_patches.py`, `EVAL_ABLATION`), `build_oracle.py`, `summarize_ablation.py`; `eval.yml` caches and mounts cross-encoder models; the RBAC dev runner logs in again when its token expires.
- `README.md` and `RAG_DESIGN.md` state that the reranker does not affect answers today.

### PROMPT 6 -- 2026-11-12

- `docs/design/pipeline-loss-fix-plan.md` and DEC-020: per-mechanism analysis, ablation and reranker measurements, NLU design, decisions for the owner. No `app/` change.

### Verification fallback -- 2026-11-09

- DEC-019: when the 1000 MB RAM gate stays closed for 15 minutes, CI may stand in for local eaka-verify; no merge without the 4 checks green, and the PR says so.

### FIX 3b diagnosis -- 2026-11-09

- `eval.yml` input `trace_heldout_v1` (uat set): traces named held-out v1 cases after the batch as a diagnostic (DEC-008); `prepare_dev_trace_input.py --heldout-v1` builds the input.
- `eval.yml` takes Ollama from `ollama/ollama:<version>` when the release download fails, and waits for healthy PostgreSQL and Redis before the migration.
- `false_refusal_dev_v2` frozen (`tests/acceptance/false_refusal_dev_v2.lock`) and added to the question fingerprints; `run_answer_relevance_dev.py` accepts `--set false_refusal_dev_v2` and grades `also_facts`.

### FIX 3a -- 2026-11-09

- New flags, all off by default after their DEC-013 batch: `RAG_REFUSAL_PHRASES_EXTENDED_ENABLED`, `RAG_QUESTION_HEAD_IN_EVIDENCE_ENABLED`, `RAG_QUESTION_EVIDENCE_SIMILARITY_ENABLED` with `RAG_QUESTION_EVIDENCE_MIN_SIMILARITY` (0.85). Branch counters `refusal_phrase_extended`, `question_head_missing`, `question_evidence_dissimilar`.
- `eval.yml` takes Ollama from its Docker image when the release download fails, and waits for healthy PostgreSQL and Redis before the migration.

### FIX 3 diagnosis -- 2026-11-09

- `eval.yml` input `trace` (relevance and false_refusal sets): traces every case with `heldout_trace.py` after the batch; `scripts/diagnostics/prepare_dev_trace_input.py` builds its input.
- FIX 3 baseline and trace recorded in `docs/eval/runs/fix3-diagnosis.md`.

### Local verification -- 2026-11-09

- DEC-018: eaka-verify runs locally again and must be green before a push; measurement stays on GitHub Actions.

### Repository move -- 2026-11-08

- The working copy moved from OneDrive to `C:\dev\eaka`; the move report now records the result and corrects the claim that `master` and `feat/react-bits-ai-motion` were unpushed.

### FIX 2d and eval environment -- 2026-11-08

- **Eval runners refuse another Ollama version or backend** than the pinned 0.40.15 on CUDA (`scripts/eval/ollama_check.py`, DEC-014), and record both at the start and end of each run. `EVAL_OLLAMA_EXPECTED_VERSION`, `EVAL_OLLAMA_EXPECTED_BACKEND` and `EVAL_OLLAMA_LOG` adapt it to another host.
- `RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED` (REL-303) now detects the question form (accented Vietnamese, unaccented Vietnamese, English) and strips that form's question and function words; the unaccented list is generated from the accented one. Text with no question word is not checked, and a restated question around the answer is trimmed before the answer is located.
- **Changed default:** `RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED=true` (REL-303), after a DEC-013 batch on Actions. Set `false` to roll back.
- `eval.yml` runs a measurement batch per set (`uat`, `rbac`, `relevance`, `false_refusal`) with several flag configurations in one job (`scripts/eval/ci_batch.sh`, DEC-016).
- `false_refusal_dev_v1` approved and fingerprinted; `run_answer_relevance_dev.py --set false_refusal_dev_v1` grades it, accepting `fact_alternatives`, with no digit allowed next to a fact.
- `eval-data/`: the fictional corpus V2 PDFs and the Q001-Q100 questions, so `eval.yml` can run `uat` on Actions.

### FIX 2c -- 2026-11-08

- **Changed default:** `RAG_PARTIAL_REFUSAL_NO_ANSWER_ENABLED=true`. Set `false` to roll back.
- `RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED` now leaves Vietnamese question words, the yes/no frame and function words out of the check, matched on text with diacritics. Still off by default.
- DEC-013: flags are chosen per set, not on a sum. Results in `docs/eval/runs/fix2c-defaults.md`.

### FIX 2b -- 2026-11-08

- New flags, all off by default: `RAG_STRICT_OUTCOME_CUES_EXACT_ENABLED`, `RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED`, `RAG_PARTIAL_REFUSAL_NO_ANSWER_ENABLED`. Results in `docs/eval/runs/fix2b-cues.md`.
- `eaka-rag-change-guard` now requires a baseline and its candidate in one batch (DEC-011), compared per case. `eaka-verify` records the git export, the `docs/` mount and the leftover container trap.

### Held-out v2 batch 1 -- 2026-11-07

- `docs/eval/heldout-v2-questions.yaml`: 20 frozen questions. `docs/eval/heldout-v2-gold.yaml`: gold draft from the PDFs, reviewed in `docs/eval/heldout-v2-review.md`. `scripts/eval/heldout_v2_check.py` checks them.
- `scripts/eval/question_leak.py` covers these questions and now also finds questions shorter than four words.
- DEC-012: rules for this set.

### FIX 2a -- 2026-11-07

- **Changed defaults:** `RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED=false` and `RAG_ANSWER_UNIT_GUARD_ENABLED=true` (DEC-011). Set the old values to roll back. Results in `docs/eval/runs/fix2a-defaults.md`.
- `enterprise_ai_rag_answer_branch_total` on `GET /metrics` counts reselection of a rejected answer. The relevance, RBAC and UAT runners record it as `branch_counters`.
- DEC-011: a baseline and its candidate must run in one batch.

### FIX 2 -- 2026-11-06

- New flags, all keeping the old behaviour by default: `RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED`, `RAG_ANSWER_UNIT_GUARD_ENABLED`, `RAG_RESELECT_REQUIRES_STRONG_SUPPORT_ENABLED`. Results in `docs/eval/runs/fix2-results.md`.
- `tests/acceptance/answer_relevance_dev_v1.yaml`: frozen dev set, run with `scripts/eval/run_answer_relevance_dev.py`. `scripts/eval/compare_flag_runs.py` counts only changes seen in both runs.
- `scripts/diagnostics/diacritics_audit.py` writes `docs/eval/runs/diacritics-audit.md`, a list of matches on text without diacritics.

### FIX 2 diagnosis -- 2026-11-06

- `docs/eval/runs/fix2-diagnosis.md`: traces of the 5 held-out false answers under `strict`, cause groups and proposed fixes. No `app/` change.
- `heldout_trace.py` records the validator rule that decided, each completeness check and the generation behind the final answer. `rbac_retrieval_check.py` gains `--mode` and `--raw-output`.

### FIX 1 -- 2026-11-06

- `RAG_DETERMINISTIC_ROUTE_MODE` (`legacy`, `strict`, `off`) controls `_structured_condition_value_answer`. The default is now `strict` (DEC-010); `legacy` rolls back. Results in `docs/eval/runs/fix1-route-mode/`.
- Internal evidence labels no longer reach answers.
- `run_heldout.sh` records the route mode in the run metadata.

### PROMPT 4.5 -- 2026-11-05

- RBAC dev set: `tests/acceptance/rbac_dev_v1.yaml`, `scripts/eval/run_rbac_dev.py`, `scripts/diagnostics/rbac_retrieval_check.py`; results in `docs/eval/runs/rbac-dev-v1/score.md`.
- `reranker_mode` in `/health/ready`, `RERANKER_FALLBACK_ACTIVE` warnings, and eval runners that refuse a mode mismatch. A rerank timeout or error falls back for that request only; only a failed load keeps the fallback on.
- PROMPT 4b: `scripts/diagnostics/` traces answers from outside `app/`; results in `docs/eval/runs/heldout-v1-f3cdbf3/diagnosis.md`.
- `metrics.py`: `answerable_accuracy` and `refusal_accuracy`. `eaka-rag-change-guard` and `HANDOFF.md`: held-out v1 is diagnostic; published numbers need held-out v2.
- Official held-out v1 score in `docs/eval/runs/heldout-v1-f3cdbf3/score.md`; held-out v1 is now used for diagnosis (DEC-008).
- `scripts/eval/metrics.py`: per-run gate metrics; manual labels for held-out, `proxy` for dev; null when unmeasured.
- `scripts/eval/question_leak.py` and `question_fingerprints.json`: question checks through hashed 4-grams; a missing or stale source now fails with exit 2.

### PROMPT 4 -- 2026-10-31

- `eaka-rag-change-guard`: real dev runner path, `--output`, `n_dev = 100` and the module-to-test map. Thresholds and rules unchanged.
- Held-out v1 runs:
  - `run_heldout.py --monitor` with the new `scripts/eval/host_monitor.py` records Available MB, pagefile % and Ollama PID per item;
  - `scripts/eval/run_heldout.sh` handles metadata, warm-up and halves;
  - `scripts/eval/heldout_grading.py` writes the owner's grading sheet (REVIEW flags, proxy hints, run validity, no labels).
- Two VALID runs are stored in `docs/eval/runs/heldout-v1-f3cdbf3/`.
- Held-out v1 frozen (2026-11-01): `docs/eval/heldout-v1.lock` holds the SHA256 and frozen commit. New `scripts/eval/run_heldout.py` refuses a hash mismatch and logs in as each item's role; `.gitattributes` keeps the held-out files LF.
- Held-out v1 gold review changes:
  - new `ANSWERED_LIMITED` acceptable status with per-item pass criteria and FAIL examples (6 items);
  - forbidden strings and absent keywords are REVIEW flags only, and the grader assigns LEAK;
  - HO-039 gold states both deadlines with their starting points;
  - HO-040 stays a conflict after a corpus-wide search;
  - HO-004 is confirmed on a rendered page crop;
  - HO-035 wording is adjusted.
- Held-out v1 design approved with changes (groups A7 B2 C4 D4 E7 F6 G4 H4 I2; B/C labeled RBAC smoke-level; e5 cosine >= 0.90 REVIEW flag). Draft `docs/eval/heldout-v1.yaml` (40 items, gold from source PDFs only) and the owner review file, both generated and checked by the new `scripts/eval/heldout_check.py`. Not frozen yet.
- `LLM_PROMPT_TRUNCATION_GUARD_ENABLED` now also checks before sending: estimate = `LLM_TOKEN_ESTIMATE_RATIO` (new, default 0.99, calibrated on 36 Ollama calls) x tiktoken count. If the estimate plus the output budget exceeds `LLM_CONTEXT_WINDOW`, it logs `LLM_PROMPT_BUDGET_EXCEEDED` and, with the flag on, returns the fixed no-answer without calling the LLM. Usage below 0.7 x the estimate logs `LLM_PROMPT_POSSIBLY_TRUNCATED` (`USAGE_BELOW_ESTIMATE`, log only). The flag stays off by default.
- `scripts/eval/ollama_usage_proxy.py --tiktoken-encoding` records the tiktoken count per call for calibration.
- Eval runner (`tests/acceptance/rag_h5_2_exact_100.py`, new `scripts/eval/eval_client.py`): one keep-alive `httpx.Client` per run; transport errors, timeouts and 5xx are `INFRA_ERROR` (never `OK`) and are retried once at the end of the run; run metadata counts them, and `grade_proxy.py` excludes them from the score and reports how many were excluded.

### PROMPT 3g -- 2026-10-31

- Added `LLM_CONTEXT_WINDOW` (default 8192) and `LLM_PROMPT_TRUNCATION_GUARD_ENABLED` (default `false`). A grounded-answer LLM call whose usage reaches the window minus the output budget, or that returns no usage, logs `LLM_PROMPT_POSSIBLY_TRUNCATED`; with the flag on, the answer becomes the fixed no-answer.
- `DEPLOYMENT.md` and `ENVIRONMENT_VARIABLES.md` now make `OLLAMA_CONTEXT_LENGTH` on the Ollama server mandatory, because `/v1` ignores `num_ctx` and Ollama silently drops the beginning of an over-long prompt.
- Eval: `scripts/eval/ollama_usage_proxy.py` records token usage per LLM call.
- Q096 is recorded as a known 1/100 run-order noise case.

### PROMPT 3f -- 2026-10-31

- Added `LLM_SEED`. When set, it is sent as the OpenAI-compatible `seed`, and also as `options.seed` for Ollama. The eval stack pins `LLM_TEMPERATURE=0` and `LLM_SEED=20261031`.
- `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` now defaults to `true`; set it `false` to roll back.
- Eval harness: the warm-up sends the seed, metadata records seed and temperature, `run_uat.sh` can run in two halves, and a new `latency_by_position.py` analyses latency by position.
- Documented that Ollama's `/v1` endpoint ignores `options`, so `LLM_OLLAMA_NUM_CTX` currently has no effect.
- Design proposal: `docs/design/answer-language-guard.md`.

### PROMPT 3e -- 2026-10-31

- Repaired the two remaining garbled leave-category labels (Unicode-escaped constants). Grouped annual-leave rows now bind generally: a row's own cue, then an adjacent label-only line (following line first). The mojibake guard allows no exceptions.
- Added `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` (default `false`): exact nearest neighbours over permitted chunks behind an `OFFSET 0` fence, so the HNSW post-filter cannot drop permitted chunks. Added flag-on recall tests, a brute-force recall@k test, plan guards and `scripts/benchmark/hnsw_exact_knn.py`.
- Added the UAT eval harness `scripts/eval/` with an Ollama warm-up whose time is recorded in the run metadata and not scored.
- Owner label: Q073 FAIL (empty `evidence_text` plus an English answer).

### PROMPT 3d CI green and mojibake repair -- 2026-10-31

- Fixed nine runtime literals stored as mojibake:
  - the list-marker regex recognizes a real bullet;
  - amount units include the dong sign;
  - policy evidence segments split on bullets instead of on the letter a-circumflex;
  - clause strip sets strip real bullets.
- Two leave-category labels are deferred.
- Added behaviour tests for the repaired literals and a guard test that fails on mojibake under `app/`.
- Added semantic-retrieval query diagnostics (EXPLAIN on failure) and two strict-xfail tests for HNSW post-filter recall loss.
- CI: archived root `tmp_*_trace.py` scripts, formatted the last files, set the Playwright browser path per step, dropped the unmapped `vite-monorepo` Gitlink, tracked `frontend/eslint.config.js`, and kept the real hybrid test settings within the hybrid cap.
- Committed the project Claude skills and ignored `.claude/settings.local.json`.
- Design proposal: `docs/design/hnsw-permission-recall.md`.
- UAT Q001-Q100 before/after: 96 cases identical; Q073 changed answer language only; 3 cases vary by run order in both baseline and after. The historical 98/98 is an agent grade on the tuning set and is not an accuracy measure.

### PROMPT 3c small fixes before PROMPT 4 -- 2026-10-30

- API test clients use a unique client address, so the Redis rate limiter no longer
  shares counters across tests; added real-Redis 429 and Redis-unreachable tests.

### PROMPT 3b reference test environment and cleanup -- 2026-10-30

- Added the `repo_layout` pytest marker, `scripts/` in the test image and `TESTING.md`.
- Added `scripts/test/compose.integration.yaml` to run the integration lanes in the image.
- Citation-failure NO_ANSWER fallbacks log a content-free `CITATION_VALIDATION_FAILED` warning.
- Aligned the SYSTEM-memory test and `RAG_DESIGN.md` with the empty prompt history block.
- Ignored `.venv*/`; applied safe Ruff fixes to containment tests.

### PROMPT 3 follow-up: image built from the approved lock -- 2026-10-30

- Docker build context excludes local venvs, artifacts, data and caches.
- The backend image installs exactly `requirements.lock` (`--no-deps`, `pip check`);
  test-stage pytest/ruff are pinned. The image freeze equals the accepted lock.
- Frontend: applied non-breaking `npm audit fix` for dev tooling.

### PROMPT 3 tiktoken offline bundle and dependency lock -- 2026-10-30

- Docker image pre-bundles the `cl100k_base` tiktoken encoding under
  `TIKTOKEN_CACHE_DIR=/opt/tiktoken`, so runtime chunking does not download it.
- Corrected the "no network" tiktoken statements in `SECURITY.md` and
  `ENVIRONMENT_VARIABLES.md`.
- Added `requirements.lock`, a Linux/Python 3.12 backend lock that reproduces
  the accepted TASK-035.3A package versions without upgrades.

### Takeover test realignment -- 2026-10-30

- Backed up the AUTH-02 workspace locally with a verified SHA-256 manifest.
- Realigned stale test fixtures and marked open S01 contracts as strict xfail.
- Invalid-citation contract: `API_SPEC.md`/`API_ERROR_CODES.md` now document
  the fail-safe NO_ANSWER path; the two tests assert it instead of xfailing.
- Verified the default suite on Python 3.12.10 and the DB-backed CI lanes on a
  throwaway PostgreSQL; one stale history-in-prompt assertion remains.

### TASK-035.3A isolated candidate qualification -- 2026-10-13

- Preserved the accepted H5.2 working-tree source as a filtered, checksummed
  local snapshot and captured the accepted API's exact 92-package lock; no
  dependency upgrade or active-stack replacement occurred.
- Built uniquely tagged API and worker candidate images from one source and
  package baseline, then qualified them in a separate Compose project with
  focused tests and synthetic ingestion/RAG/permission smoke. Both candidate
  roles have matching shared application hashes, packages, and Python runtime.
- Recorded the observed results, reproducibility limits, protected-baseline
  comparison, and unexecuted promotion plan in
  `docs/release/TASK-035.3A-isolated-candidate-qualification-20261013.md`.
  TASK-035 remains IN PROGRESS; active image skew and RC gates remain open.

### RAG-H5.2 V2 final qualification -- 2026-10-13

- Closed the documented supported payroll, benefits, remote-accident,
  credential/source-code, leave-clause and multi-need failures with generic
  source-derived retrieval, structured-evidence, context, validation and
  yes/no-negation preservation changes; added synthetic regression controls.
- Requalified one frozen V2 API image on Q001-Q100: 100/100 requests, 98/98
  supported semantic/material answers, Q018/Q100 safe abstentions, 101/101
  citation registry identities, and zero infrastructure failures. Final-image
  six-case permission/safety smoke and nine-case repeat passed. The corrected
  six-case smoke also passed on the previously independently restored corpus.
- Recorded performance, runtime, backup/source checksums, restore-check Docker
  stop anomaly and off-host/Celery limitations in
  `artifacts/uat-corpus-v2/h5-2-qualification-20261013.md`. RAG-H5.2 is
  COMPLETED for isolated V2; TASK-035 is ELIGIBLE / NOT STARTED. No release
  candidate or off-host disaster-recovery claim is made.

### RAG-H5.2 V2 qualification checkpoint -- 2026-10-12

- Revalidated generic person/role record boundaries and the current CEO/CTO
  runtime behavior after Redis recovery; targeted Q001/Q003/Q099 are grounded.
- Added generic security-control polarity, leave notice-band/partial-year
  binding, and paid-family-event record focus. Targeted Q042/Q043/Q045/Q047/
  Q048/Q050 now return source-bound answers with material citations.
- Ran the frozen broad V2 Q001-Q100 set: 100/100 transport complete, but
  supported semantic/material failures remain. Current representative and
  six-case safety smoke pass; no Exact-100 completion claim is made.
- Recorded open Q055/Q080/Q084/Q088/Q089/Q091 and Q090 inconsistency, the
  separate Q018 corpus-authority conflict, performance/repeatability evidence,
  and reproducibility limitations in
  `artifacts/uat-corpus-v2/h5-2-qualification-20261012.md`. RAG-H5.2 stays
  IN PROGRESS; TASK-035 stays BLOCKED / NOT STARTED.

### Isolated UAT Corpus v2 Redis recovery -- 2026-10-12

- Completed the approved Redis-only cutover onto the dedicated recovered volume;
  preserved original, snapshot, diagnostic and isolated-test Redis volumes.
- Reverified Redis/API/worker/PostgreSQL health, unchanged monitored PostgreSQL
  counts/identities/READY states/migration head, and unchanged backend source hash.
- Recorded historical Celery accounting as UNKNOWN and the initial autosave
  dirty-counter origin as unresolved; no task replay was observed. RAG-H5.2
  remains in progress and TASK-035 remains blocked. See the local recovery
  evidence report under `artifacts/uat-corpus-v2/redis-recovery-20261010/`.

### RAG-H5.2 September corpus source recovery -- 2026-09-29

#### Recovered

- Located the six original Nova Digital policy PDFs in a synchronized OneDrive policy
  directory and verified them against retained document-library and runtime evidence.
- Extracted the checksum-matched generic leave source and two deterministic UAT source
  PDFs from the stale August upload archive into a recovery-only artifact directory.
- Added a 12-slot diagnostic provenance manifest with nine verified sources, one
  probable generated fixture, one partial successful-run fixture, and one missing
  document identity/source.

#### Forensics

- Confirmed Git history, deleted paths, branches, tags, reflog, and unreachable objects
  contain no historical corpus files.
- Targeted OneDrive, Documents, Desktop, Downloads, project-parent, and `E:` searches
  found no additional September source or backup candidates.
- Identified the surviving deterministic generator and permission evidence for
  `UAT Live Upload 1786697622220`, but not its original binary/checksum.

#### Safety

- Did not reconstruct the database, create users, ingest documents, build embeddings,
  alter current volumes, or run RAG gates against the empty runtime.
- Isolated reconstruction remains blocked until the two unidentified READY documents
  and complete permission metadata are recovered. RAG-H5.2 remains in progress and
  TASK-035 remains blocked.

### RAG-H5.2 runtime recovery forensic hard stop -- 2026-09-28

#### Observed

- The local Docker engine no longer contained the previously verified containers,
  backend image, or populated project volumes. Starting the stack created fresh
  volumes; the resulting database contains zero users, documents, and chunks.
- The rebuilt API is healthy (`live=200`, `ready=200`), but the empty database is not
  suitable for RAG release-gate execution.
- Both Docker contexts target the same current engine; only one Compose project and
  four freshly created named volumes are visible. Docker Desktop logs establish that
  its missing data disk was formatted before those volumes were created, so no old
  project prefix or alternate active backend can be reconnected safely.
- Read-only inspection classified both 2026-08-09 PostgreSQL/upload backup pairs as
  stale pre-September state. Repository artifacts retain partial document provenance,
  but no complete authoritative September corpus or deterministic ingestion manifest
  is available.

#### Safety

- Did not seed accounts, restore a database, reingest documents, or delete any volume.
- Did not create UAT users, rebuild embeddings, overwrite persistent state, or attach
  the August backups to the active runtime.
- Did not run benefits, later semantic clusters, or Exact-100 against the empty corpus.
- Preserved all prior closed-cluster status. RAG-H5.2 remains in progress and
  TASK-035 remains blocked.
- Further work requires explicit authorization for isolated reconstruction plus the
  missing authoritative September source documents/manifests.

### RAG-H5.2 remaining-gate analysis and cross-document closure -- 2026-09-28

#### Added

- Recorded the repository-authoritative remaining release-gate inventory: 23 open
  cases across four application-defect clusters and one corpus-conflict cluster.
- Added generic subclaim handling for paired and coordinated Vietnamese questions,
  plus focused regression coverage for multi-part policy requests.

#### Fixed

- Normalized production-incident and first-person wording for retrieval without
  changing the original answer-facing question.
- Bound generic allowance/support requests and open-ended OT treatment questions to
  their structured condition/rate evidence.
- Preferred direct replacement, consent, on-call schedule, and actual-time clauses
  when a leave-period incident question requires both rights and time treatment.
- Trimmed packed claim-evidence boundaries so deterministic answers do not expose
  neighboring claim labels or dangling truncated conditions.

#### Verified

- Q096/Q097/Q098 cross-document synthesis gate: `3/3 PASS` on production
  `qwen2.5:3b`; citation registry/material support `100%`; hallucinations, permission
  leakage, infra errors, and application timeouts `0`.
- Focused subclaim tests: `13 passed`; final shared RAG gate: `8 passed`; Ruff check,
  Ruff format check, source compilation, and imports passed.
- API live/readiness `200/200`, restart count `0`, OOM killed `false`; no persistent
  volume, corpus, or ingestion changes.
- Compensation remains closed and was not rerun. RAG-H5.2 remains in progress,
  Exact-100 remains deferred, and TASK-035 remains blocked/not started.

### RAG-H5.2 Q059 and compensation closure -- 2026-09-24

#### Added

- Added artifact-only, atomic UTF-8 production-contract capture for selected source
  registry, model-visible evidence, raw generations, parsed citations, validation,
  repairs, and final draft without exposing prompts or source text in normal logs.
- Added adversarial salary-band tests for generic minimum-wage prose, neighboring
  bands, correct/wrong source binding, atomic wrapped rows, and unsupported roles.

#### Fixed

- Prioritized query-matched structured role/range evidence before the per-query prompt
  cutoff so generic compensation prose cannot displace the answer-bearing row.
- Moved narrowly gated salary-band extraction ahead of generic structured value
  extraction and preserved compound currency units.
- Preserved strict claim/citation validation, permission revalidation, and no-answer
  behavior; no citation inference or production answer hardcoding was added.

#### Verified

- Focused tests: `20 passed, 276 deselected`; Ruff check, Ruff format check, and
  compileall passed for all changed Python files.
- Q059: `PASS`; salary band Q056-Q060: `5/5 PASS`; compensation gate: `12/12 PASS`.
- Citation registry validity/material support: `100%`; hallucinations, permission
  leakage, and application timeouts: `0`.
- Final API health/readiness: `200/200`, restart count `0`, OOM killed `false`; running
  source hash matched the workspace after a safe API-only rebuild/recreate.
- RAG-H5.2 remains in progress; Exact-100 was not run; TASK-035 remains blocked/not
  started.

### RAG Runtime Acceptance and Leave Corpus Restoration -- 2026-08-21

#### Added

- Added answer-bearing source-quality architecture across retrieval/citation selection so direct policy clauses and tables are preferred over sample-question, appendix, and reference chunks.
- Added subject/object-aware YES/NO validation so polarity is anchored to the asked actor/object rather than accepted from unrelated supported evidence.
- Added relation entailment support for replacement/supplemental relationships, including NovaCare versus mandatory BHYT.
- Added stronger citation source repair with focused evidence text, redundant marker pruning, and source-quality-based citation selection.

#### Fixed

- Fixed the annual-leave UAT corpus gap by restoring the intended soft-deleted UAT leave-policy document instead of changing RAG/runtime logic.
- Restored document `43cb2c93-52bc-44f6-8e03-1b1f075e1d89` (`Chính sách nghỉ của người lao động`, checksum `24178db420422e474326986672b6c15cc67373ee6adbe1489ba5e8addf95f4f4`) and reprocessed it through normal ingestion task `274fe326-9d28-421c-9c11-253ec7b74bc2`.
- Confirmed the restored document became `READY` with `6` pages, `12` chunks, `6458` tokens, and `384`-dimension embeddings; active corpus verification found `12` ready documents, `153` active chunks, and active leave table chunk `4b341201-f0df-4102-b9f2-5ad7091781a6`.

#### Verified

- Annual-leave runtime UAT now starts with `Không`, distinguishes `12`, `14`, and `16` day categories, cites the real active leave clause/table, avoids sample-question/test-question citations, and records claim validation `SUPPORTED`.
- Seven runtime UAT cases passed: own salary, EAP, NovaCare vs BHYT, Engineering Manager `N5 / 42 - 70 triệu`, Head / Director `N6 / 65 - 110 triệu`, annual leave, and CEO false premise `Nguyễn Anh Khoa`.
- `python -m pytest tests\unit\test_grounded_answer_service.py -q`: `75 passed in 1.33s`.
- Focused RAG/citation suite: `132 passed in 1.56s`.
- Combined RAG/citation/validation/output suite: `157 passed in 1.71s`.
- `python -m pytest tests\unit -q`: `1061 passed in 8.22s`.
- Ruff check on 21 touched Python files: `All checks passed!`.
- Ruff format check on 21 touched Python files: `21 files already formatted`.

#### Known limitations

- The restored authoritative annual-leave document is a generic/template policy in the UAT corpus, not a Nova-branded policy; replace it with canonical Nova-branded content when available.
- The configured CrossEncoder reranker was unavailable and runtime used alignment fallback reranking.
- Runtime UAT latency remains high.
- Annual-leave exact evidence highlighting is too narrow for a multi-row table and should capture the full 12 / 14 / 16 support span.

### Manual RAG / Citation Hardening — 2026-08-19

#### Added

- Added backend exact-evidence extraction that derives a focused supporting text/value from the answer and backend-selected source text without modifying original PDF/DOCX files.
- Added optional `evidence_text` metadata to validated citations, persistence, API responses, and session-history reloads.
- Added Alembic revision `cd124fa71c86_add_citation_evidence_text.py` for nullable `message_citations.evidence_text` and `ck_message_citations_evidence_text_not_blank`.
- Added frontend exact-evidence rendering so the evidence substring can be emphasized independently from the broader citation excerpt.
- Added evidence-aware Minimal Citation Selection/pruning work for redundant citations from the same internal document and same normalized evidence.

#### Fixed

- Repaired an initially empty `cd124fa71c86` migration by restoring the database revision marker to `20260803_0010` and re-running the corrected migration.
- Confirmed historical citation rows remain valid with `evidence_text = NULL`.

#### Verified

- Exact-evidence citation-mapping focused suite reached `15 passed`.
- Live PostgreSQL persistence and API/session reload verified `evidence_text = "180 người"` for a real local grounded answer.
- Minimal Citation Selection focused unit verification passed with `17 passed in 0.19s`; live new-message runtime verification remains pending before final completion.
- Verified punctuation cleanup after pruning so removed redundant markers no longer leave malformed output such as `[1] .`.
- Verified focused mapping behavior preserves distinct evidence while allowing same-document/same-evidence redundancy removal.

#### Design constraints

- Regression/UAT questions are tests only and must never become runtime question-to-answer mappings.
- Citation deduplication must not be based on `document_id` alone; different evidence supporting different claims must remain available.


### Fixed

- Replaced document upload raw Department ID entry with a Department selector backed by `GET /api/v1/departments`, conditional scope validation, loading/empty/error/retry states, and safe validation copy.
- Replaced document permission raw Grantee ID entry with User and Department selectors backed by existing list APIs, stale-selection clearing when grantee type changes, cached display-name resolution, and safe grant-error copy.
- Extended the local deterministic UAT OpenAI-compatible provider to answer the current UAT leave follow-up and Nova Digital CEO questions from retrieved context.
- Restored project status/version metadata so TASK-035 remains not started and no Release Candidate version is marked by this UAT fix.

### Changed

- Documented that default development Compose keeps `LLM_ENABLED=false`, while `compose.uat.yaml` enables the local deterministic provider with `LLM_MODEL=uat-deterministic-model` and `LLM_OPENAI_BASE_URL=http://uat-llm:18080/v1`.

### Verified

- Verified default Compose keeps LLM disabled and UAT Compose enables only the local deterministic provider.
- Verified focused frontend selector tests, frontend typecheck/build, focused backend chat/grounding/citation/memory/streaming/permission/LLM provider tests, Docker UAT health, live deterministic chat, streaming, Ruff, format check, compileall, and security scan.
### Added

- Implemented TASK-034 Production Deployment & Observability with backend-only Prometheus metrics, request ID middleware, safe request latency logging, traceparent capture hooks, production runtime validation, and Docker secret-file configuration support.
- Added standalone `compose.prod.yaml`, `.env.production.example`, Nginx reverse proxy config, Prometheus scrape config, Grafana datasource/dashboard provisioning, and PostgreSQL/uploads backup-restore helper scripts.
- Added TASK-034 unit/API/integration tests for metrics, request IDs, logging safety, production config, reverse proxy settings, Prometheus/Grafana provisioning, backup/restore guardrails, and secret-file startup validation.
- Verified TASK-034 final acceptance: production and development Compose config/build/up/ps, production runtime health, reverse proxy, metrics safety, Celery worker ping, backup/restore, Redis/PostgreSQL failure recovery, Alembic, dependency audit, security scan, and regression suites passed.
- Implemented TASK-033 Analytics & Reporting with backend-only Admin analytics APIs under `/api/v1/admin/analytics` and report export under `/api/v1/admin/reports/export`.
- Added safe analytics schemas and `AdminAnalyticsService` for overview, chat, users, search, OCR, LLM, feedback, audit, and export aggregates using existing PostgreSQL rows.
- Added CSV and JSON report export while rejecting PDF export until safe backend PDF report infrastructure exists.
- Added TASK-033 unit/API integration tests for filters, RBAC, aggregate correctness, security non-disclosure, export, regression, and performance smoke.
- Implemented TASK-032 Admin Dashboard & System Monitoring with backend-only Admin monitoring APIs under /api/v1/admin.
- Added safe Admin health, providers, workers, queues, statistics, version, and system dashboard response schemas and service aggregation.
- Added TASK-032 unit and API integration tests for Admin RBAC, health subsystem coverage, provider safety, worker/queue reporting, statistics, version, and secret/content non-disclosure.

- Implemented TASK-031 Web Search Integration with backend-only internal-only, hybrid, and web-only source modes.
- Added `WebSearchProvider` abstraction, web search provider registry/manager, mock provider, Bing provider, DuckDuckGo provider, and Google Custom Search provider.
- Added web search configuration for enabled state, provider, max results, timeout, max content length, external-call allow flag, user agent, retries, endpoints, and provider credentials.
- Added intent detection for current/web questions and no-internal-hit fallback while preserving internal hybrid retrieval first in hybrid mode.
- Added web content and URL normalization to strip unsafe HTML/script/style/hidden/comment content, bound result content, and reject unsafe URLs.
- Added `CitationSourceType` and web citation persistence fields with migration `20260803_0010_add_web_search_citations`.
- Added Admin-only web search provider status and provider search-test endpoints.
- Added TASK-031 unit, API, streaming, and migration tests for web search, citation, provider failure, timeout/retry, and source-mode behavior.
- Initialized Phase 2 roadmap.
- Started TASK-026 Multi-LLM Provider Support.
- Completed TASK-026 recovery with missing-usage normalization, explicit provider connectivity health, remote OpenAI-compatible API key validation, and Docker runtime verification.
- Completed TASK-027 Streaming Chat with Server-Sent Events.
- Added a protected SSE chat endpoint, centralized SSE serializer/state machine, bounded heartbeat/stream timeout settings, and Docker streaming integration tests.
- Verified streaming preserves grounded-answer policy, citation validation, atomic final-message persistence, safe provider errors, cancellation cleanup, and the non-streaming Chat API.
- Added TASK-028 Frontend UI Foundation & Test Console to the roadmap.
- Completed TASK-029 Conversation Memory.
- Added `ConversationContextBuilder` for same-session memory loading, ordering, de-duplication, message-limit trimming, token-budget trimming, prompt-history formatting, and bounded retrieval-query construction.
- Added `CHAT_HISTORY_MAX_TOKENS` configuration alongside `CHAT_HISTORY_MAX_MESSAGES`.
- Updated grounded prompt construction to use SYSTEM policy, Conversation History, Retrieved Context, and Current Question while preserving grounded no-answer and citation policy.
- Added non-streaming and SSE streaming regressions for same-session Conversation Memory.
- Production configuration validation for environment mode, debug policy, placeholder secrets, database password, CORS, trusted hosts, request limits, database pool, Redis timeouts, rate limits, and Celery time limits.
- Configurable API docs policy.
- CORS middleware with explicit origin, method, header, and credentials configuration.
- Trusted-host enforcement.
- API security headers and HTTPS-only production HSTS behavior.
- Global request-size middleware with `413 REQUEST_TOO_LARGE` responses.
- Upload hardening error codes for file size, empty file, file type, PDF signature, and filename validation.
- Redis-backed fixed-window rate limiting for login, refresh, upload, chat messages, and feedback.
- Database pool and Redis timeout configuration.
- Celery soft/hard time-limit configuration.
- Safe generic unhandled-exception responses.
- Logging redaction for secrets and business-content fields.
- Docker Compose `no-new-privileges:true` runtime hardening for application services.
- Backup/restore documentation and release readiness checklist.
- TASK-025 hardening regression tests.
- GitHub Actions backend CI workflow.
- Python 3.12 CI setup with pip caching and `pyproject.toml` dependency installation.
- PostgreSQL pgvector and Redis CI service-container verification.
- Alembic CI migration, single-head, and current-head verification.
- Ruff lint and format checks in CI.
- Unit, API, integration, and marker pytest execution with combined coverage XML.
- CI security scan for `create_all`, pickle serialization, raw SQL interpolation, hardcoded secrets, production debug, and unsafe logging.
- Docker runtime build and Docker Compose config verification in CI.
- CI artifact upload for `coverage.xml`, pytest reports, and logs.
- Generated CI verification artifact ignores for local runs.
- Expanded append-only AuditLog coverage.
- Sanitized Audit event metadata.
- Audit events for selected authentication, administration, Document, Chat, and Feedback operations.
- Atomic success AuditLog persistence.
- Best-effort failure AuditLog persistence.
- Admin-only AuditLog report.
- Audit filters and stable pagination.
- Audit privacy and transaction tests.
- FeedbackRating enum.
- Feedback model and migration.
- Atomic per-message feedback upsert.
- Owner-only Assistant-message feedback.
- Manager Department-scoped Feedback report.
- Admin global Feedback report.
- Feedback pagination and filters.
- Feedback concurrency and privacy tests.
- Backend-managed LLM source markers.
- Strict citation-marker validation.
- Citation source mapping.
- Public citation-number normalization.
- Permission revalidation after LLM generation.
- MessageCitation model and migration.
- Server-generated citation excerpts.
- Atomic message and citation persistence.
- Citation-enriched Chat responses and history.
- Citation security and race-condition tests.
- LLMProvider abstraction.
- Configurable OpenAI-compatible LLM provider.
- Grounded Chat prompt builder.
- Permission-aware Hybrid Retrieval integration.
- Context-token budgeting.
- Recent Chat history prompting.
- Fixed no-answer behavior.
- No-answer sentinel handling.
- Atomic USER and ASSISTANT message persistence.
- Chat answer token and response-time tracking.
- Chat message submission API.
- ChatSession and ChatMessage models.
- PostgreSQL ChatMessageRole enum.
- Owner-only chat-session access.
- Chat-session create API.
- Chat-session list API.
- Chat-session detail and history API.
- Paginated chat-session and message-history queries.
- Internal chat-message persistence service.
- SYSTEM-message hiding.
- Chat ownership security tests.
- PostgreSQL full-text keyword retrieval.
- GIN full-text index for DocumentChunk text.
- Permission-aware keyword ranking.
- Exact identifier retrieval.
- Weighted Reciprocal Rank Fusion.
- Semantic and keyword candidate deduplication.
- Stable hybrid retrieval results.
- Hybrid permission-leakage tests.
- Real Vietnamese hybrid-retrieval tests.
- Semantic RetrievalService abstraction.
- Query embedding integration for retrieval.
- Permission-aware pgvector retrieval.
- READY-only Document filtering for retrieval.
- Soft-delete and archived-document exclusion during retrieval.
- Configurable retrieval top-k.
- Configurable relevance threshold.
- Stable typed RetrievalHit results.
- Permission leakage and real semantic-retrieval tests.
- Automatic Document processing enqueue after upload.
- End-to-end Celery Document-processing pipeline.
- PDF extraction integration.
- Page-aware chunking integration.
- Local embedding integration.
- Atomic DocumentChunk persistence.
- READY and FAILED Document transitions.
- Bounded pipeline retries.
- Processing idempotency and concurrent-claim protection.
- End-to-end worker and pipeline tests.
- EmbeddingProvider abstraction.
- Local Sentence Transformers embedding provider.
- Multilingual query and passage embeddings.
- Batch embedding and normalization.
- Embedding validation.
- DocumentChunk SQLAlchemy model.
- PostgreSQL pgvector extension.
- HNSW cosine vector index.
- Atomic chunk replacement.
- Embedding and pgvector tests.
- TokenCounter abstraction.
- Tiktoken token counter.
- Page-aware token chunker.
- Paragraph-first chunk splitting.
- Sentence splitting fallback.
- Token-window fallback.
- Configurable token overlap.
- Stable page metadata for chunks.
- Deterministic chunk SHA-256 checksums.
- Chunking unit and integration tests.
- TextExtractor abstraction.
- PyMuPDF PDF text extractor.
- Page-level text extraction.
- Unicode and whitespace normalization.
- PDF extraction result models.
- Encrypted PDF detection.
- Corrupted PDF handling.
- PDF page-limit validation.
- No-usable-text detection.
- PDF extraction unit and integration tests.
- Celery application.
- Redis broker and result backend configuration.
- Document-processing queue.
- Worker connectivity task.
- Document-processing task skeleton.
- Atomic Document processing claim.
- Document processing status transitions.
- Bounded task retries.
- Worker-specific async database handling.
- Celery unit and integration tests.
- Permission-aware Document listing.
- Reusable Document access filters.
- Document detail endpoint.
- Document status endpoint.
- Secure Document download.
- Document metadata update endpoint.
- Document soft-delete endpoint.
- Direct User and Department permission APIs.
- Department document-reference protection.
- Document access-control tests.
- FileStorage abstraction.
- Secure LocalFileStorage implementation.
- PDF multipart upload endpoint.
- Streaming upload size enforcement.
- PDF extension, MIME and signature validation.
- SHA-256 file checksum.
- UUID-based storage keys.
- Duplicate-document detection.
- Filesystem/database failure compensation.
- Document upload tests.

- Document status enum.
- Document access-scope enum.
- Document permission-level enum.
- Document SQLAlchemy model.
- Document permission SQLAlchemy model.
- Document access-scope database constraint.
- Exactly-one permission grantee constraint.
- Document and permission indexes.
- Document Alembic migration.
- Document model unit and integration tests.

- User administration APIs.
- Department administration APIs.
- Pagination, filtering and sorting.
- User soft deactivation.
- Refresh-token revocation on deactivation.
- Last active Admin protection.
- Basic audit-log model and migration.
- User and Department audit events.
- User and Department API tests.

- Generic role-based dependency factory.
- Admin-only authorization guard.
- Manager-or-Admin authorization guard.
- Department-scoped access policies.
- User management policies.
- Role assignment policies.
- RBAC unit and API dependency tests.
- JWT access token generation and validation.
- Opaque refresh token generation.
- Hashed refresh token persistence.
- Refresh token rotation.
- Login endpoint.
- Refresh endpoint.
- Logout endpoint.
- Current user endpoint.
- Authentication tests.
- Department SQLAlchemy model.
- User SQLAlchemy model.
- UserRole enum.
- User-Department relationship.
- Password hashing and verification helpers.
- User and Department Alembic migration.
- Development Admin seed command.
- User and Department model tests.
- Initial project documentation package.
- Product requirements.
- Architecture specification.
- Database design.
- API specification.
- Security and RBAC rules.
- RAG and document processing design.
- Roadmap and task breakdown.
- Async SQLAlchemy engine.
- Async database session factory.
- Declarative SQLAlchemy base.
- Async Alembic configuration.
- Database foundation baseline migration.
- Database readiness endpoint.
- Database readiness tests.

### Verified

- Verified TASK-033 final acceptance: focused unit/API integration suites, Admin/RBAC/Web Search regression, default backend regression, Ruff, format check, compileall, security scan, Alembic current/head/upgrade, Docker Compose config/build/up/ps, API/worker/PostgreSQL/Redis/migration runtime checks, Celery worker ping, and live Docker Admin analytics route RBAC smoke passed.

- Verified TASK-032 final acceptance: focused unit/API integration suites, RBAC/provider API regression, default backend regression, Ruff, format check, compileall, security scan, Alembic current/head/upgrade, Docker Compose config/build/up/ps, API/worker/PostgreSQL/Redis/migration/OCR runtime checks, Celery worker ping, and live Docker Admin monitoring endpoint smoke passed.

- Verified TASK-031 final Docker acceptance: Docker version/info, Compose config/build/up/ps, PostgreSQL, Redis, API, worker, one-shot migration exit 0, API health, and Alembic current/heads/upgrade head all passed with head `20260803_0010`.
- Verified TASK-031 final test acceptance: focused Web Search unit suite, Web Search admin API integration, chat/citation/streaming API integration, web citation migration integration, Conversation Memory integration, grounded answer citation/persistence integration, full hybrid retrieval integration, citation revalidation/message citation migration integration, and full default regression passed.
- Verified TASK-031 quality/security acceptance: Ruff check, Ruff format check, compileall, and security scan passed; runtime smoke covered internal-only disabled provider status, web-only/hybrid mock-provider paths, no-answer, SSE streaming, internal citation, and web citation source typing.
- Verified TASK-030 local gates: full unit suite, focused OCR suite, default non-integration suite, default API/integration selections, Ruff lint, Ruff format, security scan, compileall, and Alembic source head 20260722_0009.
- Attempted TASK-030 Docker/API/integration runtime verification; completion remains blocked by local Docker Desktop daemon unavailability and asyncpg connection timeout to the Docker-backed PostgreSQL endpoint.

- Verified TASK-029 focused unit, integration, API, and streaming regression suites for Conversation Memory, no-answer, grounding, citation, token-budget, message-limit, and same-session isolation behavior.
- Verified TASK-029 Docker build, Docker restart, healthy API/worker/Postgres/Redis, API readiness, host quality gates, runtime API `pip check`, default pytest, streaming integration marker, chat API integration, and focused conversation-memory integration regressions.
- Verified TASK-028 live UI acceptance recovery against the real local Docker frontend/backend stack with PostgreSQL, Redis, deterministic UAT LLM provider, idempotent UAT seed, live role workflows, upload-to-READY, permissions, SSE chat, citations, feedback, audit, responsive/accessibility smoke, frontend gates, mock E2E, live E2E, and backend regressions.
- Completed Docker/Python 3.12 runtime verification for TASK-026.
- Verified Multi-LLM providers, grounding, privacy, and LLM-disabled startup in Docker.
- Completed Docker runtime verification.
- Completed DB-backed hardening regression.
- Completed end-to-end release smoke test.
- Completed persistence and failure-recovery verification.

### Changed

- UAT overlay now runs `python -m app.scripts.seed_uat_data` before API/worker startup with fixed local-only test credentials for Admin, Manager, and Staff UAT accounts.

### Fixed

- Made UAT account seeding deterministic and idempotent across Docker rebuild/recreate/mode switching by adding a one-shot `uat-seed` service and repairing existing known UAT users in place.
- Fixed TASK-034.1 local Ollama SSE `STREAM_TIMEOUT` by separating provider timeout, stream max duration, and heartbeat budgets while preserving buffer-after-validation grounding.
- Disabled Ollama reasoning effort for local `qwen3:4b` requests where supported and stripped visible `<think>` blocks before citation validation.
- Fixed OCR configuration validation so maximum width, height, and pixel caps remain independent bounded limits.
- Fixed TASK-030 Ruff import ordering and formatting issues in OCR/document-processing code and tests.

- Fixed TASK-028 live acceptance blockers for `.example.test` UAT email validation, Admin user edit/reactivation controls, Department edit/delete controls, toast click interception, mobile drawer Escape handling, and feedback controls on completed live SSE answers.
- Released the Document download read transaction before streaming file bytes and kept download response metadata detached from ORM state.



### Added

- Implemented TASK-028 frontend console foundation with React, TypeScript, Vite, role-aware shell, authentication, typed API client, POST SSE chat client, documents, users, departments, feedback, audit logs, system status, and profile routes.
- Added UI documentation for Stitch workflow, Stitch screen prompts, design system, screen inventory, React Bits motion policy, frontend architecture, and frontend testing.
- Added controlled motion primitives for login background, chat spotlight, and waiting text with reduced-motion support.
- Added frontend lint, typecheck, Vitest, Playwright smoke E2E, production build, and optional Docker Compose frontend profile.

### TASK-034.1 In Progress

- Audited real/local LLM grounded runtime boundaries before implementation.
- Strengthened grounded prompt policy to require retrieved-context-only evidence, no unsupported inference, exact preservation of numbers/dates/names/conditions/exceptions, conflict reporting, and no approximate-to-exact conversion.
- Added a grounded-answer service guard so `ANSWERED` results without validated citations are rejected before persistence.
- Added focused unit tests for strict prompt requirements and invalid answered/no-citation rejection.
- Added a skipped-by-default `real_llm_acceptance` report validator and marker for manual real-provider acceptance.
- Created local ignored synthetic acceptance PDFs and report template under `artifacts/task-034-1/`.
- Documented deterministic UAT versus real LLM acceptance, local Ollama/LM Studio configuration, external-provider privacy implications, and current local runtime blockers.

### TASK-034.1 Runtime Status

- Docker Desktop, PostgreSQL, Redis, API, worker, and host Ollama `qwen3:4b` are reachable in the current local environment.
- Live SSE verification for Nova Digital CEO, CTO, and NovaAssist completed twice each with no `STREAM_TIMEOUT`.
- TASK-034.1 remains in progress until the full strict real-LLM matrix and manual claim report are complete.


#### RAG-H2.1 — Reranker Authority

- Fixed `_preserve_reranked_hit_order()` so reranker output remains authoritative over later prompt heuristic ranking.
- Added regression coverage for reranker-order preservation.
- Verified `61 passed`, `27 passed`, and `147 passed` across focused RAG/retrieval unit suites.
- Recorded runtime limitation: cross-encoder model is unavailable and falls back to alignment reranking.
- Recorded diagnostics limitation: API container currently has no `RAG_DIAGNOSTICS_ENABLED` environment variable.


#### Fixed — LLM_GENERATION_FAILED runtime incident

- Removed invalid `question=grounding_question` argument from `_draft_from_generation()` claim validation call.
- Root cause was a `NameError` caused by an incomplete H5.1 change, not an Ollama failure.
- Verified Ollama OpenAI-compatible `/v1/chat/completions` provider path independently.
- Regression verification: `61 passed` and `147 passed` focused suites.
- Live generation failure is resolved; RAG accuracy issue for salary lookup remains open.

#### Fixed — salary amount false NO_ANSWER

- Prevented generic quantity completeness checks from incorrectly handling `AMOUNT` salary questions.
- Prevented grade labels such as `N6 Head` from behaving like answer number/unit requirements.
- Preserved quantity regression behavior for genuine COUNT/DURATION/NUMBER questions.
- Added salary-band regression coverage.
- Verification: 63 grounded-answer tests passed; 149 focused combined tests passed.
- Live UAT: Head 65-110 million and Engineering Manager 42-70 million/month both pass with citations.
