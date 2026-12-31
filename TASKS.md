
# Implementation Tasks

## Before the demo of 2027-01-18 (owner, 2026-12-31)

One branch and one PR per task. Features stop at the end of 2027-01-10; what is late moves to after the demo.

- **Processing a failed document again, with a rate limit:** DONE (#201, #215).
- **Staff may only be given VIEW:** DONE, API and page (#214, #220).
- **Views apart from downloads in the audit log:** DONE, API and page (#217, #219).
- **A warning for a document code already in use:** DONE (#222).
- **A2, versions left out inside the query:** DONE, measured, the flag stays off (#218, #231).
- **A6, prompt injection check:** DONE, 2 of 8 commands still work (#221, #227, #230). Forged source boundaries: DONE (#225).
- **The interface with a real server and a fake model:** DONE (#229). Run it by hand before the build.
- **The prompts of the 171 dev questions against the demo tag:** DONE on `a2a6a6a`, equal. Left: again on the release branch.
- **Held-out v7, the procedure:** approved (#213, `docs/ops/heldout-v7.md`). Left: the script, Thịnh's review of it, and a first full rehearsal before 2027-01-10 that writes down the peak of RAM.
- **The build, the backup and the way back:** NOT STARTED, 2027-01-11 to 14 (`docs/ops/demo-2027-01-18-checklist.md`).
- **The interface test "rating icons", red now and then on CI:** cause found, a race in the test itself; the fix waits for review (#233).
- **SonarQube:** scan again now that #200 is merged. NOT STARTED.

### After the demo

- **Warn the uploader** when a document has sentences that look like commands to an AI (A6).
- **Web addresses in an answer:** only those of a list of allowed domains (A6).
- **Questions about an old version:** #204, left out of the build by DEC-070.
- **Table rows, the private part of the measurement:** waits for the owner (`docs/design/table-chunking.md`).
- **The PDF viewer of the browser has its own download button:** it saves the file the browser already has, so the audit log shows a view only.

## The label of a cited answer (owner, 2026-12-31)

- **"Có trích dẫn, hãy mở nguồn để kiểm tra" instead of "Đã xác minh nguồn":** DONE, #224, frontend only.

## Delete by permission (owner, 2026-12-31)

- **The document page shows "Xóa" only when `can_delete` is `true`:** DONE, #223, frontend only.
- **The steps for a failed document follow `can_delete`:** DONE, #226, frontend only.

## RAG evaluation (owner, 2026-12-28)

One branch and one PR per stage, each approved by the owner before the next. No change to `app/`.

- **Stage 1, Recall@k and MRR:** measured on a saved trace, `docs/eval/runs/retrieval-scores.md`. Left: the full unit suite, then the PR.
- **Stage 2, a scorecard:** NOT STARTED. One page from saved results; it refuses to set side by side numbers of two measurements or of two gradings (before and after DEC-067).
- **Stage 3, a retrieval check on pull requests, without an LLM:** NOT STARTED. The plan goes to the owner first; it reports only until the owner sets a threshold.
- **Stage 4, the summary:** NOT STARTED.

## Phase B on `main` (owner, 2026-12-25, DEC-066)

One branch and one PR per task, each approved by the owner before the next. No dev stack, eval or GPU from 22:00 on 2026-12-27 to the end of 2026-12-30.

- **Việc 0, pin the demo and reopen `main`:** DONE (#180, tag `demo-2026-12-30`).
- **Việc 1, documents:**
  - 1a, stuck documents: DONE (#186). For the UI session: a text for `DOCUMENT_PROCESSING_INTERRUPTED`.
  - 1b, tests of a changed `access_scope`: DONE, no leak (#181).
  - 1c, e5's 512-token limit: DONE as a measurement, no Vietnamese chunk is cut (#182).
  - A dead Redis blocked the API while it queued an upload or a chat question: DONE (#192). For the UI session: the POST stream of a chat question may now send a `snapshot` too (`API_SPEC.md`). The frontend already handles it; `docs/ui/BR-17-contract.md` does not say it.
  - The UAT seed's document in `PROCESSING`, which the sweep would process: DONE, removed from the seed (#193).
- **Việc 2, questions about a document with two versions:**
  - Diagnosis: DONE. It led to two fixes of the tools: the yes/no conclusion in the grader (DEC-067, #188) and the match of a trace to its item (#189).
  - Design: DONE, `docs/design/version-retrieval.md` (#190).
  - Part 1, look up the version that applies when retrieval missed it: DONE, `RAG_VERSION_COUNTERPART_ENABLED`, off (#191).
  - Part 2, swap the dropped passage for its twin: not built (owner). Decided again after Việc 3.
  - Part 3, questions about an old version: after 2026-12-30, below.
  - A version link no longer tells a reader that a hidden old version exists: DONE (#194).
- **Việc 3, questions typed without diacritics:** NOT STARTED. Offline options first. DEV3-058 and 059 belong to it.

### After 2026-12-30 (owner, 2026-12-26 and 27)

One branch and one PR each; the order is not set. Nothing here is started.

- **Version part 3,** questions about an old version or comparing two: `RAG_VERSION_QUESTION_ENABLED`, default `false` (`docs/design/version-retrieval.md`, part 3). Its flag needs questions from the test team before it is turned on.
- **Prompt hashes of the 171 dev questions on the dev stack,** `RAG_VERSION_COUNTERPART_ENABLED` off and on: retrieval only, no LLM. Ask the owner before the stack is started.
- **A note when the answer cites a document that has ended or is ARCHIVED:** own PR, own flag, default `false`.
  - With an end date, it names the date. An ARCHIVED document without one gets another sentence, never an invented date.
  - It comes from the metadata and carries the citation, like the DEC-044 note. The LLM does not write it.
  - The source line in the prompt says "in force" for an ARCHIVED document today: fix it in the same PR.
  - It never mentions a replacing version that the asker may not read.
  - It changes prompts, so it is measured on the dev sets under DEC-026 and DEC-067 before it is turned on.
- **A time limit for cancelling an answer and for reading one on,** when Redis accepts connections but does not answer. Left out of #192: such a request has no limit, but holds only itself.
- **Clean the old UAT sample from stacks seeded before #193:** rebuild the image, then delete "UAT Processing Placeholder" on the documents page (steps in #193). By hand; nothing deletes it by itself.
- **Tables in PDF files:** the four steps under "After 2026-12-30" in `docs/ops/pilot-known-limits.md` (#175): table rows first, then chunks cut at headings, the checks, and dev items for the three patterns.

## After the pilot (owner, 2026-12-18)

Order: T23, T07, T05, T06, T09, one GPU rental (T08 + T11), the checks for the UI, the analyses, T10. The pilot stack is not upgraded before T13 (2026-12-26).

- **T13, the final demo build:** DONE on 2026-12-21, ahead of its date, with `docs/ops/t13-demo-checklist.md` (#167, #168). Rebuilt the same day at `100148f` with the fixes #171-#173; frozen there by DEC-066. DEC-068 allows updates until the end of 2027-01-14. The next build comes from `main`, tag `demo-2027-01-18` (DEC-070).
- **T23 moves for the owner (DEC-060):** DONE: one moved citation in 44 dev runs; the owner judged it right, and the flag is on by default (#158).
- **Upload body limit (BR-19, second part):** DONE (PR). Reaches the pilot at T13.
- **BR-18, own rating in the history:** DONE (PR), backend. The UI sets the buttons from `my_feedback`.
- **BR-7, failure codes:** DONE for `error_code`, and the UI explains each code (#155); `stage` not done.
- **T10, clarifying questions:** trigger A built behind `RAG_CLARIFY_SUGGESTIONS_ENABLED`. Measured on the team's set: 10 of 24 against a bar of 17, so it stays off (DEC-064, #160). The buttons are in the UI (#156); `suggestions` reach `message.completed` and the snapshot (#154).
- **Session context (repeated and unrelated questions):** DONE (DEC-063). Gates 1 and 2 passed; `RAG_FOLLOW_UP_STRICT_CUES_ENABLED` is on by default (#157).
- **UI support:** Stop during retrieval works, and 👎 takes a note. CHECKED (PR, docs only).
- **T08 + T11, rental 4:** DONE (`docs/eval/runs/rental-4.md`, #164; held-out v6 lock #159). Claude Code wrote the v6 questions (corrected on 2026-12-31). L17 meets its rule and is on by default (#166) after the grader fix DEC-065 (#165).
- **T07, questions without diacritics:** measured in rental 4: fails rule 1c of DEC-062 in both jobs, so it stays off (DEC-061). Its code is not changed before 2026-12-30; the wrongly marked words are directions in `docs/eval/runs/rental-4.md`.
- **T09, operations:** DONE (PR): restart policy, `pilot-close.ps1`, the leak check on `.md`.
- **T06, feedback for a Manager:** DONE, backend: counts only. The page reads `GET /feedback/summary` (#150, UI session); the pilot gets it at T13.
- **T05, upload limits for the page:** DONE, backend. The page reads `GET /documents/upload-limits` (#150, UI session; BR-19).
- **T23b, a claim cited to the wrong source:** DONE, on by default (DEC-060, #158). Rental 4's replay moved no citation.
- **T23a, the cited page:** DONE (PR). At T13, reprocess the stored documents (`app.scripts.reprocess_documents`).

## Before the 2026-12-17 freeze (DEC-047, DEC-048) -- 2026-12-04

- **NEXT, in order:**
  1. **Item 1, reduced (DEC-048):** uncited sentences labelled "unverified" (`RAG_UNCITED_UNVERIFIED_ENABLED`). DONE (#92); on by default since DEC-050.
  2. **Item 2:** DONE as a measurement, kept off; no pull request for its code (`docs/eval/runs/dec047-items-1-2.md`).
  3. **The version item** (DEC-044, group E) with source metadata in the source block. DONE (#93) before its hard date 2026-12-14; on by default since DEC-050 (both on: corpus v3 dev 45 / 19 / 16 / 0).
  4. **Pilot stack `eaka-pilot`** (DEC-048 item 5), after the version item and ready before 2026-12-16: 10 accounts `p01`..`p10.pilot@example.test`, two access options for the owner to choose from, final check (matrix for the 10 accounts, 5 per 60 s login limit, `pilot_report.py`).
  - Each has its own flag, off by default until the owner decides (DEC-050 turned items 1 and the version item on).
  - Items 1 and 2 are measured in one batch (base / 1 / 2 / 1+2, 2 interleaved rounds).
  - UAT runs one configuration per job (DEC-048).
  - `repro_hv4_dev` is built from section 3 of the testers' 2026-11-28 report and run on its own stack. DONE (PR): 11 items; it reproduces HV4-F3, SEC06-F1 and HV4-F6, not F1, F2, F4, F5. Grader rule DEC-049.
- **Việc 7, failures by layer (priority 1 until 2026-12-17):**
  - Analysis DONE (PR): generation 19, retrieval 10, verification 10, grading 1, out of 40 items not correct (`docs/eval/runs/viec7-layer-analysis.md`).
  - The owner chose proposals 1 and 2b, the L6 output rule and the DEV3-014 gold fix (Việc 8).
- **Việc 8, accuracy step 1 (measured by 2026-12-15, owner decides 2026-12-16, freeze 2026-12-17):**
  - Code DONE (PR):
    - `RAG_ANSWER_PER_PART_ENABLED` and `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED`, both off;
    - the L6 output rule, no flag;
    - the 2b replay script;
    - DEC-051.
  - DEC-026 batch base / 1 / 2b / 1+2b, 2 interleaved rounds (`docs/eval/runs/viec8-accuracy.md`):
    - corpus v3 dev (both dates): DONE 2026-12-08. None of the three passes rule 2: false answers + wrong are 15 → 16 / 17 / 19.
    - the 6 dev sets and UAT on CI: DONE. Leaks 0; the dev sets are a tie by DEC-027.
    - repro_hv4_dev: DONE 2026-12-08. The output rule fixes RH-005 and RH-006; 1 turns RH-010 into a wrong answer.
  - Report by the owner's L1-L13 groups: DONE.
  - Owner's decision (DEC-052): no flag turned on; the pilot keeps base.
  - Output rule L6 on the pilot: DONE 2026-12-08.
    - PR #106 merged; `pilot.ps1 up` on `demo-6d3e1f5`;
    - `unless-stopped` set again;
    - `check -Quick` 32/32.
- **pgvector pinned (DEC-053), 2026-12-10:** `0.8.6-pg17` by digest in compose, CI and the release overlays.
  - DONE: CI on #110 pulled the pinned digest, and the two HNSW strict-xfail tests are xfail again.
  - Phase B: base on 0.8.6 against base on 1.0.0, on one VM, by DEC-026.
    - Seen on two VMs (rental 1 on 1.0.0, rental 2 on 0.8.6, default exact KNN): the same outcome on all 80 corpus v3 items, 10 of 11 repro items. Not a measurement: the stack was new as well.
- **Owner, 2026-12-10:** the pilot waits; accuracy work goes on on main. The freeze of 2026-12-17 covers only the pilot stack (no `up`).
- **Việc 9, the verification layer replayed offline (no LLM, no GPU):** DONE (PR), `docs/eval/runs/viec9-verification-replay.md`.
  - `replay_claims.py --rules`: every rule on every saved draft of the local base (Việc 8) and the rental 2 base, corpus v3 dev and `repro_hv4_dev`; the replay gives every recorded outcome and grade.
  - False blocks that cost an item, both machines: polarity 003, 034, 043; person lookup 045; numbers + person lookup 051; claim relevance 059 (0.777); no grounded signal RH-010, RH-011. Citation missing costs none (the retry answers right).
  - Four flags, off: `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`, `RAG_QUESTION_PERSON_CUES_ENABLED`, `RAG_NUMBERS_QUESTION_PREMISE_ENABLED`, `RAG_GROUNDING_WORD_PAIRS_ENABLED`. All four, replayed: corpus v3 +5 items per machine, repro +2, 0 wrong drafts let out.
  - Not done: 059 (one claim; the diacritics hypothesis needs the e5 model), and citing a draft with no marker (lets out 6 / 4 wrong drafts).
  - Hardened before any default is proposed (owner, 2026-12-10): the premise rule passes a question's number only when it meets every bound of its unit in the supporting sentence, with adversarial tests ("bằng", "tối đa", a range, a bare number, another row); polarity keeps a same-topic negation that shares exactly one content pair (right drafts share 0, wrong 1); person cues tell "AI" in a unit's name from a real "ai" question. Replay unchanged: +5 / +2, 0 let out.
  - DONE 2026-12-11, rental 3, two jobs: +5 corpus v3 and +2 repro, as replayed. The final configuration for held-out v5 (DEC-055); defaults stay off until v5.
- **Việc 10, retrieval metrics without the LLM:** prepared (PR), `docs/eval/runs/viec10-retrieval-plan.md`.
  - `retrieval_metrics.py`: gold rank in the top 20 and every required value in the prompt under each packing, from saved traces; `--rerank` for a cross-encoder.
  - (a) offline: 6 sources / 3 per document puts every value in the prompt for 56 / 55 corpus v3 items against 51 now (+001, 008, 021, 027 local, 039), and loses none; 3 items have a value in none of the 20. Corrected 2026-12-10: the first figures (46, 51 / 50, 8 items) matched group D items to their refusing twins.
  - DONE: settings, today's behaviour by default, with unit tests: (a) `RAG_SIMPLE_PROMPT_SOURCES` / `RAG_SIMPLE_CHUNKS_PER_DOCUMENT`, (b) `RAG_SIMPLE_RERANK_ENABLED` (DEC-025: measurement only), (c) `RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED`. `vm.sh` takes `<name>=<model>[,KEY=VALUE]...`, downloads the cross-encoder, and `restack` rebuilds the stacks for job 2.
  - DONE 2026-12-11, rental 3 (`docs/ops/cloud-eval.md`, "Rental 3 result"): a, b and c lose against base in both jobs and are dropped (DEC-055). Base differs from every other configuration in about 20 first drafts under identical prompts, in both jobs (DEC-056, `scripts/diagnostics/draft_identity.py`).
  - 2026-12-11, rental 3 started: job 1's first try was INFRA_ERROR on every item, so the owner ran it again. DONE (PR): the runner and `vm.sh` stop at the first INFRA_ERROR, record its HTTP status and error code, and `--resume` asks the item again.
- **Phase C, recall (values outside the top 20):** DEV3-004, 005, 007, on both machines; no packing or reranking of the 20 reaches them. Candidates: contextual chunk headers, an embedding fine-tune (`docs/design/embedding-finetune.md`). Corrected 2026-12-10: 047, 049, 051, 053, 055 were listed by a matching bug in `retrieval_metrics.py`; their item-document chunk is at rank 1-2.
  - DONE (PR, 2026-12-10): `RAG_CHUNK_CONTEXT_HEADER_ENABLED` (off; the worker embeds each chunk under "code | title | section"; text, keyword search and prompts unchanged), `EVAL_ABLATION=simple_trace.retrieval_only` (the simple path to its prompt, no LLM) and `vm.sh headers`.
  - DONE 2026-12-11, rental 3: headers bring no value into the top 20 and push 3 items out of it (58 of 64 against 61). Dropped (DEC-055). DEV3-004, 005, 007 remain: an embedding fine-tune is the remaining candidate.
- **Generation layer (rental 2 base), 2026-12-10:** DONE (PR), `docs/eval/runs/generation-layer-rental2.md`.
  - 16 items: retrieval in disguise 4 (DEV3-008, 009, 056, 079), L14 4 (010, 015, 031, 055), L1 1 (017), wrong table row or column 3 (077, 080, RH-002), no yes/no 1 (028), PARTIAL that does not name its gap or adds a detail 2 (074, 078), PARTIAL written as a refusal 1 (075), wrong version 0.
  - Fix 1, `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` (off): four gaps found without the LLM, then one retry with a hint, taken only if it passes validation, keeps every number and adds only quoted numbers. Offline, gaps on 7 of 14 accepted drafts graded not correct (5 generation: 017, 028, 031, 055, 074) and on 6 of 33 correct ones.
  - Fix 2 (list values, then write): proposal only.
  - DONE 2026-12-11, rental 3 as `g`: fixes DEV3-031 and 074, breaks RH-005 in both jobs. Dropped (DEC-055); fix 2 stays a proposal.
- **Held-out v5:** runbook ready, `docs/ops/heldout-v5.md`: on a rented VM, once, after the rental 3 decision; the test team encrypts the workbook to the VM's key and receives the results sealed to theirs; the owner gets counts and hardware. `vm.sh heldout`, `corpus_v3_dev.py import --id-prefix --count`.
  - DONE 2026-12-12: the test team sent the count (80), the sha256 and their X25519 `age1…`; `docs/eval/heldout-v5.lock` committed on top of the grader fixes (#120, #121), merged with a merge commit so the VM's commit keeps its hash.
  - First v5 rental 2026-12-12: postponed before held-out (NVIDIA packages upgraded mid-rental, `nvidia-smi` mismatch, `seal` stopped). Dev runs graded; all three runs drafted alike (DEC-056). `vm.sh` fixed: apt frozen and NVIDIA held in `setup`, a GPU check before decrypting and after each date in `heldout`, `seal` warns instead of stopping.
  - 2026-12-13: `docs/eval/heldout-v5.lock` committed again on top of #123 (only `frozen_at` changed), so the VM runs the fixed `vm.sh`; `c00d395` is superseded.
  - DONE 2026-12-13: held-out v5 ran (lock `da57040`): 61 / 12 / 7 / 0 / 0 of 80, automatic and official; read against dev `final2` 52 / 14 / 14 (DEC-056, case "place"). Report `docs/eval/heldout-v5-report.md`; v5 is spent (DEC-057).
  - DONE 2026-12-13: the test team's reading of the 19 wrong or false-refusal items found no grader error, so after reading the counts are 61 / 12 / 7 / 0 / 0. Two gold errors (HO5-024, HO5-044) cancel out. Their mechanisms are in the report and below in phase B.
  - DONE 2026-12-26: the test team read the conclusions of the 6 yes/no items graded correct (DEC-067). HO5-044 concludes nothing, so after this reading the counts are 60 / 12 / 8 / 0 / 0; the automatic 61 is not overwritten (`docs/eval/heldout-v5-report.md`).
  - **Correction, 2026-12-31 (owner):** Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers. Thịnh did the readings of 2026-12-13 and 2026-12-26 using Claude Code. The two gold errors are in the set that Claude Code wrote. No count changes.
  - The v5 rental runs dev in the order `final`, `base`, `final2` before held-out (DEC-056; owner, 2026-12-11): `final` first, with a cold cache, as held-out v5's questions will be. About 50-60 minutes.
  - DONE 2026-12-11: DEC-055's condition holds (no v9 wrong answer is a draft that base's validators block). The commands are in `docs/ops/heldout-v5-checklist.md`, with a lock template.
- **After held-out v5, the answer unit guard:** `answer_missing_requested_unit` (`RAG_ANSWER_UNIT_GUARD_ENABLED`, on) reads number words without diacritics, so "sau ngày" counts as a number of days and "bây giờ" as hours. The guard then passes an answer that gives no number; claim validation still runs after it. Known limitation, recorded 2026-12-12; strict-xfail test `test_answer_unit_guard_reads_number_words_with_diacritics`. Fix after v5 so the measured system does not change (owner, 2026-12-12).
- **Until the 2026-12-17 freeze (DEC-054, superseded for accuracy work by the owner on 2026-12-10):** until 2026-12-16 only:
  - the pilot check, `deploy\pilot\pilot.ps1 check -Quick -Matrix <corpus v3 dev yaml>`, from `C:\dev\eaka-pilot`. Not run on 2026-12-10: 0.72 GB of RAM free, under the 1 GB rule;
  - Docker Desktop autostart. Checked 2026-12-10: `AutoStart` is on, and after the 14:34 boot Docker Desktop started 32 s after the logon, and the pilot containers came back (`unless-stopped`). It starts only after a Windows logon;
  - readiness to support the pilot on 2026-12-17.
- **Phase B, defect catalog (DEC-054):**
  - **Priorities from held-out v5 (DEC-057, owner 2026-12-13):** group E (versions), group B (several documents), yes/no, person. Fixes are found and measured on the dev sets; no v5 item is seen.
  - DONE 2026-12-13 (DEC-058): DEC-055's four flags are on by default (`app/core/config.py`, `.env.example`). The pilot is updated to that commit by the owner before 2026-12-17 (`build`, `up`, `warmup`, `check -Quick -Matrix`; rollback to image `demo-6d3e1f5`).
  - Retrieval first: the 10 corpus v3 items that fail at retrieval are the same for all three models of rental 2 (groups L8, L9, L10).
  - **L15, a several-document item that calls the missing part "không có"** (like L1 and L9): the answer uses one source, then says the other part does not exist in the documents. From held-out v5's mechanisms (DEC-057, group B); no v5 item is used.
  - **L16, a percentage threshold compared wrongly.** From held-out v5's mechanisms (DEC-057).
  - **L17, an invented number that the validator lets through** (DEC-058; `tests/unit/test_invented_numbers_blocked.py`, strict xfail):
    - In an answer of two parts, a part whose number no source gives passes when the other part is supported: the claim validator reads the answer as one, and each part alone is CONTRADICTED.
    - A number the answer repeats from the question is checked only against the supporting sentence's bounds, not against the source's bound in another sentence.
    - This holds with the four Việc 9 flags off, on, and each one on alone. Held-out v5 reported one item with a number that no source gives (HO5-039, a mechanism only).
    - READY 2026-12-13 (DEC-059): the fix is behind `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, off. It checks every number against the cited sources and a number from the question against every cited band. Offline replay on 1,826 drafts: 0 correct items blocked wrongly, 1 wrong item blocked rightly (DEV3-023). Turn it on after the pilot, once a fresh dev run (flag on against off) confirms the 0. Known limits for the pilot report: `docs/ops/pilot-known-limits.md`.
  - **L14, a value left out when the item needs several:** DEV3-006, 040, 053. DEV3-041 left the group with DEC-067: its answers by the larger models are correct (`docs/eval/runs/grader-conclusion-regrade.md`).
    - Larger models do worse exactly here: `qwen3.5-text:9b` and `qwen3:14b` leave a value out on all 3, with every required value in the prompt, where 4B on the same VM is correct.
    - DEV3-040 is also in L1 (the local base leaves one of its two parts out).
- **Eval on a rented GPU:** `scripts/cloud/`, `docs/ops/cloud-eval.md`. The machine is EzyCloudX "DEV – AI" (RTX 5080 16 GB, 16,000 CP per hour).
  - (a) DONE, rental 1 on 2026-12-10: base was not reproduced item by item.
    - Cloud: 48 / 18 / 14 / 0; local: 46 / 19 / 15 / 0. The 4 items that differ are DEV3-040, 061, 076 and 077.
    - `repro_hv4_dev` is the same on all 11 items, and r1 and r2 are identical.
    - About 4 minutes per round.
  - (b) rental 2 DONE 2026-12-10, one job: `qwen3.5-text:9b` and `qwen3:14b` against the base of the same VM.
    - Neither wins by DEC-026: 9B has one false refusal more in total, and 14B five false answers + wrong more.
    - By DEC-027 a second job cannot change that. DEC-054: the model stays `qwen3.5-text:4b`, and rental 3 is not rented.
    - pgvector hypothesis rejected: on 0.8.6 the same 4 items differ from the local base as on rental 1.
- **2026-12-16:** the demo runs main with the approved flags; the matrix passes.
- **Pilot, 2026-12-17 to 23:**
  - Owner's smoke test, 2026-12-13, on the 10 accounts with DEC-058's flags: 10 of 10 logged in and got answers, 0 leaks. Three false refusals (SMK-1 to 3) and one person answer that names no approver (SMK-4); not fixed before the pilot, listed for the analysis after it in `docs/ops/pilot-known-limits.md`.
  - DONE (PR): stack `eaka-pilot`, 10 pilot accounts, `deploy/pilot/pilot.ps1` and its check (71/71 on 2026-12-04).
  - Access: Tailscale Funnel (DEC-050). `pilot-open.ps1` / `pilot-close.ps1` and `pilot.ps1 host | rotate | lock` DONE (#96).
  - UAT accounts on the pilot: `manager.uat` and `staff.uat` locked, `admin.uat` on its own 30-character password, applied again by `up` and checked by `check` (DEC-050, 2026-12-07). DONE (#98).
  - Check through Funnel, round 2: matrix progress and 300 s per answer, the stream timed through Funnel with a `Last-Event-ID` resume, `robots.txt` and `X-Robots-Tag`, the pilot week's logs in `PILOT_LOG_DIR` and "unusual access" in `pilot_report.py` (DEC-050). DONE (#99).
  - `check -Quick`, `check -Latency`, `pilot.ps1 warmup` run by `pilot-open.ps1` (DEC-050). DONE (#100).
  - `check -Quick` reads `PILOT_MATRIX_FILE` without `-Matrix`; a failed check while Funnel is open prints a reminder to run `pilot-close.ps1` (DEC-050). DONE (#101).
  - Owner's check through Funnel, 2026-12-07 03:05-03:07: `check -Base -Quick` 32/32, Funnel closed cleanly. Heartbeats through Funnel are still untested; the 2026-12-17 session is the first real test of long answers.
  - Pre-session checklist (RAM at least 1 GB free, no other stack, restart after a host reboot with `docker start` on six containers, never `up`) in DEMO.md. DONE (#102).
  - Restart policy `unless-stopped` on the six long-running pilot containers (`docker update`, 2026-12-07). DONE. Owner: turn on "Start Docker Desktop when you sign in" (DEMO.md).
  - Pilot frozen until 2026-12-17 (owner, 2026-12-07): blocking fixes only, and anything that needs `up` is reported to the owner first.
  - Pilot `.env`: `EMBEDDING_LOCAL_FILES_ONLY=true` (warmup checked with the Hub blocked), `LLM_OLLAMA_KEEP_ALIVE=3h`, one chat worker kept; Vietnamese values checked (`docs/ops/pilot-latency.md`). DONE, applied with `up` on 2026-12-07.
  - Owner: `pilot.ps1 host -Name <Funnel name>` + `up` before 2026-12-17, then open Funnel once for `check -Base <url> -Matrix <yaml>`.
  - After 2026-12-23: `pilot-close.ps1`, `pilot.ps1 lock`.
  - Before 2026-12-16: rebuild the pilot image from main with the approved flags, then `check -Matrix` again.
  - Do not recreate the `api` container.
  - The access logs go to `PILOT_LOG_DIR` (nginx and api, one file per UTC day, kept to 2026-12-31); `pilot.ps1 logs` still exports the api's console log each evening.
- **Later:**
  - **[Trung bình]** `/auth/refresh` limited per user or token instead of per IP. Behind Funnel or a NAT every client has the same address. Meanwhile the pilot sets `RATE_LIMIT_REFRESH_REQUESTS=60` in its `.env` (DEC-050).
  - A shared login ceiling per IP against password guessing over many accounts. It sits on top of the per-address + account limit, and has to allow for an office behind one NAT address.
  - After the pilot: items 4, 5, 6 and 7 of the design, and its attribution check.
## Pilot operations report -- 2026-12-03

- **DONE (PR):** `scripts/ops/pilot_report.py` gives counts, rates and latency for a date range, read from the database.
  - **Questions and answers:** questions, answers by outcome (ANSWERED / PARTIAL / NO_ANSWER), FAILED and CANCELLED by error code, latency p50/p95.
  - **Feedback:** ratings by type.
  - **403/404:** counted from the API access log, because the database does not record them.
  - **Never output:** a question, an answer, a feedback reason, a user or an address.
  - Intended for the 2026-12-17 to 23 pilot.
- **Later:**
  - `LOG_FORMAT` is declared in settings but nothing reads it.
  - If 403/404 should come from the database, record them there (a table and a migration).
  - A synchronous chat request that fails stores no message, so the report cannot count it.
## Verified label and attribution: design -- 2026-12-03

- **DONE (PR, design only, no code):** `docs/design/verified-label-and-attribution.md`.
  - **Covers:** SEC06-F1, HV4-F1 to F6, drafts uploaded ACTIVE, the two corpus v3 dev classes (questions in several parts, group F partial answers), and why the number to report comes from a new held-out v5.
  - **Order:** by corpus v3 dev items expected to be saved, with effort.
- **NEXT, owner:**
  - approve, and choose the items before the 2026-12-17 freeze (6 questions at the end of the design);
  - provide the testers' reproduction files for `repro_hv4_dev`.

## Corpus v3 dev set and baseline -- 2026-12-03

- **DONE (PR):**
  - The owner's 80-item set is kept outside the repo. `scripts/eval/corpus_v3_dev.py` imports, runs (one reference date per API start, checked on `/health/ready`) and grades it by the "Ra soat" rules; `question_leak.py add` fingerprints it.
  - Baseline on main `137c445`, 2 rounds, base vs unitless (`docs/design/corpus-v3-dev-baseline.md`).
    - Correct 38 vs 41, false refusals 24 vs 20, false answers + wrong 18 vs 19, leaks 0 vs 0.
    - No answer takes a confusable table cell.
- **DONE (2026-12-03, DEC-045):** `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` on by default, after the DEV3-047 gold correction (made after the results): base 38 / 24 / 18 / 0, unitless 42 / 20 / 18 / 0.
- **Seen:**
  - versions: 1 of 6 correct (DEV3-060 applies v2.1 before its date);
  - DEC-044 note: 0 of 2;
  - RBAC controls: 1 of 5 correct. These feed the [Cao] version-aware answers item and the answer-layer work.

## Tester findings 28c (update 2) -- 2026-11-29

- **DONE (PR):**
  - **FN-F1:** the demo keeps the `.env` rate limits (5 logins / 60 s), and `check_profile.py` reports `RATE_LIMIT_*` too.
    - On the demo: the 6th wrong login in 60 s gets 429.
    - `check_demo.py` and the seed wait out a 429 instead of raising the limit: matrix 60/60.
  - **Login timing:** a login with an unknown email now verifies a password against a dummy hash. Wrong-password median, 50 logins each, existing vs unknown email: 116 vs 14 ms before, 146 vs 142 ms after.
  - **SEC06-F2:** a question over `RETRIEVAL_MAX_QUERY_CHARACTERS` (4000) gets 422 `VALIDATION_ERROR` (`content`, `TOO_LONG`) on both chat endpoints, not 503. Retrieval failures are logged at WARNING.
  - **Semgrep:** `nosemgrep` with reasons for the 9 verified false positives; `scripts/test/semgrep.sh` runs with `--timeout 60`.
- **Seen, not changed:** section 2 of `TESTING_STRATEGY.md` has mis-encoded Vietnamese (25 characters, from before this work).
- **DONE (2026-12-03, PR), [Cao] login rate limit per client, not per proxy** (owner, 2026-11-30). Login counts per client address + hashed email. The client address stays uvicorn's (`FORWARDED_ALLOW_IPS`); the edge nginx now overwrites `X-Forwarded-For`, because production's `*` made uvicorn take the left-most, client-written entry.
  - Today `anonymous_identity` counts by `request.client.host`. Behind the frontend nginx (and the production reverse proxy) that is the proxy's address, shared by every user.
  - **Risk (DoS on production):** one person who types a wrong password 5 times locks every user out of login for 60 s. Anyone can do it on purpose, without an account.
  - **Fix:** take the client address from `X-Forwarded-For` only when the request comes from a trusted proxy (a configured list), and count by client address + email. A wrong password for one account then leaves the others alone.
  - Test: 5 wrong logins for one email from one client do not block another email or another client, and an `X-Forwarded-For` from an untrusted peer is ignored.

## BR-17: answers of the streaming chat run in the background -- 2026-11-29

- **DONE (PR #78, merged `2c4f5d4`; DEC-043 accepted):**
  - ADR 0006 and DEC-043: Celery queue `chat` with its own `chat-worker`, events in the Redis Stream `chat:msg:{message_id}`, message status `PENDING -> STREAMING -> COMPLETED | FAILED | CANCELLED` (migration `20261129_0015`).
  - `POST .../messages/stream` stores the pair before it streams and only relays events; `GET /chat/messages/{id}/events` (resume, `snapshot`), `GET /chat/active`, `POST /chat/messages/{id}/cancel`. Owner only, 404 otherwise; one running answer per user (409).
  - The synchronous `POST .../messages` (eval) is unchanged.
  - Compose: `chat-worker` in `compose.yaml`, `compose.prod.yaml`, the UAT and corpus V2 overlays and the demo; the production nginx treats the resume endpoint as SSE.
  - UI contract: `docs/ui/BR-17-contract.md`.
  - Parity test `tests/api/test_chat_path_parity.py`. UAT, the branch against main in 2 rounds: false answers + wrong values 9 vs 11 and 8 vs 9; no stable change.
- **After the merge, done (2026-11-29):**
  - Corpus v3 smoke on `eaka-corpusv3`: dumped first, then main images, volumes kept; same results as before BR-17, through either path.
  - Demo reset on main `2c4f5d4`: 59/59, peak 2877 MiB.
  - The demo stays up for the UI session's Playwright run.
  - After PR #80 (UI, `b961085`): demo rebuilt and reset on main (the live Playwright run had left 5 test documents), `check_demo.py --matrix` 59/59, peak 2783 MiB. `DEMO.md` step 2 shows the background answer: leave for Tài liệu, the toast "Đã có câu trả lời", back to the session.
- **NEXT, UI session:** use `?include_status=true`, resume with `/chat/active` + `events`, cancel with the endpoint (contract sections 2 and 9).
- **Later (owner: not now):**
  - A lease per worker before running more than one `chat-worker` container (the start-up sweep assumes one).
  - The admin monitoring still reports `LLM_STREAM_MAX_DURATION_SECONDS`, which no longer bounds the stream.
  - Memory: the chat worker holds its own e5-small (about 0.85 GiB once it has answered), next to the api's copy.
  - UI: the chat page does not yet resume the SSE by itself when the network drops mid-answer (the backend supports it: `GET /chat/messages/{id}/events` with `Last-Event-ID`, BR-17 contract section 4).

## Numbers in bare table cells (corpus v3 controls) -- 2026-11-29

- **DONE:**
  - Diagnosed the 6 corpus v3 controls that got NO_ANSWER: the simple mode number check took any word after a number for its unit, so a table cell under a unit header contradicted the right value. Hypotheses (a)-(e) ruled out (`docs/design/unitless-evidence-numbers.md`); the as-of date plays no part.
  - `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` (off by default) and 7 unit tests with made-up text.
  - Measured on the 7 dev sets in 2 rounds (16 jobs): leaks 0, no set up in false answers + wrong values, `natural_dev_v1` one false refusal fewer in both rounds. Corpus v3 controls 7/7 with the flag.
- **Owner, 2026-11-29: the flag stays off; no DEC entry yet.**
  - The measured sets hold almost no table of numbers, where the change loosens the check.
  - The risk not yet measured: a value from the wrong cell next to the right one (the ceiling instead of the median of the same grade, the next grade, another year's column) passes, because that number is in the source.
- **NEXT:** decide the default after measuring on the corpus v3 dev set, whose "table of numbers" group covers that risk (rule in `docs/design/unitless-evidence-numbers.md`, "Điều kiện bật mặc định"). Group D confirms the change too.
- **[Low]** Find why the offline pre-check (the DEC-042 `base` traces) predicted that only UAT sentences change, while in the measurement ND-018 changed and UAT did not.

## Corpus v3 -- 2026-11-28

- **DONE:**
  - `eval-data/corpus-v3/`: the owner's 14 PDFs, `manifest.json`, `MAPPING.md`, `SHA256SUMS`, `README.md`, and `src/` (markdown, `build.py`, `stamp.py`). No secret: e-mails are `@novadigital.example`, the PDF metadata names only the producer (pypdf), and no question or test box is in the sources.
  - `MAPPING.md` keeps the table of values for writing gold outside the repo, in the owner's folder only (owner, after PR #74). `corpus-v3/README.md` says so.
  - Access (owner, after PR #74):
    - ND-COMP-001 is PRIVATE with grants by name (HR Compensation, N5 managers, CEO, CHRO, Payroll), not DEPARTMENT for all of HR.
    - ND-HR-010 also names CHRO.
    - Edited in the repo `manifest.json`, because the owner's folder copy was unchanged; SHA256SUMS recomputed. The owner copies the repo version back.
  - `scripts/eval/bootstrap_corpus_v3.py` loads by the manifest's visibility and grants labels, with 6 departments and 10 accounts (`V3_<KEY>_PASSWORD`).
    - It updates a loaded document to the manifest (ND-COMP-001 went DEPARTMENT -> PRIVATE in place).
    - It checks every account's list against the manifest and against ND-ORG-001 section 7.
  - On the separate stack `eaka-corpusv3`:
    - 14/14 READY; the 10-account matrix matches both.
    - The 2 leak probes for all 10 accounts: 13 negatives with no citation and no forbidden text.
    - Retrieval-level trace: 20/20 pairs conclusive.
  - `EVAL_AS_OF_DATE` (eval stacks only, unset by default, refused in production):
    - version ranking uses it instead of the system date;
    - `GET /health/ready` reports it, and every eval run records it (`reranker_check.py`);
    - `scripts/eval/compose.corpus-v3-eval.yaml` defaults it to 2026-12-15.
- **NEXT, [Cao] version-aware answers** (not done; behind a flag, measured on the corpus v3 dev set; after BR-17). The rules are DEC-044 (owner, 2026-11-29):
  - A not-yet-effective ACTIVE document that replaces nothing in force (ND-EXEC-001) is answered from before its `effective_from`, with the note "chưa hiệu lực, áp dụng từ <ngày>"; no note from that date on.
  - A document that replaces a version in force (ND-HR-003 2.1) does not answer before its `effective_from`: the old version does; mentioning the coming change is optional.
  - Put `document_version`, `effective_from` and `effective_to` into the prompt context of each source.
  - Prefer the version in effect on the question's date (the as-of date on eval).
  - When a replacing version takes effect later, also state the change and its date.
  - Never use a version-history row as the main source.
  - Today the date does little:
    - authority (`app/retrieval/authority.py`) only breaks exact score ties, after the cosine distance and the keyword rank;
    - on the remote-work question the 2026-12-15 and the 2027-01-15 dates swap only the tied page 4 chunks of 2.0 and 2.1;
    - the prompt order and the answer stay the same: the 2.1 change-history row, page 6.
- **NEXT, answer quality on corpus v3** (with the dev set, after the owner approves it):
  - Of the 7 leak-probe controls, only the CHRO on EXEC-2027-R7 got an answer. The other 6 got NO_ANSWER while their document's chunks reached the prompt, so the refusal comes from the answer layers.
    Diagnosed and fixed behind `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` (top section).
- **Owner:** copy `eval-data/corpus-v3/manifest.json` from the repo to the corpus folder.
- **Left on the machine:**
  - The stack `eaka-corpusv3`, down, with its 4 volumes, at revision `20261129_0015` since 2026-11-29. Its next `up` uses the current main images (`demo-b961085`); `demo-2c4f5d4` is deleted.
    - A dump from before that is in `Claude outputs\corpus-v3-2026-11-28\db\` (outside the repo).
  - The worktree `C:\dev\eaka-v3stack`, detached at `2c4f5d4`, whose `.env` belongs to those volumes.
  - User environment variables `EAKA_V3_{HR,MANAGER,STAFF,OTHER,LEGAL,CEO,PAYROLL,HIRING,INVESTIGATOR,CHRO}_PASSWORD`.

## Tester findings of 2026-11-27 -- 2026-11-28

- **DONE:**
  - TC-SEC-08: the frontend nginx answers only `localhost`, `127.0.0.1` and `FRONTEND_SERVER_NAMES`. Any other Host gets 444 (a `default_server`), and `absolute_redirect off` keeps every `Location` relative. `check_demo.py` checks both.
  - Every GitHub action in `ci.yml`, `eval.yml`, `heldout-v2.yml` and `heldout-v3.yml` is pinned to a commit SHA, as in `frontend-ci.yml`.
  - `.semgrepignore`: `docs/eval/` and `tests/acceptance/*held*` are excluded; `tests/` is scanned otherwise.
  - M1/L3: `deploy/demo/check_profile.py`, run by `check_demo.py`, fails when a `RAG_*` flag or the model differs from main's default. `DEPLOYMENT.md` 1.1 names the demo stack as the reference deployment and retires the old development stack, which is kept.
  - Production nginx: the same TC-SEC-08 fix. `deploy/nginx/templates/default.conf.template` (was `conf.d/app.conf`) answers only `localhost`, `127.0.0.1` and `PROXY_SERVER_NAMES`, with a 444 `default_server` and `absolute_redirect off`.
  - `demo.ps1` refuses a `.env` without the line `EAKA_PROFILE=demo` (written by `init`), so it can no longer run the demo volumes with the dev `.env`.
- **NEXT, [Medium] Recalibrate for `qwen3.5-text:4b` on a corpus v3 calibration set** (not UAT, never held-out), with the rule written before measuring:
  - `RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY` (0.78): it was calibrated on `qwen2.5:3b` drafts of 5 dev sets (`docs/design/simple-answer-mode.md`, 109 positive and 39 negative drafts). With 4B (DEC-042 base run) the lowest claim cosine is 0.741 on UAT, 0.780 on false_refusal_v2 and 0.786 on natural_dev_v1, so the margin is gone.
  - `LLM_TOKEN_ESTIMATE_RATIO` (0.99): it was calibrated on 36 Ollama calls (PROMPT 4) with another model. With 4B, every long prompt logs `USAGE_BELOW_ESTIMATE`: 112 of 114 UAT drafts and 27 of 27 natural_dev_v1 drafts.
- **DONE (2026-11-28, owner-approved):** eaka-demo reset from the new demo clone `C:\dev\eaka-demo\repo` (commit `9429f97`, images `demo-9429f97`).
  - The 14th document (uploaded 2026-11-27 13:02 UTC) is gone: the API lists exactly the 13 demo documents, all READY, and the 4 demo logins work.
  - The old `C:\dev\eaka-demo\demo.ps1` and `src` are renamed to `demo.ps1.old` and `src_old_2026-11-28`, not deleted.
- **Owner, before the next demo** (after closing other applications; the reset's `warmup` was stopped on low memory, 0.4 of 7.8 GB free): in `C:\dev\eaka-demo\repo`, `demo.ps1 up`, `demo.ps1 warmup`, then `python deploy\demo\check_demo.py --matrix`, expected 59/59.
- **NEXT, [Medium] Dev sets outside UAT for yes/no, PERSON and TIME questions.**
  - In the DEC-042 base run, YES_NO is 23 UAT items against 7 in natural_dev_v1 and 1 each in false_refusal v1 and v2; TIME, TIME_RANGE, YEAR, COUNT and TIMELINE are UAT only.
  - The validator branches for these types fire on UAT only: 8 return points of `_validate_answer_against_evidence`, 86 branch arcs.
  - Add items of these types to a dev set (corpus v3), dev only. Per DEC-041, UAT stays a regression suite.

## Demo from a fresh clone -- 2026-11-28

- **DONE:**
  - The demo tooling moved into the repo, `deploy/demo/`: `demo.ps1` (with new `init`, `build`, `questions`), `compose.demo.yaml`, `seed_demo.py`, `check_demo.py`. No secret, and dev-set ids only.
  - `DEMO.md` "Chạy từ bản clone mới".
  - Tried from a fresh GitHub clone of `a4add79`, as project `eaka-democlone`: init, build, up, seed (13 READY), warmup, `check_demo.py --matrix` 47/47.
- **NEXT (owner):** move the tag `test-2026-11-27` to the merge commit of this change.
- **DONE (owner approved, 2026-11-28):** the test project's leftovers are deleted: the `eaka-democlone_*` volumes, `C:\dev\eaka-clonetest`, its build log, and the `demo-a4add79` images.
- Not tried: a cold image build on a machine with no Docker cache, `init` creating the passwords (they already existed here), and building `qwen3.5-text:4b` (the model already existed).

## BR-16 (not done) -- 2026-11-27

- **NEXT, [Low] BR-16:** an evidence span stops where the evidence text stops, often at the end of a PDF line ("được phê" instead of "được phê duyệt.").
  - Extend the last span to the end of its sentence inside the excerpt (display only, `evidence_spans`).
  - Do it together with the corpus v3 extraction normalisation (Symbol characters, chunk overlap at word boundaries), because that changes where PDF lines break.

## BR-15 evidence_spans -- 2026-11-27

- **DONE:**
  - every citation has `evidence_spans` (`[{start, end}]` in its excerpt), computed on read (`app/citations/excerpt.py`, `app/schemas/chat.py`), so the UI can highlight evidence that skips a heading;
  - display only; `evidence_text` kept;
  - API_SPEC §8A; answered in `docs/ui/backend-requests.md`.
- **NEXT:** the UI session switches `CitationPanel` to `evidence_spans`, keeping the string match as the fallback.

## BR-13, BR-14 (narrow), demo reset -- 2026-11-27

- **DONE:**
  - **BR-13:** the demo frontend is built same-origin (`VITE_API_BASE_URL=""`, with PR #63's `config.ts`). `deploy/frontend/Dockerfile` requires the arg to be set, not non-empty. Login works through both `localhost:18480` and `127.0.0.1:18480`.
  - **BR-14, display only** (`app/citations/excerpt.py`):
    - citation `excerpt` and `evidence_text` map Symbol/Wingdings PUA code points (U+F000-U+F0FF) to "•";
    - a later TEXT chunk that opens with the previous chunk's token overlap (`starts_mid_word`) loses its partial first word behind "…";
    - chunks, embeddings, retrieval, prompts and validation are unchanged.
  - **`demo.ps1 reset`:** asks for "reset demo", then deletes only the `eaka-demo` data volumes (postgres, redis, uploads), then up, seed and warmup. DEMO.md says to run it right before a demo.
  - **Demo API memory:** the peak reached the 1200m limit in the live test (1200 MiB > 1.1 GiB), so the limit is now 1536m.
- **NEXT:**
  - **[Medium]** Normalise Symbol/Wingdings PUA characters at extraction, so chunks and embeddings get "•" too, then reprocess. Do it together with corpus v3 (a re-ingestion changes chunk text, so it needs the eval baselines measured again).
  - **[Low]** Chunk overlap starts mid-word: the excerpt hides it, but the prompt still begins with a fragment. Consider snapping the overlap to a word boundary in the chunker, also with corpus v3.

## Demo stack eaka-demo -- 2026-11-27

- **DONE:**
  - `deploy/frontend/Dockerfile` + `nginx.conf`: the SPA served by nginx, with `/api/` and `/health/` proxied to the API on the same origin. SSE is unbuffered and uncompressed, with a 300 s read timeout; app routes fall back to `index.html`.
  - `DEMO.md`: hardware, commands, accounts (emails only), a 5-7 minute script by role (question IDs from the dev sets), what to do when the first question is slow.
  - The stack itself lives outside the repo in `C:\dev\eaka-demo`. Its checks through 18480 pass:
    - health, login of the 4 accounts, SSE to `message.completed`, PDF preview inline;
    - DEPARTMENT documents hidden from the other department;
    - no leak in the question x role matrix.
- **NEXT:**
  - **[Low]** Delete the `eaka-smoke_*` volumes once the owner approves. The smoke stack is stopped, and the demo copied its e5 cache.
  - ~~Relative API base URL for the UI session~~: done as BR-13 (section above).
  - ~~Demo API memory~~: done (section above), the limit is now 1.5 GiB.

## 2a confirmation under DEC-027: not accepted -- 2026-11-26

- **DONE:**
  - DEC-042 amended after its result: false answers + wrong values must not rise on any set. Under it 2a passes, 1 and 2a+1 fail.
  - The two-round confirmation of 2a: in round 2, false answers + wrong values on UAT went up by 1 (10 > 9), so **2a is not accepted**.
  - `RAG_PROMPT_CHUNK_SELECTION` stays `rrf` by default; no DEC-043.
  - Round 1's UAT job hit the job time limit twice (the runner was slow), so `2a` there is incomplete.
  - Details in `DECISIONS.md` DEC-042.
- **NEXT:**
  - **[High]** The five guard sets cannot tell configurations apart: their documents are short, so every DEC-042 configuration equalled base there. A guard dev set is needed with long documents and several chunks per document, tied to corpus v3.
  - **[Medium]** Validator v2:
    - bind a value to its own row or subject (the Q097 and ND-015 kind);
    - find why the on-call items cite ND-HR-005 instead of ND-HR-003 (Q030, Q037);
    - `_answer_has_grounded_signal` counts only words of 4+ letters (Q029).
  - **[Medium]** Logout must revoke the whole refresh-token family (not done):
    - today `AuthService.logout` revokes only the token it is given, and `refresh` rotates without linking the new token to the old one;
    - so a refresh in flight at logout issues a new token that the client drops but that stays valid until it expires: `REFRESH_TOKEN_EXPIRE_DAYS`, default 7 days (access token 15 minutes);
    - needs a family link on `refresh_tokens` (a migration), revoked as a whole on logout.
  - **[Low]** s3t does not use the reranker to rank (the prompt takes the RRF order). Consider a real reranker when the hardware allows.
  - **[Low]** The UAT job (100 items × 2 configurations) can exceed the 340-minute limit on a slow runner. Split UAT across jobs when a configuration runs alone for long.

## Refusal fixes measured (DEC-042) -- 2026-11-24

- **DONE, flags off:**
  - `RAG_PROMPT_CHUNK_SELECTION` (2a `per_document_3`, 2b `lexical`);
  - `RAG_VALIDATOR_V2_ENABLED` (the corrected rules and the value presence check).
- **Measured** on the 7 dev sets × 6 configurations. Under the rule registered before measuring:
  - accepted: 2a, 1 and 2a+1;
  - rejected: 2b.
  - No guard set moved under any configuration, so they are no evidence for either direction.
  - Details and item IDs in `DECISIONS.md` DEC-042.
- **WAITING FOR OWNER:** which, if any, becomes the default.
  - Proposal: 2a.
  - Not 1 yet: it brings 3 more false answers + wrong values on natural + UAT, including a value of another row of the cited chunk.
- **NEXT if 1 is pursued:**
  - bind a value to the row it belongs to (the Q097 / ND-015 kind);
  - find why the model cites ND-HR-005 for the on-call items (Q030, Q037).
- **Correction to the PHA 2 table below:** Q029 is decided by `_answer_has_grounded_signal` (words of 4+ letters only), not by `_yes_no_evidence_has_required_anchor`.

## Shared-layer refusals diagnosed (dev sets only) -- 2026-11-22

- **DONE:** the 28 cases of priority 1 (below, "Order of the next work -- 2026-11-20") traced on
  main + eval-only diagnostics (branch `diag/refusal-trace`), s3t, 2 runs each, identical in both:
  UAT run 45021071406, `natural_dev_v1` run 45021074583. `simple_trace` now records one summary
  per question (retrieval count, the prompt's chunks with scores, gold ranks, every LLM attempt);
  `scripts/diagnostics/refusal_classes.py` classifies with rules fixed before the run.
- **Every case reached the LLM** with 5 sources from 50 retrieved chunks; no pre-LLM gate refused
  any. The eval reranker is heuristic (no scores), so the prompt takes the hybrid (RRF) order.

  | Class | Cases | Evidence |
  |---|---|---|
  | answered in this batch (both runs) | Q039 Q064 | - |
  | **retrieval miss: gold document in the prompt, gold chunk not** | Q003 Q006 Q042 Q048 Q075 ND-008 ND-009 | gold chunk ranked 3-4, cut by the 2-chunks-per-document limit (two other chunks of the same document come first) |
  | same | Q031 Q063 | gold chunk ranked 6 (Q031 by the per-document limit, Q063 by the top 5) |
  | same | Q001 Q007 Q093 | gold chunk ranked 9-13 |
  | gate blocked although the right document | - | (Q031 ended on `claim_irrelevant` but its gold chunk was not in the prompt) |
  | **LLM refused** (gold chunk in the prompt, ranked 1-2) | Q026 Q071 Q080 ND-003 ND-007 | `refusal_text` (absence sentences only); Q026 and ND-007 refused only at the retry after the validator rejected the first draft |
  | **validator rejected, draft right** | Q029 Q030 Q033 Q037 ND-006 Q086 ND-018 | rules: `_passive_action_polarity_is_contradicted` (Q030 Q037), `_polarity_is_contradicted` (Q033), `_yes_no_evidence_has_required_anchor` (Q029), `_scoped_policy_yes_no_status` (ND-006), `_conditional_allowance_yes_no_status` (Q086), `_numbers_are_contradicted` (ND-018) |
  | **validator rejected, model wrong** | Q096 Q097 | Q096 answers another topic (the reference value is not in the prompt); Q097 states a wrong rate: that sentence was SUPPORTED, the rejection came from the polarity rule on its right sentence |

  The 12 retrieval misses end on `refusal_text` (8), `claim_insufficient` (2),
  `claim_contradicted` (1), `claim_irrelevant` (1); in Q042 the reference value is in the prompt
  anyway (from another chunk). Validator verdicts: by values for Q086 Q096 Q097 ND-018, by reading
  the draft against the reference for the others.
- **NEXT, owner decision (not fixed): one of**
  1. **Prompt chunk selection:** let a third chunk of a document in (or rank chunks within a
     document) in `_simple_select_hits`; targets the 7 cases at rank 3-4. Risk: rbac none (it only
     chooses among permission-filtered hits); false_answer can rise (more same-document
     distractors, e.g. neighbouring table rows); longer prompts (GPU latency).
  2. **Validator rules in simple mode:** fix the misfires of the polarity, yes/no-status and
     number-range rules; targets the 7 right drafts. Risk: false_answer, the largest: Q097 shows a
     wrong value passing as SUPPORTED, so relaxing polarity alone would answer it wrongly; the
     value check must hold first. rbac none (citations are still revalidated).
  3. **Model refusals:** the absence-sentence prompt and the retry instruction (2 of 5 refused only
     at the retry). Risk: false_answer on items that must be refused (false_refusal, relevance,
     rbac deny items: an answer from a neighbouring permitted document); rbac leak none (the prompt
     holds permitted chunks only).

## Chat cache audit -- 2026-11-22

- **DONE:** no backend cache crosses users or outlives a revoked grant (`SECURITY.md`, "Chat path
  caches"); regression test `tests/api/test_chat_permission_isolation.py`.
- **HANDED TO THE UI SESSION (PR #42):** **[High]** clear the React Query cache on logout and
  login; until then a second account on the same browser tab can be shown the first one's cached
  data.

## GPU latency of the default measured (DEC-041) -- 2026-11-22

- **DONE:** LLM time per question on the GTX 1650 (p50 18.4 s, p95 25.5 s, first request 23.8 s,
  33/33 layers on the GPU); hardware recommendation in `DEPLOYMENT.md` 3.3.
- **NOT MEASURED:** end to end on the owner's machine. RAM available stayed below 2 GB with only
  the smoke stack and Ollama running; it needs a host with more RAM.

## UI backend requests BR-10, BR-11, BR-12 -- 2026-11-21

- **DONE** (answers in `docs/ui/backend-responses-10-12.md`, for the UI session to merge into
  `docs/ui/backend-requests.md`):
  - BR-10: `422` `details` as `[{field, code, message}]` with stable codes.
  - BR-11: `actor_full_name` and `target_label` on the AuditLog report, Admin only.
  - BR-12: `break_after` on each answer segment.

## UI backend requests: owner follow-up -- 2026-11-20

- **DONE:** search by `document_code`; answer `segments` (migration `20261120_0014`); BR-4 option
  (a): other users' and Departments' names for Admin only (keys left out otherwise),
  `uploaded_by_me` for every viewer (`RBAC.md`).
- **NEXT (not started):**
  - **[Medium]** Recognising unverified segments rests on 3 phrases (a heuristic, shared by s1 and
    `segments`): consider having the model return structured output instead (which sentence is a
    claim, which part is unverified). Measure on the dev sets only.

## UI backend requests answered -- 2026-11-20

- **DONE** (`docs/ui/backend-requests.md`, "Đã nhận từ backend"; `API_SPEC.md`):
  - BR-1: version fields, Manager upload rules and errors documented (no code change).
  - BR-3: `grounding_status` stored per assistant message (migration `20261120_0013`) and returned
    in chat history; contract of the sentences naming an unverified part.
  - BR-4: `department_name` of the user's own Department in login, refresh and `/auth/me`.
  - BR-2: `GET /documents/{id}/preview` (inline, same rules as download).
  - BR-8: JSON examples of the Admin monitoring endpoints.
  - BR-9: the stable audit `event_type` values.
- **WAITING FOR OWNER:** BR-1 item 4 (search by `document_code`); BR-3 structured segments; BR-4
  names on documents and feedback for non-Admin roles (conflicts with the anti-enumeration rule of
  `RBAC.md`). BR-5, BR-6, BR-7 stay postponed.

## Order of the next work -- 2026-11-20 (DEC-041)

1. **Backend requests of the UI session** (`docs/ui/backend-requests.md`): BR-1, BR-3, BR-4, BR-2,
   BR-8, BR-9; BR-5, BR-6 and BR-7 are postponed.
2. **[Priority 1 after the BRs] False refusals in the shared layer** (retrieval / evidence gate /
   validation of the simple path). Diagnose on the dev sets only, never on a held-out set. Case set:
   - the 22 s3t false refusals on UAT (run 44694882404): Q001 Q003 Q006 Q007 Q026 Q029 Q030 Q031 Q033 Q037 Q039 Q042 Q048 Q063 Q064 Q071 Q075 Q080 Q086 Q093 Q096 Q097;
   - the 6 s3t false refusals on `natural_dev_v1` (run 44694886339): ND-003 ND-006 ND-007 ND-008 ND-009 ND-018.
3. GPU latency of the default on the GTX 1650, once the owner has restarted the machine (DEC-041).

## Order of the next work -- 2026-11-08

1. **DONE: REL-303 measured under DEC-013 on Actions and on by default** (`docs/eval/runs/fix2d-rel303-actions.md`).
2. FIX 3: **3a done** (flags measured, all off, `docs/eval/runs/fix3a-false-answers.md`); **3b done** (held-out v1 refusals traced, `false_refusal_dev_v2` approved); **3c next**: F, C, A in that order, one flag each, measured on 5 dev sets (E and M3 wait for the NLU phase).
3. **Embedding fine-tune** (`docs/design/embedding-finetune.md` and DEC-015 on branch `feat/embedding-finetune-infra`): infrastructure only so far; the baseline measurement and training come after FIX 3.
4. The final held-out v2 measurement, once, after the choices above are made (DEC-012).

## Hybrid answer mode measured, DEC-041 decided: keep s3t -- 2026-11-20

- **DONE:**
  - `RAG_ANSWER_MODE=hybrid` (off): legacy's deterministic route first, else the s3t path.
  - Every answer counts `answer_route_<route>`; every dev runner records `answer_route`,
    `no_answer_reasons` and `retrieved` per question; `scripts/eval/route_matrix.py`.
  - The 7 dev sets x legacy / s3t / hybrid, one job per set, 1 run (`docs/eval/runs/dec041-hybrid-dev.md`).
  - The 11 old `eaka-verify-*` images deleted.
- **DECIDED (owner, DEC-041):** keep s3t; `hybrid` stays behind its flag, not recommended; UAT is
  a regression suite only (DEC-026 updated).
- **WAITING FOR OWNER:** GPU latency on the GTX 1650: not measured, about 640 MB of RAM was
  available; measured after the owner restarts the machine.

## Held-out v3.1 closed, new default (DEC-040) -- 2026-11-20

- **DONE:**
  - Held-out v3.1 is spent; the owner's labels are in `docs/eval/heldout-v3.1-owner-grading.md`.
  - Default: simple s1-s3 + `qwen3.5-text:4b` (DEC-040, ADR 0005); rollback `legacy` + `qwen2.5:3b`.
  - `ci_batch.sh` saves each API container's log before a recreate; the held-out summary lists the
    items removed before v3.1.
  - Dev baselines of the rollback against the new default (DEC-040): `natural_dev_v1` run
    44669873227, UAT run 44669869629.
- **NEXT (not started):**
  - **[High]** False refusals of about 40-50 % on natural questions, in the shared layer (retrieval /
    evidence gate). Diagnose on `natural_dev_v1` and the dev sets, NOT on a held-out set. Baseline:
    `natural_dev_v1` refuses 8 of 20 in both modes; UAT has 21 false refusals in the default
    against 3 in `legacy` (DEC-040).
  - **[High]** Questions where two documents conflict: the answer names one source only. Tied to
    rewriting the corpus as v3 (removing the duplicates).
  - **[Medium]** Grader (`value_grading.py`): derived values (12 + 1 = 13), unit conversion
    (2 weeks = 14 days), false conflicts when an answer gives another value in the same unit, and
    a citation out of context whose value matches by chance. Fix and check on the dev sets.
  - **[Low]** Two runs mean nothing when the runs are deterministic: consider changing DEC-027
    (another seed, or one run plus a determinism check).
  - Delete the 11 old `eaka-verify-*` images (approved by the owner).

## Held-out v3.1 batch set fix (DEC-038/039) -- 2026-11-19

- **DONE:**
  - `ci_batch.sh` accepts `heldout_v3` (registry `batch_sets.py`) and validates every batch first.
  - The preflight validates with the run's own arguments.
  - The failure status is written to the public summary.
  - Actions are at v7.
  - The HNSW xfails are stable.
- **NOT COUNTED:** run 44559765410, 0 questions asked (DEC-038). The owner does not decrypt its artifact.
- **WAITING FOR OWNER:** dispatch the preflight again, then the real run.

## Held-out v3.1 final, private results (DEC-038/039) -- 2026-11-19

- **DONE:**
  - HO3-08 ACTIVE and HO3-11 EXCLUDED: 16 items will be asked, and `gate --no-pending` passes.
  - Artifacts are safe to publish (DEC-039).
  - The old v2 artifacts are deleted, and the v2 environment deploys from `main` only.
- **WAITING FOR OWNER, before the dispatch:**
  1. Create an age key pair: `age-keygen -o <private place>/heldout.key`. Keep the key out of the repository.
  2. Store the public key: `gh variable set HELDOUT_AGE_RECIPIENT --body age1...`.
  3. Dispatch the preflight, then the real run.
- **OPEN, the owner's call:**
  - Delete run 43701804785: its job summary still shows the head of the v2 grading sheet.
  - Scan `heldout-v2-check.json`, `heldout-v2-e5.json` and `docs/eval/runs/`.

## Held-out v3.1 (DEC-038) -- 2026-11-19

- **DONE:**
  - v3.1 derived: 3 items removed; HO3-08 and HO3-11 pending; 4 items tagged near_duplicate.
  - Lock and fingerprints rebuilt.
  - The workflow reads v3.1 and excludes pending items.
- **WAITING FOR OWNER:** send **HO3-08** and **HO3-11** to their author (PENDING_AUTHOR_REVIEW: not every gold value was found in the cited documents). **Deadline: end of 2026-11-21.**
  - Confirmed: `python scripts/eval/heldout_v3.py set-status ACTIVE <id>` in a commit of its own (rewrites the lock and the fingerprints).
  - Not confirmed by the deadline: `set-status EXCLUDED <id>` in a commit of its own; run with 15 items. No "run first, complete later": a real run refuses while an item is PENDING.
  - Then dispatch held-out v3.1 (DEC-035). The `heldout-v3-release` environment exists (owner as required reviewer, `main` only).

## Owner's UAT review applied (DEC-037) -- 2026-11-19

- **DONE:**
  - Owner verdicts in `docs/review/uat-s3-q35-text-2026-11-18.md`; owner pass rate 63.0-65.5 %.
  - UAT gold changes (Q018, Q002, Q016, Q017, Q034, Q054), re-locked.
  - Grader: `accepted_sources`, DRAFT citations fail.
  - DEC-037; the CI rule and the verify-image rule in `CONTRIBUTING.md` and the eaka-verify skill.
- **DONE (2026-11-19):** Q041 decided by content: A KHÔNG ĐẠT (cites the template), B ĐẠT (states the rule, cites ND-HR-004). Owner rate now 127/200 (63.5-65.0 %).
- **DONE (2026-11-19):** Q044 A/B and Q053 A KHÔNG ĐẠT (template cited, policy 3). Final owner rate: A 64/100, B 63/100, total 127/200 (63.5 %), nothing undecided.
- **Grader, low priority:** add a `question_type=rule` flag to the UAT gold so DEC-037 policy 4 (stating the rule correctly passes) is graded automatically; today the grader still asks for every value of the reference answer (Q041 B).

## Exclude as the data policy, held-out v3 workflow (DEC-036) -- 2026-11-18 (STOPPED for the owner's review)

- **DONE:**
  - DEC-036: exclude by default in the app, `.env.example` and the eval stack, plus the deployment note.
  - DEC-035 updated.
  - The held-out v3 workflow and grader, with tests on invented items; not dispatched.
  - Phase 5 tasks for table rows.
  - Docker cleanup.
- **WAITING FOR OWNER: the open DEC-030 findings of held-out v3** (ids only; the items are not read here). Each needs a decision before the run.
  - [ ] **A source document not in corpus V2:** HO3-09, HO3-13, HO3-20.
    - Proposal: add that document to the eval corpus if it exists, as a corpus V2.1 used for held-out v3 only.
    - Otherwise set the three items aside in a v3.1 with a new lock. Asked as they are, they can only be refusals or wrong.
  - [ ] **A test account with no seeded user:** HO3-09, HO3-13 (one department), HO3-20 (another department).
    - Proposal: seed two eval-only accounts in those departments (`uat-v2-accounts`), with the grants the items assume, and map them in `heldout_v3.ACCOUNTS`.
    - Until then the workflow does not ask these items and lists them as not run.
  - [ ] **Expected source passage not found in the PDF:**
    - not found as written: HO3-16, HO3-17, HO3-18;
    - found only as separate words: HO3-03, HO3-05, HO3-07, HO3-10;
    - answer numbers missing from the cited documents: HO3-08, HO3-11.
    - Proposal: the author checks these against the PDFs.
      - Wording or diacritics only: keep the gold; the grader needs only the document code and the answer's values.
      - A real mismatch: correct it in v3.1 with a new lock, or set the item aside.
  - [ ] **Near-duplicates of other sets:** HO3-02, HO3-03, HO3-19 (UAT); HO3-06 (RBAC dev).
    - Proposal: keep them and report them as a separate group, as the "near UAT" group of held-out v2.
    - Or replace them in v3.1 if the owner wants a cleaner estimate.

## Draft documents, table rows v2 (DEC-033/034/035) -- 2026-11-18 (STOPPED for the owner's review)

- **DONE:**
  - DEC-033/034/035 written before measuring.
  - DRAFT policy, rows v2, migration `20261118_0012`.
  - Gold edits with locks (UAT `eval-data/uat/gold.lock`, natural gold re-locked).
  - `retrieval_oracle` gate, run twice: the first run was void because of a router bug, fixed.
  - LLM measurement in 2 rounds.
  - UAT list for the best configuration.
  - Docker cleanup.
- **WAITING FOR OWNER:**
  - Read `docs/review/uat-s3-q35-text-2026-11-18.md`.
  - Exclude: adopt it for its UAT gain despite natural's +2 false refusals, or keep it off.
  - Rows v2: repeat the gate over two jobs or with a load-independent tie-break, and decide whether 2-column tables (all of ND-HR-004) should get rows.
  - Held-out v3 (DEC-035) after the decisions above; the DEC-030 findings first.
- **Defaults unchanged.**

## Known limits of the value-aware grader (DEC-032, `scripts/eval/value_grading.py`) -- 2026-11-18

These are open items. Each one can make a right answer count as wrong, or the reverse. Read the owner's lists before trusting a single-item difference.

- [ ] **Values inside a condition are required.** Every value of the reference must be stated, so a condition counts as well as the answer itself.
  - Q039: the reference "12 ngày … khi đủ 12 tháng" also requires "12 tháng".
  - A fix needs to tell the answer value from the condition values in the reference: by its unit and the question's unit, or by a `required` list in the gold.
- [x] **Numbers written in words** (2026-12-12): read with their diacritics ("sau ngày" is not "sáu ngày", "bây giờ" not "bảy giờ"), up to 999 ("mười hai", "hai mươi mốt / lăm / tư", "một trăm linh năm"), "nửa" = 0.5, right before a unit, a scale word or "phần trăm".
  - Still open: "năm" (five, or year) and "chín" (nine, or ripe) have the same marks: "mỗi năm ngày phép" reads 5 days. Such a value is flagged `number_word` and read by a person, never guessed.
  - Not read: "rưỡi" ("một tháng rưỡi"), "chục", numbers in words for times ("hai giờ ba mươi" reads 2 hours).
  - Units are read folded, for digits and words alike: "2 dòng" reads as 2 đồng, "ba quy định" as 3 quý.
- [ ] **False conflicts.** A second, correct value in a reference unit, about another case, is a conflict.
  - Q069 with row chunks: "30 %" plus the separate night-overtime rule "20 %".
  - Only thresholds ("từ X trở lên", "trên X") are exempt today.
- [ ] **Units** are recognized from a fixed list (`UNITS`). A number followed by any other word has no unit and matches loosely.
- [ ] **A range with one scale word** ("3 - 15 triệu") is handled. A range written with two different scales is not.

## Held-out v3, table rows, value-aware grading -- 2026-11-18 (STOPPED for the owner's review)

- **DONE:**
  - A: held-out v3 frozen (DEC-030).
  - B: target hardware in DEC-029, ADR 0003, DEPLOYMENT/SETUP.
  - C: cache cap in eval and docs, third capped UAT job.
  - D: table rows behind a flag, with unit tests, measured in 2 jobs (DEC-031).
  - E: `docker builder prune`.
  - Value-aware grading for every set and a regrade of all D and model-comparison runs (DEC-032).
  - Row-chunking analysis per item.
  - Template-document design.
  - UAT list for the best configuration.
- **WAITING FOR OWNER:**
  - Read `docs/review/uat-s3-q35-text-2026-11-18.md`.
  - Decide on the held-out v3 findings (`docs/eval/heldout-v3-check.json`).
  - Approve or change the row-chunking adjustment (`docs/design/table-chunking.md`, "Proposed adjustment").
  - Approve the template-document design: `exclude` or `demote`, and the expected citation of Q044 and ND-001 (`docs/design/document-authority.md`).
  - The default is unchanged.

## Candidate `s3` + `qwen3.5:4b` (DEC-029) -- 2026-11-17 (STOPPED for the owner's review)

- **DONE:**
  - Docker cleanup: old verify images and dangling images; no volume or Ollama model touched.
  - DEC-029 written before measuring.
  - Round c: 6 jobs, with `qwen3.5-text:4b` built in `eval.yml`.
  - UAT in 2 rounds × 2 halves; uB2 re-run after a lost runner, plus uB2m with the prompt cache capped.
  - Local GPU placement and latency on the GTX 1650.
  - Table chunking diagnosis, no code.
  - Results in `docs/design/s3-q35-candidate.md` and DEC-029.
- **Result:**
  - (a) holds.
  - The text-only copy gives the same answers with less memory.
  - (c) CPU is not met with Ollama's defaults because of llama-server's prompt cache; it is met on one half with a 2048 MiB cap.
  - (c) GPU needs `num_gpu` 99.
  - Default unchanged.
- **WAITING FOR OWNER:**
  - Read and accept or reject the UAT list (`docs/review/uat-s3-q35-2026-11-17.md`, 19 items, 9 real errors by Claude's first reading).
  - Name the target hardware (CPU-only 16 GB, or GPU ≥ 4 GB).
  - Decide on the prompt cache cap: `LLAMA_ARG_CACHE_RAM` on the Ollama host. It affects the current default too, and the effect on answers needs a capped re-measurement.
  - Decide whether to implement row-per-unit table chunking (`docs/design/table-chunking.md`, behind `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`, off).

## Model comparison (DEC-028) -- 2026-11-17 (STOPPED for the owner's review)

- **DONE:**
  - DEC-028 written before measuring.
  - Measured {`legacy`, `s3`} × {3B, 7B, `qwen3.5:4b`, `sailor2:8b`} on `natural_dev_v1` and the 5 dev sets, in 2 rounds of separate jobs (24 jobs); no UAT.
  - DEC-026/027 applied per combination.
  - ND-002/003/011/014/019 read for every model.
  - ADR 0003 updated with the new figures and hardware per model (`docs/design/model-comparison.md`).
  - Oracle context with `qwen3.5:4b` on the 5 dev sets, 1 run (step 4).
- **Result:**
  - `s3` + `qwen3.5:4b`, `s3` + 7B and `legacy` + `qwen3.5:4b` win against `legacy` + 3B; the two `s3` winners tie with each other.
  - `legacy` + 7B and both `sailor2:8b` combinations do not win.
  - ND-002, ND-003 and ND-014 stay wrong with every model.
  - Oracle: `s3` + `qwen3.5:4b` 104 correct of 117 with gold context against 106 / 107 with real retrieval. On the dev sets, what is left is false answers on items to refuse.
  - Default unchanged.
- **WAITING FOR OWNER:** whether to adopt a model and mode (the candidates are `s3` + `qwen3.5:4b` and `s3` + 7B), given:
  - `qwen2.5:3b`'s non-commercial licence;
  - the hardware: `s3` + `qwen3.5:4b` peaks at 14 GB on a 16 GB CPU runner; 7B is ~2× slower than 3B;
  - thresholds not recalibrated per model.

## s3 on natural_dev_v1 -- 2026-11-17 (owner decided: s3 does not win on natural; next, the model hypothesis)

- **DONE:** owner decisions applied (s4, s5 dropped; gold approved and locked; 11 overlap items kept); `set=natural` runner with proxy keys from the locked gold; legacy and s3 measured in 2 jobs; s3's wrong-subject answers listed; eaka-verify on `a0c1c08` and `2a1973f`.
- **Result:** natural_dev_v1 legacy 3–7–1–9, s3 4–8–2–6 / 4–8–1–7, leaks 0. s3 has one more false refusal (real under DEC-027) and two fewer wrong answers; it does not win on natural_dev_v1. Wrong subject under s3: ND-002, ND-003, ND-011, ND-019 (+ ND-014 in one job). Default unchanged.
- **WAITING FOR OWNER:** the next direction for simple mode (or legacy) given these results.

## Rule cleanup (later round, owner 2026-11-17)

- `app/retrieval/reranker.py:644` (from `206cee3`, 2026-08-14): a hard-coded topic rule that penalises "giá trị cốt lõi" (core values) passages for time-range questions; found by the `natural_dev_v1` 4-gram check (ND-003). Handle it in the rule-cleanup round; **not changed now**.

## Simple mode s4-s5 and natural_dev_v1 -- 2026-11-17 (owner decided: s4, s5 dropped; s3 only candidate)

- **DONE:** DEC-027; s4 (subject binding) and s5 (cross-encoder claim relevance, t = −4.2 from dev drafts) behind flags, off; measured legacy/s3/s4/s5 on 6 sets in 2 jobs each (`docs/design/simple-answer-mode.md`, "Results of s4-s5"); `natural_dev_v1` questions frozen and fingerprinted; gold drafted from the PDFs with its check and review file.
- **Result:** s3 = s4 rank first on the dev sets (97–7–13–0 / 98–7–12–0 against legacy 72–28–16–1); s5 one false refusal worse (DEC-027: real). s4 does not reduce the UAT wrong-subject answers; s5's threshold refuses 25-27 UAT questions. Default unchanged.
- **WAITING FOR OWNER:** approve the `natural_dev_v1` gold (4 decisions: ND-002, ND-008, ND-011, ND-014) and decide on the 11 overlap flags (keep or replace) in `tests/acceptance/natural_dev_v1_review.md`.
- **NEXT, after approval:** lock the gold (`natural_dev_v1_gold.lock`), add the `set=natural` runner to `eval.yml`, and measure legacy/s3/s4/s5 on it in 2 jobs (first dev set in DEC-026).

## Simple mode s1-s3 -- 2026-11-16 (STOPPED for the owner's review; s4-s5 above)

- **DONE:** s1, s2, s3 behind flags (off); relevance threshold calibrated on dev before measuring (t = 0.78); measured legacy/s1/s2/s3 in the same Actions jobs, 2 runs, 6 sets; results in `docs/design/simple-answer-mode.md`.
- **Result:** s1, s2, s3 each meet DEC-026 on the dev sets; s2 = s3 rank first (dev 96–7–13–1 against legacy 72–27–17–1). Default unchanged.
- **WAITING FOR OWNER:** which configuration (if any) becomes the default; whether s2's UAT wrong-subject risk (4 → 5-8) is acceptable or t should be raised; what to do about supported-but-off-topic false answers (12 of 13 dev false answers).

## Simple mode diagnosis -- 2026-11-16 (direction approved; superseded by s1-s3 above)

- **DONE:** owner decisions applied ("chưa xác minh được" wording, `simple_det` removed); eval ablation `simple_trace`; 1 diagnostic run on UAT and 5 dev sets (real retrieval and oracle); 187 rejected sentences classified (`docs/design/simple-answer-mode.md`, "Diagnosis").
- **WAITING FOR OWNER:** the fix direction. Proposed, each behind a flag and measured with 2 runs under DEC-026: (1) absence sentences recognised with or without a marker, fixing the defect where one is returned as an answer; (2) short-answer prompt with the marker in the first draft; (3) per-sentence validation, with the owner's call on whether simple skips the subject-alignment rule and the legacy domain rules; (4) question-list sources by segments. Open: refuse items answered with a supported but unrelated sentence.
- **NOT STARTED:** step 3 of the owner's prompt (the fixes).

## Simple answer mode -- 2026-11-16 (measured; superseded by the diagnosis above)

- **DONE:** DEC-026 (PR #35); `RAG_ANSWER_MODE=legacy|simple|simple_det` behind the flag, default `legacy`; unit tests with made-up documents; measured on 6 sets, 2 runs, with oracle × {legacy, simple} (`docs/design/simple-answer-mode.md`).
- **Result:** neither mode meets DEC-026 (dev false answers + wrong 17 → 19 / 20); UAT monitoring 98-99 → 39-40 / 59. Default unchanged.
- **WAITING FOR OWNER:** (1) the compound partial wording: "chưa xác minh được" (compound grader, earlier decision) or "tài liệu không đề cập" (phase prompt); (2) whether to go on with the proposed order: diagnostic run of rejected drafts (counts only) → per-sentence claim validation, QUESTION_LIST by segments, short-answer prompt, each measured; `simple_det` dropped.
- natural_dev_v1 and held-out v3: waiting for the owner's collection (`docs/design/natural-dev-heldout-v3-intake.md`).

## Phase 3 held-out v2 -- graded 2026-11-15

- **DONE:** release run `43701804785` valid (0 INFRA_ERROR, none over 120 s); owner graded; report in `docs/eval/runs/heldout-v2-ff5016d/`. `report` now reads labels with the held-out v1 rule (blank run 2 inherits run 1 only when the runs are identical) and records the grader. No app change from the results.

## Phase 3 held-out v2 -- 2026-11-15 (prepared, NOT run)

- **DONE (tooling):** `scripts/eval/heldout_v2_release.py` and `.github/workflows/heldout-v2.yml`: gate on frozen questions and an owner-approved gold lock, 2 runs at the current defaults, e5 grouping near UAT (>= 0.90) / rest, grading sheet with empty labels, report split by group, DEC-022 stated everywhere. Procedure: `docs/design/heldout-v2-release.md`.
- **DONE (2026-11-15):** the owner approved the gold (HO2-004, 005, 020 changed; HO2-001, 003, 012, 016, 018 as proposed; the other 12 as they were); `heldout_v2_check.py check` clean; gold locked (`heldout-v2-gold.lock`, approved by owner (NQThai-7803)).
- **WAITING FOR OWNER:** merge PR #30 and create the `heldout-v2-release` environment. The workflow is not dispatched until the owner says so (DEC-012).

## Feature requests (owner, 2026-11-18)

- [ ] **A concrete date for a relative question.** Put the current date in the prompt so that a question such as "công ty trả lương ngày mấy?" can be answered with the next pay date ("ngày 10 tháng 12"), not only the rule. Source: UAT Q054. Not a grading criterion (DEC-037 policy 5). Priority: after the default is settled (DEC-035).

## Phase 5 backlog -- table rows (recorded 2026-11-18, owner; rows v2 paused, flag off)

- [ ] **Rows for 2-column tables.** Every table of ND-HR-004 has 2 columns, so the 3-column rule of DEC-034 gives no rows to the tables behind Q041 (seniority), ND-001 (holidays), Q048 and Q049 (notice periods). Try rows for 2-column tables with a real header, and keep the key-value tables without one as page text.
- [ ] **A stable order on ties.** Chunks that tie in retrieval are ordered by document id, which every corpus load draws anew. Between two jobs with nothing changed, Q096 flipped. Order ties by `document_code` and `chunk_index` (or another load-independent key), behind a flag, before any one-job gate is read again.
- [ ] Then repeat the DEC-034 retrieval gate over two jobs, and the LLM round only if it passes.
- [ ] **PyMuPDF 2.** `pyproject.toml` now caps PyMuPDF below 2 (`requirements.lock` pins 1.28.2).
  - On 2.1, `find_tables()` returns cell text without spaces ("Basiccare") and splits a 2-column table into 3. Backend CI failed on every commit of PR #44 until the cap.
  - Upgrading needs the table-row tests and the DEC-034 offline counts redone on 2.x.

## Phase 5 backlog -- English questions (recorded 2026-11-15)

- **FR2-E01, FR2-E03 (English questions over Vietnamese sources) became false refusals** when the responsiveness check (ii) was turned on: its threshold t = 0.80 was calibrated on Vietnamese UAT questions only, and an English question has a lower e5 cosine with Vietnamese evidence. Fix in phase 5 (with mechanism E, `docs/design/pipeline-loss-fix-plan.md`): calibrate per language or translate the question before the check; measure on group E of `false_refusal_dev_v2`.

## Phase 2 reranker -- 2026-11-15

- **DONE (code):** ADR 0004 option (b), DEC-025: `RERANKER_PROVIDER=heuristic` by default; no cross-encoder download or mount in `eval.yml`. **Measured: 0 changed answers on 6 sets** (`docs/eval/runs/reranker-off.md`).

## Phase 1 final round -- 2026-11-15 (STOPPED for report; phase 1 closed)

- **DONE:** (ii) recalibrated on every LLM draft (t = 0.80, 20 answers) and on by default with the terminal stop; (iv) with per-claim responsiveness measured, stays off (CP1-R03).
- **DONE:** `excerpt_fallback` counter; compound set accepted; phase 1 summary (plan section 7); HANDOFF; ADR 0004 (reranker, proposed).
- **NEXT (owner):** choose ADR 0004 (a) or (b); held-out v2 at release (DEC-012).

## FIX 4 (iii), (iv) -- 2026-11-14 (STOPPED for report)

- **DONE: (iii)** excerpt fallback measured on 6 sets, **on by default**.
- **DONE: (iv)** compound partial answers measured, **stays off**: CP1-R03 (must refuse) becomes a false answer because the validator accepted a wrong part.
- **Open for the owner:** (iv) needs a stricter check on each kept part (e.g. responsiveness per claim) before it can win; Q071 shows the (ii) calibration gap; the compound set content is still pending owner review.

## Terminal blocks and phase 2 model -- 2026-11-14

- **DONE:** retry-site inventory (content vs format) in `docs/design/pipeline-loss-fix-plan.md`; (a) `respt` and (b) `contt` measured, **both stay off** (UAT −1 / −4).
- **DONE:** ADR 0003 (DEC-024): keep qwen2.5:3b; revisit with a GPU of at least 8 GB VRAM; t = 0.81 rests on 18 answers.
- **NEXT:** (iii) excerpt fallback and (iv) compound partial answers, coded flag-off on `feat/compound-partial`, measured next.

## Owner round 2026-11-14 (STOPPED for report before (iii), (iv))

- **DONE:** PR #23 merged; DEC-023 (wording-only fixes may ship on); restatement check keeps another subject.
- **DONE:** UAT reports split by answer route (PR #24): 75 deterministic / 25 LLM on Q001-Q100.
- **DONE:** c1 + c3 measured, c1 on by default (PR #25). qwen2.5:7b with real retrieval measured on 6 sets; default model stays 3B.
- **DONE: FIX 4 (ii)** responsiveness check on LLM answers, t = 0.81 from UAT; measured, **stays off** (UAT and RBAC each lose one correct answer). PR #26.
- **NEXT (waiting for owner):** (iii) excerpt fallback, (iv) compound partial answers. Open question from (ii): stop a blocked answer at NO_ANSWER instead of retrying.

## FIX 4 (i) completeness retry -- 2026-11-13

- **DONE:** three flags measured (`docs/eval/runs/fix4-completeness.md`); `c3` (retry may not drop validated values) chosen and on by default; `c1` and `c2` stay off. `c1` + `c3` together not measured.
- **DONE:** `deterministic_off` and oracle 3B/7B measured (plan section 3): 37 UAT questions are right only through server-built answers; 7B with gold context removes most false answers at 2-3x the latency.
- **Next (owner order, DEC-021):** (ii) responsiveness calibrated on UAT, (iii) excerpt fallback, (iv) C partial answers. Not started.

## D2 display text -- 2026-11-13

- **DONE (code, unit tests):** accented no-answer sentence; source diacritics restored in server-built answers (`_restore_source_diacritics`, flag on); restated sub-claim answers left out (`_join_claim_answers`, flag on). Wording only.
- **DONE: measured** on 5 dev sets (`base` both flags off vs `display`, runs 43474139609, 43474157960, 43474177047, 43474195099, 43474216008): status and citations unchanged everywhere; only wording changed (details in `PROJECT_STATUS.md`). PR #23 waits for the owner.

## PROMPT 6 pipeline-loss analysis -- 2026-11-12 (WAITING FOR OWNER)

- **DONE: ablations and real rerankers measured on Actions, 5 dev sets, 2 runs** (`docs/design/pipeline-loss-fix-plan.md`, DEC-020). F: 0 cases changed, flag stays off. Low-alignment filter off, `group_hits[:5]`, whole chunks: all regress UAT. Cross-encoders: 0 answers changed. Oracle context: almost no gain, the loss is after the context.
- **Main finding:** in 5 of 6 traced `false_refusal_dev_v2` failures the first LLM answer was right and validated; a completeness check forced a retry that the 3B model failed.
- **WAITING FOR OWNER:** the 6 decisions in section 6 of the plan (compound-question policy, mechanism order, F, cross-encoder, embedding fine-tune, new dev cases). FIX 3c C and A are not coded.

## FIX 3b re-diagnosis of false refusals -- 2026-11-09

- **DONE: held-out v1 false refusals traced on Actions** (run `42581562670`, CPU, diagnostic only, DEC-008): 13/14 still refused. Mechanisms: A, answer document dropped by `_filter_low_alignment_documents` after the lexical-fallback rerank (5); C, a two-part question refused when one part's evidence is empty or wrong (6); F, zero-padded counts with slash units among other numbers read as contradicted (2); E, English questions over Vietnamese sources (2). `docs/eval/runs/fix3b-diagnosis.md`.
- **DONE: `false_refusal_dev_v2` frozen and approved by the owner (2026-11-09)** (24 questions, groups L/F/C/E with answer and refuse cases, overlap below 0.60 against every set, in the question fingerprints). `eval.yml` runs it as `set=false_refusal_v2`.
- **TODO (NLU phase): E**, English questions over Vietnamese sources (HO-035, HO-036, group E of v2), together with M3.
- **TODO (NLU phase): M3**, a question that uses another verb than the source for the same act ("đồng ý" vs "phê duyệt", FR-A01). Handle it in question understanding, not with a synonym table.

## FIX 3a false answers -- 2026-11-09 (flags measured, all stay off)

- **DONE: M2, M1a, M1b flags measured under DEC-013 on Actions** (`docs/eval/runs/fix3a-false-answers.md`). None wins: M1a and M1b regress 47 and 43 UAT questions; M2 changes nothing on the dev sets and loses Q075. Defaults unchanged.
- **Later:** M1b cut false answers on the relevance set from 5 to 1 but its 0.85 threshold, calibrated on synthetic sets, does not transfer to UAT; recalibrate on representative data before measuring again. M2 needs the retry after a recognised refusal to stop, or the repair answers a side fact.

## FIX 2d and eval environment -- 2026-11-08

- **DONE: Ollama version and backend pinned (DEC-014).** Every eval runner refuses another version or backend than 0.40.15 on CUDA (`scripts/eval/ollama_check.py`) and records both at the start and the end of a run. The Windows app's auto-update is off.
- **DONE: REL-303 reads the question form** (accented, unaccented, English) and uses that form's question words; the unaccented list is generated from the accented one. Text with no question word is not checked. The 4 unit tests that failed with the flag on now pass. On by default since the Actions batch of DEC-013; `N_missing_condition` left the strict xfail set.
- **DONE: owner accepted the 10 held-out v1 labels at diagnostic level, and `false_refusal_dev_v1`.** The set is in the question fingerprints; the dev runner grades it with `--set false_refusal_dev_v1` and `fact_alternatives`.
- **DONE: UAT on Actions.** Corpus V2 PDFs and the Q001-Q100 questions are in `eval-data/` (fictional data); `eval.yml` runs `uat` with optional case ids. First run: 5 questions, answers and citations identical to the local CUDA runs.
- **DONE: measurement on Actions (DEC-016).** `eval.yml` takes a set, a list of flag configurations and 1 or 2 runs; `scripts/eval/ci_batch.sh` runs them interleaved in one job.
- **DONE: repository moved to `C:\dev\eaka`** (fresh clone plus the local-only files, sizes and hashes checked; `docs/status/2026-11-08-move-out-of-onedrive.md`). The OneDrive copy is untouched.
- **DONE (2026-11-09): DEC-018** — eaka-verify runs locally again (`315efd6`, all lanes green) and is required before a push; measurement stays on Actions.

## FIX 2 false answers -- 2026-11-06

- **DONE: diagnosis in `docs/eval/runs/fix2-diagnosis.md`.**
- **DONE: `answer_relevance_dev_v1` frozen; flags for groups 1, 2 and 4a added and measured** (`docs/eval/runs/fix2-results.md`). Defaults unchanged.
- **DONE: diacritics audit, report only** (`docs/eval/runs/diacritics-audit.md`).
- **DONE: groups 1 + 2 are the default under DEC-011; group 4a stays off, with a counter on its branch** (`docs/eval/runs/fix2a-defaults.md`).
- **DONE: REL-101, 103, 303, 401, 402 traced.** REL-101 is fixed by group 1. The other four fall outside groups 3 and 4b as designed.
- **DONE: flags for REL-103, REL-303 and REL-402 added and measured in one batch; all stay off** (`docs/eval/runs/fix2b-cues.md`).
- **DONE (2026-11-08, FIX 2d): REL-303 wrongly refused short answers to English or unaccented questions when on; fixed by reading the question form.**
- **DONE: REL-402 on by default; REL-303 rewritten with a Vietnamese question-word list and measured under DEC-013** (`docs/eval/runs/fix2c-defaults.md`). REL-103 stays off.
- **DONE (FIX 2d): REL-303 on by default after its Actions batch under DEC-013** (`docs/eval/runs/fix2d-rel303-actions.md`). REL-401 comes later.

## Held-out v2 -- 2026-11-07

- **DONE: batch 1 of 20 questions frozen, in the question fingerprints, gold drafted from the PDFs** (`docs/eval/heldout-v2-review.md`). The system has not run on it (DEC-012).
- **WAITING FOR OWNER: approve the gold in `docs/eval/heldout-v2-review.md`, then freeze it.**
- **DONE (diagnosis): runs differ across batches when Ollama changes GPU backend (Vulkan before 2026-11-06 18:26, CUDA after) or version, not when it restarts** (`docs/eval/runs/nondeterminism.md`). Proposals there are not applied.

## FIX 1 deterministic route -- 2026-11-06

- **DONE: mode chosen under DEC-010, default `strict`, rollback through `RAG_DETERMINISTIC_ROUTE_MODE=legacy`.**
- **DONE: owner accepted the 10 proposed held-out labels at diagnostic level** (`docs/eval/runs/fix1-route-mode/heldout-strict.md`).
- **DONE: HO-008, 020, 023 traced in FIX 2.**

## PROMPT 4.5 eval tooling before PROMPT 5 -- 2026-11-05

**Reranker deferred by the owner (2026-11-05, option C; DEC-009):**
- PROMPT 6 moves after the fixes to the deterministic route, the alignment filter and the validator.
- Later, compare `BAAI/bge-reranker-v2-m3` with `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` on GitHub Actions, since `bge-reranker-v2-m3` (2271 MB of weights) does not fit this 8 GB host.
- No baseline v3. Baseline v2 stays the dev baseline, measured with `lexical_fallback`.
- **Low, for when a real reranker runs:** a run reporting `cross_encoder` can still have requests that fell back on a timeout; count `RERANKER_TIMEOUT` in the log or expose a counter. A timed-out rerank thread keeps running until it ends, so repeated timeouts can pile up CPU work.

**IN PROGRESS. Approved by the owner; no `app/` change.**

- Done: 4.5a `scripts/eval/metrics.py`; 4.5b `scripts/eval/question_leak.py`, `question_fingerprints.json`, guard checker exits 2 without a source.
- **Done 2026-11-05: official PROMPT 4 score** in `docs/eval/runs/heldout-v1-f3cdbf3/score.md`: accuracy 27.5 % (11/40) in both runs, false refusals 14/26, false answers 5/14, 0 leaks at RBAC smoke level. Graded by Claude, delegated by the owner.
- **Held-out v1 is USED FOR DIAGNOSIS, not a test set any more (DEC-008). Held-out v2 is required before release.**
- **Done 2026-11-05: PROMPT 4b diagnosis** in `docs/eval/runs/heldout-v1-f3cdbf3/diagnosis.md`. Retrieval is not the bottleneck (gold in hybrid 25/26). Dev 75/100 deterministic vs held-out 6/40, all 6 FAIL. **The cross-encoder never ran: `BAAI/bge-reranker-v2-m3` is missing from the stack cache, so PROMPT 6 has no reranker signal until that is decided.**
- **Done 2026-11-05: 4.5c RBAC dev set** (`docs/eval/runs/rbac-dev-v1/score.md`). Retrieval: 18/18 pairs filtered correctly, 0 leaks. Answer layer: 4/18 controls pass, 5/18 negatives get an unrelated answer from a visible document.
- **Medium, new from 4.5c, not fixed:** answers can start with the internal prefix `Answer-focused evidence:` (RBD-04, 05); an answer can cite a document that does not hold its fact (RBD-06). Fix together with the deterministic route.
- **Dev check after the reranker changes:** Q001-Q100 on `eaka-backend:prompt45` (`dec733a`, `artifacts/prompt45/dev-after`, resumed after a host reboot at Q038): 99/100 proxy as in baseline v2, same statuses. Q055, Q073, Q094 and Q097 differ in wording. Baseline v2 was on an older image, so this is not attributed.
- Decided: dev is graded with `grade_proxy` and marked `proxy`; dev does not measure permission leaks until 4.5c.
- **Low: 31 existing `app/` lines share a 4-gram with Q001-Q100** (19 in `grounded_answer_service.py`), 0 with held-out v1. Existing code, not reviewed line by line; `check` only looks at added lines.

## PROMPT 4 held-out v1 -- 2026-10-31

**Runs and score done; see PROMPT 4.5 above.**

- Done:
  - item 0a: runner INFRA_ERROR handling (`5eadd72`);
  - item 0b: pre-send prompt budget guard with `LLM_TOKEN_ESTIMATE_RATIO=0.99` (`14f0460`);
  - item 1: design (`2472377`), approved with changes;
  - item 2: `docs/eval/heldout-v1.yaml` (40 items) and `docs/eval/heldout-v1-review.md`.
- **Frozen 2026-11-01:** gold approved by the owner. SHA256 `e4dd3c69…2346` of `docs/eval/heldout-v1.yaml` is in `docs/eval/heldout-v1.lock` (frozen commit `7efc4f0`). `scripts/eval/run_heldout.py` refuses to run on a mismatch.
- **Runs done 2026-11-01:** 2 runs of image `4f8152b4` (commit `f3cdbf3`) with the baseline v2 config and every guard off. Both runs are VALID: 0 INFRA_ERROR, the same Ollama PID throughout, max latency 49.7 s and 22.2 s.
  - Grading sheet: `docs/eval/runs/heldout-v1-f3cdbf3/`.
  - Labelled 40/40 on 2026-11-05 by Claude, delegated by the owner.
- **Medium (found by held-out, not fixed): PDF bullet glyphs leak into answers.**
  - 7 of 40 answers in each run contain U+F0B7 copied from chunk text.
  - HO-008 starts with U+FFFD.
  - Likely structured/deterministic answer paths that copy chunk lines.
  - Fix in a later RAG task with a flag; check on Q001-Q100, not on held-out.
- Owner decision: the guard's post-response check (`USAGE_BELOW_ESTIMATE`) stays log-only.
- **Later (after PROMPT 7): corpus v3 + held-out v2** with documents at several classification levels and at least 3 roles with different access. Held-out v1 groups B/C are RBAC smoke-level only: one restricted document of about 100 characters, its text cut mid-word, and manager access equal to admin.
- **Medium: corpus conflicts found while writing held-out gold.** None of these documents states a precedence rule:
  - ND-HR-002 says the attendance system is NovaPeople; ND-HR-003 says Nova HR Portal.
  - ND-HR-004 gives 10 working days to report a leave-balance error; UAT-LEAVE-AUTHORITY-001 gives 05.
  - ND-CORP-001's document list gives codes that differ from the corpus (ND-HR-002 is listed as the attendance policy).
  - ND-CORP-001 and ND-HR-002 give different HR and security contact addresses.
  These are corpus facts, not app bugs; record them for corpus v3.
- **DONE 2026-11-05: `eaka-rag-change-guard` paths.** Dev runner `tests/acceptance/rag_h5_2_exact_100.py --output`, `n_dev = 100`, real test map; held-out v1 stays the test split. Thresholds and rules unchanged.
- **DONE 2026-11-05 (PROMPT 4.5b): `check_no_question_leak.py` compares fingerprints and exits 2 without a usable source.**
- **DONE 2026-11-05 (PROMPT 4.5a): `scripts/eval/metrics.py` computes the guard's gate metrics.** Permission leaks on dev stay unmeasured until 4.5c.
- **DONE 2026-11-05 (`943526a`): `.eval/` is in `.gitignore`.**

## PROMPT 3g prompt truncation -- 2026-10-31

**COMPLETED.** Baseline v2 stays the official baseline. Context 8192 changed no answer: the largest UAT prompt is 2979 tokens, and none reaches 4000.

Known issue:
- **Q096 run-order noise (1/100).** A run that starts with a cold model and the following warm run differ on one clause of Q096. The status and citation are the same in both. Seed, warm-up and context 8192 do not remove it. Treat a Q096 difference as noise when comparing against baseline v2.

Open follow-ups:
- **Addressed in PROMPT 4 item 0b (pre-send budget check with `LLM_TOKEN_ESTIMATE_RATIO`, plus a log-only `USAGE_BELOW_ESTIMATE` signal): the truncation guard could not see a real Ollama truncation.** Ollama 0.40.13 cuts an over-long prompt to about half the context: it keeps the end and drops the beginning, system message first. It then reports the shortened count (2050 at 4096, 4098 at 8192), which stays below `LLM_CONTEXT_WINDOW - LLM_MAX_OUTPUT_TOKENS`. Proposal: compare `usage.prompt_tokens` with an app-side estimate of the prompt (token counter or characters/4.5) and flag when the reported count is much lower than the estimate. Through `eaka-rag-change-guard`.
- **Medium: deployment must set `OLLAMA_CONTEXT_LENGTH`** (`DEPLOYMENT.md` 3.1). The development host now has `OLLAMA_CONTEXT_LENGTH=8192` as a user variable. Prod/UAT hosts that use Ollama need the same. The adapter still sends `options.num_ctx`, which `/v1` ignores.
- **Fixed in PROMPT 4 item 0a (one keep-alive client, INFRA_ERROR retried once, excluded from the proxy score): the eval runner treated transport errors as OK.** `tests/acceptance/rag_h5_2_exact_100.py` sets `execution_status="OK"` for `http 0` (for example the host `WinError 10055` on Q063 in PROMPT 3g), so `--resume` does not retry them. Mark non-2xx and transport failures `INFRA_ERROR`.

## PROMPT 3f determinism, exact KNN default, baseline v2 -- 2026-10-31

**COMPLETED.** Baseline v2 (`artifacts/baseline-v2/`, local) is the official baseline for PROMPT 4: commit `1b4cdfe`, seed 20261031, temperature 0, exact KNN on, warm-up, 2 runs at 99/100 proxy. Only Q096 differs between the runs.

Open follow-ups:
- **Mitigated server-side in PROMPT 3g (`OLLAMA_CONTEXT_LENGTH=8192`, `DEPLOYMENT.md` 3.1); the adapter still ignores it: `LLM_OLLAMA_NUM_CTX` has no effect.** The adapter sends `options.num_ctx` to Ollama's OpenAI-compatible `/v1/chat/completions`, which ignores `options`. On Ollama 0.40.13 the loaded context stays 4096 (verified with `/api/ps`; `/api/chat` with the same option gives 8192). Prompts longer than 4096 tokens are truncated by Ollama without an error. Options: call the native `/api/chat` for the ollama provider, or set `OLLAMA_CONTEXT_LENGTH` on the server. Decide before raising context or retrieval budgets.
- **Known issue (see PROMPT 3g): Q096 still differs between a run that starts cold and the next one.** `LLM_SEED` changed no answer: decoding at temperature 0 is greedy. Hypothesis: Ollama's prompt/KV cache makes a prompt seen a second time compute differently. Both forms are stable and carry the same citation. Fully deterministic runs would need the cache disabled or a model reload per question; neither is available through `/v1`.
- **Owner decision: answer language guard.** Design in `docs/design/answer-language-guard.md` (flag `RAG_ANSWER_LANGUAGE_GUARD_ENABLED`, default off; no new dependency). Not implemented.
- **Medium: 100k-chunk exact-KNN cell still NOT_VERIFIED** (stopped twice for low memory). By linear extrapolation it would sit at or over the 5 % end-to-end budget (`docs/design/hnsw-permission-recall.md` section 7). Measure it before corpora of that size go to production.
- **Low: LLM retries are not logged.** `app/llm/http.py:141-166` retries timeouts and 5xx silently, so retries cannot be counted from logs (PROMPT 3f item 1 had to infer them from latency). Add a content-free retry log line.

## PROMPT 3e evidence scan, leave labels, eval warm-up, exact KNN flag, Q071 -- 2026-10-31

**COMPLETED except the 100k benchmark cell; default flip of the exact-KNN flag awaits the owner.**

Open follow-ups:
- **DONE in PROMPT 3f (`1b4cdfe`, default true): `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` default.** Implemented in `5e40bfa`, default `false`. Unit and integration pass with both values (image: unit 1692 pass / 17 xfail; integration 404 pass / 3 xfail). Benchmark on pgvector 0.8.6 with synthetic clustered vectors:
  - 1k/10k/50k chunks: exact recall@k = 1.0 in every cell. The default statement used HNSW in every cell, with recall_min 0.0 in most cells, also at 100 % permitted.
  - Wall p95, including the connection: exact 47-59 ms at 1k, 56-155 ms at 10k, 165-259 ms at 50k. Default: 45-84, 59-138 and 110-154 ms.
  - EXPLAIN execution time at 50k: exact 63-91 ms, default 8-25 ms.
  - The proposed budget (p95 <= 150 ms at 50k) fails on wall time.
  - The **100k cell did not finish**: the background run was stopped by Claude Code for low system memory. NOT_VERIFIED.
  - The semantic/hybrid model lanes were not run with the flag on.
- **Medium: evidence_text after an off-language answer.** Only Q073 lost `evidence_text` (1 of 98-100 citations). Cause: `extract_exact_evidence` (`app/citations/evidence.py:65-126`, called at `app/citations/mapper.py:77`) scores source sentences by word overlap with the answer; an English answer to a Vietnamese source scores below `4.0` (`evidence.py:115`) and returns `None`. Why the answer became English is unexplained: segmenting, validation, prompt excerpt and the deterministic repair are identical before and after `4534430`. Decision pending.
- **Medium (see PROMPT 3f: seed has no effect; Q096 remains): Ollama state changes answers.** With the warm-up, 2 runs from a cold start differ only on Q096 (PROMPT 3d without warm-up: 3 cases). Compared with PROMPT 3d, 6 answers changed (Q034, Q055, Q071, Q073, Q094, Q097), and several now match the 035.3B reference verbatim; none is an annual-leave question touched by `e14f217`. Before/after comparisons must use the same warm-up protocol (`scripts/eval/run_uat.sh`).
- **High (RAG, not fixed): Q071 contradiction not reproducible in isolation.** A traced cold single-question run and both warm-up runs answer correctly (SUPPORTED); the `claim_validation_contradicted` verdict needs the long PROMPT 3d run order. Method to capture it: `artifacts/prompt3e/item5-q071.md`. NOT_VERIFIED.
- **Low: background runs are stopped on low memory.** Two long runs (UAT run 2 post-processing, 100k benchmark) were stopped by Claude Code. Run long jobs in smaller foreground steps, or with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` if the owner agrees.

## PROMPT 3d CI green, mojibake repair and before/after UAT -- 2026-10-31

**COMPLETED except the deferred leave-category labels; Q073 label pending owner decision.** Items 1-6 done. Before/after Q001-Q100: 96 identical, Q002/Q033/Q096 vary by run order (already in the baseline), Q073 changed answer language only. See `PROJECT_STATUS.md`.

Open follow-ups:
- **FIXED 2026-12-10 (DEC-053): pin the pgvector image by tag or digest.** Pinned to `0.8.6-pg17` with its digest everywhere except the historical reports in `docs/release/`. Original finding: `pgvector/pgvector:pg17` floats in `.github/workflows/ci.yml:26`, `compose.yaml:35`, `compose.prod.yaml:61` and `scripts/test/compose.integration.yaml:48`. CI pulled pgvector 0.8.7 (`sha256:ac08538c...a75d`) while the local image is 0.8.6 (`sha256:cf134a76...8e6f`), so CI and local runs do not use the same extension.
- **High (RAG; implemented behind a flag, default off, in PROMPT 3e `5e40bfa`): HNSW post-filter recall.** 2026-12-10 (DEC-053): pgvector 1.0.0 turns on iterative HNSW index scans by default, and both strict-xfail tests passed on it in CI. So pgvector 1.0 may fix this defect for the flag-off path; it is to be measured in phase B, not taken by a floating tag. Original finding: `search_permitted_chunks` filters permission and status after the HNSW index returns `hnsw.ef_search` (40) candidates. More than 40 nearer index elements that the user cannot see, or that belong to deleted but unvacuumed chunks, hide every permitted chunk. No unauthorized chunk is returned. Reproduced locally with the default planner. Two `xfail(strict)` tests in `tests/integration/test_semantic_retrieval_hnsw_recall.py` (integration lane) capture it: they force the index plan (`enable_seqscan`/`enable_sort` off) and fail with `RuntimeError` if the plan does not use HNSW. Proposed design: `docs/design/hnsw-permission-recall.md` (exact KNN over permitted chunks behind an `OFFSET 0` fence, flag `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` default off, benchmark 1k-100k chunks x 5/50/100 % permitted, recall@k = 100 % vs brute force). Not implemented; implementation must go through `eaka-rag-change-guard`.
- **FIXED in PROMPT 3e (`e14f217`): two garbled leave-category labels in `_structured_grouped_duration_answer`** (`app/services/grounded_answer_service.py`). These are the `category = "..."` literals for the branch where the line itself contains "dieu kien binh thuong" and the branch where only the neighbor window contains "dac biet". They are still mojibake and reach users in grouped annual-leave answers (for example "12 ngay cho" followed by the garbled "cong viec trong dieu kien binh thuong"). Why deferred: categories are keys of `entries.setdefault(...)`. With the correct text, the neighbor-window branch produces the same key as the real "dac biet" line, so for the layout in `test_structured_grouped_duration_repair_preserves_all_policy_categories` and `..._accepts_plain_annual_leave_wording` the 16-day row is dropped and the 14-day row (minors/disabled/heavy work) is labeled as special work. The garbled key had kept all three values only by accident. The root cause is branch order: `elif "dac biet" in local` runs before the minors/disabled check, and the same condition repeats later where it can never be reached. Removing that early branch fixes those two tests but breaks `test_structured_grouped_duration_repair_handles_value_then_condition_wrap`, so the row-to-category binding needs a general redesign through `eaka-rag-change-guard`. Held by the strict xfail `test_grouped_annual_leave_answer_names_categories_in_vietnamese` and by the explicit two-line allowance in `tests/unit/test_no_mojibake_in_app.py`.
- **Medium: `check_no_question_leak.py` checks nothing today.** It reads questions from `tests/acceptance`, `uat`, `eval`, but Q001-Q100 live in the git-ignored `artifacts/rag-h5-1-stress-uat.py`, so it reports "no questions found" and exits 0. Point it at the real question source. For `4534430` a manual 4-gram check of the added lines against all 100 questions found 0 hits.
- **Low: `eaka-rag-change-guard` assumes a held-out dev split (`run_heldout.py`, `n_dev`) that the repo does not have.** PROMPT 3d used only Q001-Q100, the tuning set, so generalization stays NOT_VERIFIED. A held-out set written independently of the tuning set is still needed.
- **Q073 labeled FAIL by the owner (PROMPT 3e).** After the fix the answer keeps status ANSWERED and citation ND-HR-005 p.11 but is in English ("The policy does not prohibit..."); the cited chunk is Vietnamese only, so the model translated. The 035.3B reference answer was also English.
- **High (RAG, not fixed; not reproducible in isolation, see PROMPT 3e): Q071 false abstention.** ND-HR-005 p.7 (chunk with the salary-review cycle table) reaches the prompt as SOURCE_2, but claim validation returns `claim_validation_contradicted` three times and the fixed no-answer is returned in every run, before and after the fix. Investigate excerpt selection (240 chars, no reranker score) and the contradiction check generically; no question-specific logic.
- **Medium (partly resolved by the PROMPT 3e warm-up; Q096 still varies): run-order variance of Q002/Q033/Q096.** Each first run after the Ollama model was unloaded differs from the warm second run, identically before and after the fix. Main hypothesis: cold vs warm Ollama state (`keep_alive=10m`, no `seed` sent). Test by forcing cold/warm before each run (`artifacts/prompt3d/followup/README.md`).
- **Low (worked around by `scripts/eval/bootstrap_corpus_v2.py`): `scripts/uat/bootstrap_corpus_v2.ps1` always writes `artifacts/uat-corpus-v2/runtime-manifest.json`.** Running it against any other stack overwrites the V2 evidence file. PROMPT 3d used an equivalent Python bootstrap with its own output path (`artifacts/prompt3d/scripts/bootstrap_p3d.py`). Add an output-path parameter.

## PROMPT 3c small fixes before PROMPT 4 -- 2026-10-30

**COMPLETED.** Anonymous volume `7365c1dd...` removed. API test clients get a unique client address so the Redis login/refresh limiter never shares counters; new tests cover 429 on the over-limit login with real Redis and fail-open/fail-closed with Redis unreachable. Image and host: api-unit 51, api-integration 245 passed.

Open follow-ups:
- **ADR (merge into PROMPT 7): login rate limiter fails open when Redis errors.** Outside production the login/refresh rules use `fail_closed=False`, so a Redis outage disables brute-force protection there. Decide the policy per environment.
- **High:** CI has never reached the test step on this branch. Backend CI fails at Lint (24 errors in `tmp_*_trace.py`, 1 E501 in `tests/containment_runtime.py`). Frontend CI fails at parse time ("workflow file issue"), likely `${{ runner.temp }}` in job-level `env` (`frontend-ci.yml:23`).
- **High (RAG, report only):** mojibake in runtime matching/output code: `app/retrieval/structured.py:48` (list bullet regex), `:766` (dong sign unit), `app/services/claim_evidence_validation_service.py:879-881` (segment split set breaks words at "â", e.g. "Nhân"), `app/services/grounded_answer_service.py:7661, 8745, 9174, 9181` (strip sets), `:9025, 9027` (garbled user-facing leave category text).
- **Low:** `ruff format` on the 4 `tests/containment*` files and the E501 at `tests/containment_runtime.py:272`.

## PROMPT 3b reference test environment completion and cleanup -- 2026-10-30

**COMPLETED except volume removal.** `repo_layout` marker, scripts/ in the test image, `TESTING.md`, throwaway integration compose stack, `.venv*/` ignore, SYSTEM-memory test + `RAG_DESIGN.md`, `CITATION_VALIDATION_FAILED` warning log, safe Ruff fixes.

Open follow-ups:
- **High:** API auth tests are not isolated from the Redis rate limiter (14 HTTP 429 failures with real Redis). CI also provides Redis, so the CI api-integration lane is likely affected (NOT_VERIFIED). Reset or disable the limiter per test.
- Awaiting approval: remove anonymous volume `7365c1dd...` (67.06 MB, PostgreSQL 17 data dir from the step-D `eaka-test-pg`, no container uses it).
- `tests/containment_runtime.py:272` E501 and `ruff format` on the 4 containment files; `RAG_DESIGN.md` has pre-existing double-encoded Vietnamese text (e.g. line 105).

## PROMPT 3 follow-up: image built from the approved lock -- 2026-10-30

**COMPLETED.** Build context trimmed, Dockerfile installs from `requirements.lock`, test tools pinned, frontend dev-tool audit fixes applied, runtime/test images verified offline. Reference test environment: `eaka-backend:prompt3-lock-test`.

Open follow-ups:
- **Medium:** upgrade production dependency `zod` 3.25.76 -> 4.x (GHSA-mrhx-c7xc-m3w5, client-side memory exhaustion). Breaking major; migrate the 5 form schemas using `zodResolver` and re-run frontend checks.
- Add `--require-hashes` (`uv pip compile --generate-hashes`) to the lock install.
- Test image lacks `scripts/`, `deploy/` and repo config files: 2 eval-harness collection errors, 7 config-file failures, 11 compose skips. Decide whether to copy them into the test stage or mark those tests host-only.
- Still not done from the takeover cleanup: `.venv*/` in `.gitignore`; SYSTEM-memory test plus `RAG_DESIGN.md`; citation-failure code in logs/audit; Ruff for `tests/containment*` and `tmp_*.py`; remove anonymous volume `7365c1dd...`.

## PROMPT 3 tiktoken offline bundle and backend dependency lock -- 2026-10-30

**COMPLETED for source/doc changes; image build and `npm audit fix` await approval.** Tiktoken `cl100k_base` is bundled in the image under `/opt/tiktoken`; docs corrected; `requirements.lock` reproduces the accepted 92-package versions (91 runtime pins, no upgrade).

Open follow-ups:
- Approve a tagged image build to verify the bundled encoding loads with networking disabled.
- Proposal: install from `requirements.lock` in the Dockerfile with `--no-deps` and the PyTorch CPU index, add hashes (`--generate-hashes`), and add a dev lock for CI.
- Decide `npm audit fix` (dev-tool findings) and the `zod` 3 -> 4 major upgrade separately.
- Exclude `.venv*/` in `.dockerignore` and `.gitignore`.

## Takeover test realignment (PROMPT 1, PROMPT 2, pre-PROMPT 3) -- 2026-10-30

**COMPLETED; application code unchanged.** AUTH-02 local backup verified (27,299/27,299 SHA-256). Stale fixtures realigned (`283cb91`); invalid-citation tests and API docs aligned to fail-safe NO_ANSWER (`fc0d63e`). Default suite 1692 pass / 0 fail / 17 xfail on both Python 3.11.0 and 3.12.10. DB-backed CI lanes on Python 3.12: 696 pass / 1 fail / 1 xfail.

Open follow-ups:
- Decide `test_internal_system_messages_are_not_grounding_prompt_memory` (stale assertion) and update `RAG_DESIGN.md` history section to the query-rewrite-only behaviour.
- Fix follow-up topic loss (Travel Approval -> "Are there exceptions?", strict xfail).
- Add a citation failure code to structured logs/audit for fail-safe NO_ANSWER downgrades.
- Ignore `.venv*/` in `.gitignore`; clear the 33 Ruff lint and 7 format findings.
- Off-host copy of the AUTH-02 backup; run Celery/model lanes.

## TASK-035.3M dependency vulnerability exposure triage -- 2026-10-14

**COMPLETED as bounded read-only applicability/remediation decision package; no implementation authorization.** Six reports in `docs/release/TASK-035.3M-*20261014.md` recheck seven official frontend advisories against five unchanged dev-tool lock entries. Four brace advisories (`eslint → minimatch → brace-expansion`) and Vite are recommended **REMEDIATE_BEFORE_CANDIDATE**; nanoid's current PostCSS `non-secure(6)` path and Vitest's current jsdom/no-public-plugin path are recommended **VERIFIED_NOT_APPLICABLE only to those assessed configurations**, pending security-owner sign-off. No production frontend runtime exposure was verified in the inspected isolated build; build/test/dev-tool exposure and future Linux CI uncertainty remain. A second public-only pip-audit attempt via OSV failed DNS; backend and image advisory coverage remain **NOT VERIFIED**. CI/security and exact-version plans are proposals only. No source, dependency/lock, CI, image, V2, database/Redis or original Git index change. H5.2 historical V2 98/98 remains scoped; frozen 035.3B FAILED; full-tree Ruff and staging whitespace FAIL; source versioning approval NOT GRANTED; RAG B19/B21/R18 **OPEN/FAIL**; API/worker R05 skew **UNRESOLVED**; TASK-035 **IN PROGRESS**, RC **NO-GO**, deferrals **0**.

## TASK-035.3L dependency security advisory and CI gate qualification -- 2026-10-14

**COMPLETED for bounded verification/reporting; security/CI release qualification NOT PASS.** Seven reports in `docs/release/TASK-035.3L-*20261014.md` inventory distinct host, frozen candidate, active V2 and frontend dependencies. Official targeted checks found five affected frontend dev-tool lock entries across seven distinct advisories; React Router 7.18.2 is outside the checked RSC-CSRF affected range. Fresh comprehensive frontend/backend and final-image advisory scans remain **NOT VERIFIED** (backend pip-audit query failed DNS; no safe installed image scanner). App-only Ruff/format/compile and narrow scan PASS; frontend type/lint/Vitest 40/40/mocked Chromium 15/15/isolated build PASS locally. Current CI has backend gates but no frontend/advisory/image scan jobs or verified current run; full-tree Ruff and eight-path staging whitespace FAIL remain. RAG safety B19/B21/R18 **OPEN/FAIL**, active API/worker skew R05 **UNRESOLVED**, source versioning approval **NOT GRANTED**, TASK-035 **IN PROGRESS**, RC **NO-GO**. No source/lock/workflow/image/V2 modification or original Git staging occurred.

## TASK-035.3K source versioning approval gate and Gitlink resolution -- 2026-10-14

**COMPLETED as an analysis/isolated-simulation package; versioning approval NOT GRANTED.** At entry all 666 listed 035.3J identities and 495 archived-source originals matched; this checkpoint's `TASKS.md` and `PROJECT_STATUS.md` edits now intentionally differ from the frozen manifest. Its self-path remains outside its own hashed list. All 103 owner-review paths remain `REVIEW_REQUIRED`; the Gitlink has no proven fresh-clone source. An independent 497-file source/test Git index simulation matched the selected paths without changing the original index, but its staged whitespace check **FAILED** on eight paths. Selected-copy Ruff and focused units 49/49 PASS; full-tree Ruff FAIL remains. See `docs/release/TASK-035.3K-*20261014.*`. Manual privacy/licensing, off-host backup, reproducible build and owner decisions remain open. RAG safety **OPEN/FAIL**, active API/worker skew **UNRESOLVED**, TASK-035 **IN PROGRESS**, RC **NO-GO**. No original Git add/commit/tag/push or runtime change occurred.

## TASK-035.3J reviewed source selection and versioning readiness -- 2026-10-14

**COMPLETED for the authorized source-selection/governance scope; no versioning
approval.** Exact proposed Git staging decisions and hashes, scratch/research
dispositions, Gitlink/legacy reproducibility, offline publication preflight
and logical commit/evidence sequence are in six
`docs/release/TASK-035.3J-*20261014.*` files. The 035.3I snapshot remains
unchanged; source selection is READY_FOR_REVIEW but Gitlink/legacy, privacy
and research-harness owner decisions remain. No Git index/history write or
application/runtime change occurred. Full-repository Ruff remains FAIL;
RAG safety B19/B21/R18 **OPEN/FAIL**, active API/worker skew **UNRESOLVED**,
approved deferrals **0**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3I source hygiene and reproducible baseline -- 2026-10-14

**COMPLETED for the authorized inventory/preservation scope; RC NO-GO.**
The working-tree source/evidence inventory, hygiene disposition matrix,
future-source manifest, 495-file local tar plus verified independent
extraction, versioning proposal and remaining-risk register are recorded in
six `docs/release/TASK-035.3I-*20261014.md` reports. Full repository Ruff
lint/format FAIL on retained scratch/research files; filtered source copy
PASS. Source remains uncommitted and no candidate was built, promoted or
qualified. 035.3B safety failure, B19/B21/R18, active API/worker skew and
owner decisions remain open; approved deferrals **0**, TASK-035 **IN
PROGRESS**, RC **NO-GO**.

## TASK-035.3H confirmation-dialog keyboard remediation -- 2026-10-14

**COMPLETED for the narrowly authorized local frontend fix; RC NO-GO.**
The two 035.3G dialog focus/Escape failures reproduced before code changes.
The shared `ConfirmDialog` now initializes and contains focus, handles
Escape only when dismissable, locks pending actions, associates its message,
and restores focus to a live control. Focused component 4/4 and Chromium
accessibility 6/6 passed; full frontend typecheck/build passed, lint retained
the same seven warnings, Vitest 40/40 passed, and mocked Chromium 15/15
passed. See
`docs/release/TASK-035.3H-confirmation-dialog-remediation-20261014.md`
and the dated 035.2 matrix addendum. Historical 035.3G failures remain
recorded; broader accessibility/live E2E gaps remain. No backend, V2 service,
candidate, dependency, API origin or source-map policy was changed.
Unsupported-answer safety **OPEN/FAIL**, API/worker skew **UNRESOLVED**,
approved deferrals **0**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3G frontend delivery/accessibility/build-output verification -- 2026-10-14

**COMPLETED as a bounded independent verification checkpoint; RC NO-GO.**
Frontend typecheck, isolated build and 36/36 Vitest passed; lint passed with
seven warnings. Mocked Chromium ran 13 tests: 11 passed, **two failed** on
confirmation-dialog initial focus and Escape dismissal. The existing 9/9
mocked tests passed. The local build embeds the documented loopback API
fallback and a source-content map; external frontend serving and production
API origin remain unverified. Static API contract review found an incomplete
frontend Web-citation type but no proven live break. Repository-wide Ruff
still fails on preserved scratch/evaluation files. See the five
`docs/release/TASK-035.3G-*20261014.md` reports and dated 035.2 matrix
addendum. No production code, service, database, candidate or lockfile was
changed. Unsupported-answer safety is **OPEN/FAIL**, API/worker skew
**UNRESOLVED**, approved deferrals **0**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3F independent frontend, build and security qualification -- 2026-10-14

**Status: COMPLETED for the authorized static/mock/host-unit verification
scope; RC NO-GO.** Frontend typecheck and isolated production build passed;
ESLint passed with seven warnings; Vitest passed 36/36; mocked Chromium E2E
passed 9/9. App-only Ruff lint/format, host Python 3.11 compilation and
`pip check`, bounded security scan, and 1423 non-red host unit tests passed
(three expected failures). Repo-wide Ruff/format failed on pre-existing
scratch/experimental files. Development/production Compose config parses;
no image build, service recreation, V2 database test, candidate restart, live
frontend flow, production TLS verification or fresh vulnerability scan was
performed. See `docs/release/TASK-035.3F-frontend-qualification-20261014.md`,
`docs/release/TASK-035.3F-backend-build-security-verification-20261014.md`,
`docs/release/TASK-035.3F-ci-observability-review-20261014.md`,
`docs/release/TASK-035.3F-acceptance-matrix-evidence-mapping-20261014.md`,
and `docs/release/TASK-035.3F-prioritized-remaining-rc-plan-20261014.md`.
The mandatory unsupported-answer safety defect, current B19/B21 RC failure,
active API/worker skew and owner decisions remain OPEN. Approved deferrals 0;
TASK-035 IN PROGRESS; frozen 035.3B candidate FAILED/preserved; RC NO-GO.

## TASK-035.3E bounded context-admission investigation -- 2026-10-14

**Status: COMPLETED as diagnostic/test design; NO DEFENSIBLE CONTEXT ADMISSION
CORRECTION IDENTIFIED.** Preserved 035.3B evidence and exact source tracing
confirm irrelevant, permission-visible hits can enter selected context through
the current budget/excerpt boundary. A fresh, invented-policy A–O offline
contract records 11/15 context expectations passing and four intended
irrelevant-hit exclusions failing; eight material-answer positive controls
remain admitted, including Vietnamese/mixed and two-document evidence. Two
separate prohibition/incomplete-claim controls both return unsafe `SUPPORTED`
from the existing validator. Existing
scores and topic-specific guards do not establish a safe general admissibility
signal; the separate final-answer responsiveness gap remains open. See
`docs/release/TASK-035.3E-bounded-context-admission-investigation-20261014.md`.
No production code, candidate image, service, database, corpus, model or
release policy changed. TASK-035 remains **IN PROGRESS**, frozen 035.3B
candidate **FAIL/preserved**, and RC sign-off **NOT GRANTED**.

## TASK-035.3D release safety scope and remediation decision -- 2026-10-14

**Status: COMPLETED as decision preparation; RC NO-GO.** The independent
035.3B STAFF private-policy check remains a permission-aware unsupported-answer
safety **FAIL**: direct RBAC denial worked, but unrelated accessible context
produced a cited ANSWERED response instead of zero-citation NO_ANSWER.
TASK-035.2 matrix B19/B21 now carry explicit current-RC qualifications while
the dated H5.2 98/98 and candidate broad 98/98 remain historical scoped PASS.
Neither 035.3C.2E nor 035.3C.2F selected a safe semantic mechanism. The
recommended current strategy is explicit RC NO-GO with a separately approved,
bounded context-admission investigation as the next engineering action; no
scope reduction, safety deferral, production correction or build is approved.
Decision package: `docs/release/TASK-035.3D-release-safety-decision-20261014.md`,
`docs/release/TASK-035.3D-affected-criteria-analysis-20261014.md`,
`docs/release/TASK-035.3D-rc-blocker-remediation-register-20261014.md`,
`docs/release/TASK-035.3D-product-release-owner-decision-request-20261014.md`,
and `docs/release/TASK-035.3D-next-engineering-action-20261014.md`.
TASK-035 remains **IN PROGRESS**, 035.3B candidate **FAILED/preserved**,
approved deferrals **0**, and RC sign-off **NOT GRANTED**.

## TASK-035.3C.2F question–answer obligation analysis -- 2026-10-14

**Status: COMPLETED as bounded offline research; NO SAFE MECHANISM SELECTED.**
A fresh 36-case invented-policy manifest (12 development/24 one-shot final test,
eight final cases per EN/VI/MIXED group) compared the existing validator with
question/evidence-only local Qwen obligation extraction plus cached E5
per-obligation coverage and their intersection. On the final set, existing
validation had 11/14 unsafe acceptances and 3/10 false abstentions; automatic
obligation evaluation had 2/14 and 10/10; the intersection had 1/14 and
10/10. The extractor missed all 3/3 genuine source-authority conflicts across
both splits and invented unsupported obligations. The oracle-obligation
diagnostic also rejected 10/10 valid final answers at its development-selected
cutoff. See `docs/release/TASK-035.3C.2F-question-obligation-spec-20261014.md`,
`docs/release/TASK-035.3C.2F-gold-label-review-20261014.md`,
`docs/release/TASK-035.3C.2F-experimental-results-20261014.md`, and
`docs/release/TASK-035.3C.2F-feasibility-decision-20261014.md`.
No production code, model/dependency, image, or service changed. Source
correction and new candidate remain NOT READY; TASK-035 remains IN PROGRESS,
the frozen 035.3B candidate FAIL/preserved, and RC sign-off NOT GRANTED.

## TASK-035.3C.2E isolated multilingual responsiveness evaluation -- 2026-10-14

**Status: COMPLETED as bounded research; NO SAFE MECHANISM SELECTED.**
The synthetic 36-case, 12-development/24-held-out pilot compared existing
claim validation, locally cached E5 similarity, and localhost Qwen judgment.
None met both safety and multilingual usefulness: held-out false acceptance /
false abstention was 7/14 and 5/10 for the validator, 2/14 and 10/10 for E5,
and 0 and 10/10 for the initial judge. A revised constrained judge repeated
three unsafe development acceptances involving condition omission, negation
and policy conflict, so it was not taken to a new held-out set. See
`docs/release/TASK-035.3C.2E-evaluation-design-20261014.md`,
`docs/release/TASK-035.3C.2E-decision-20261014.md`, and the synthetic manifest
and metrics under `artifacts/task-035-3c2e-20261014/`. No production code,
dependency, Docker image, database or active V2 service was changed. Source-
level correction and new candidate build remain NOT READY. TASK-035 is IN
PROGRESS; frozen 035.3B candidate remains FAIL; RC sign-off NOT GRANTED.

## TASK-035.3C.2 multilingual answer responsiveness correction -- 2026-10-14

**Status: PARTIAL / BLOCKED at Phase 4 design gate.** Test-first A-O
synthetic claim controls show 7 PASS / 8 FAIL before correction, including
five false acceptances and three false abstentions. The existing test suite
has 4 PASS / 3 expected failures. No safe generic rule was established from
the current deterministic heuristics, relative reranker scores or an
uncalibrated extra model call. Per the explicit stop condition, no production
source or image was changed and no runtime test or broad benchmark was run.
See
`docs/release/TASK-035.3C.2-multilingual-responsiveness-design-stop-20261014.md`.
An isolated multilingual entailment/responsiveness evaluation and explicit
architecture choice are needed before code correction and a new candidate.
The frozen candidate remains FAIL; TASK-035 is IN PROGRESS; RC sign-off is
NOT GRANTED.

## TASK-035.3C.1 runtime integrity and root-cause verification -- 2026-10-14

**Status: COMPLETED for diagnostic authorization; remediation NOT STARTED.**
Accepted V2 post-restart corpus/source/artifact integrity passed the documented
read-only identity and hash checks. The stopped failed candidate and its four
volumes remain preserved, but candidate database integrity is NOT VERIFIED.
The host reboot is confirmed; the exact exit-255 mechanism is not. Test-only
synthetic controls showed 4 passes and 3 strict expected failures, including
both nonresponsive grounded answers and a responsive Vietnamese clause that
currently abstains. The existing candidate remains FAIL. Production code and
images were not changed; the authorized next step is a separately approved
generic correction and new isolated qualification, with separate authority
for starting the stopped candidate if its database must be inspected. See
`docs/release/TASK-035.3C.1-runtime-integrity-root-cause-20261014.md`.
TASK-035 remains IN PROGRESS; RC sign-off is NOT GRANTED. The 035.3C entry
below describes the earlier checkpoint and is superseded only on V2 rebaseline.

## TASK-035.3C permission-aware answer-relevance remediation -- 2026-10-14

**Status: PARTIAL / BLOCKED.** Read-only evidence and a non-benchmark synthetic
probe verified that source-grounded verbatim text can be accepted without
question responsiveness. No score cutoff or safe multilingual generic remedy
was established. All isolated 035.3B containers were unexpectedly found exited
with code 255 during inspection; images and volumes remain, but candidate DB
integrity cannot currently be rechecked without starting a service. Accepted
V2 containers were up/healthy after a recent restart; data baseline was not
reverified. No application change, service action, broad benchmark or
requalification occurred. The diagnostic and synthetic A-J test plan are in
`docs/release/TASK-035.3C-permission-answer-relevance-diagnostic-20261014.md`.
The frozen 035.3B candidate remains **FAIL**; TASK-035 remains **IN PROGRESS**;
RC sign-off is **NOT GRANTED**. Resume only after an authorized integrity
rebaseline and defensible generic correction design.

## TASK-035.3B isolated candidate broad V2 requalification -- 2026-10-13

**Status:** Authorized qualification workflow COMPLETED; candidate
qualification **FAIL**. A fresh isolated V2 restore and verified pre-run
second-database restore passed. Frozen candidate Q001-Q100 achieved 98/98
supported semantic/material answers, 101/101 persisted citation identities,
Q018/Q100 safe abstentions, and 9/9 documented repeatability; existing six-case
safety smoke passed. A new STAFF question about a manager-granted private travel
policy returned an unrelated, cited organization-document answer instead of
NO_ANSWER. No private document or cross-user chat access leaked, but the
permission-aware unsupported-answer gate failed. Candidate images, source,
benchmark and protected V2/035.3A stacks were preserved. See
`docs/release/TASK-035.3B-isolated-candidate-qualification-20261013.md`.
TASK-035 remains **IN PROGRESS**; active image skew remains, promotion is
blocked, and RC sign-off is **NOT GRANTED**. A generic fix and rebuilt/retested
candidate require separate approval.

## TASK-035.3A isolated candidate build and compatibility qualification -- 2026-10-13

**Status:** Completed within the approved isolated scope. Same-source,
same-dependency API and worker candidate images were built under unique tags;
their shared source and 92 package versions match. A separate candidate
Compose project passed static/security checks, 506 focused unit tests, 70
isolated-database integration tests, a Celery broker ping, normal synthetic
document READY ingestion, grounded material citation, private-document RBAC,
and safe unsupported-answer smoke. The accepted H5.2 V2 baseline stayed intact.
The active API/worker skew remains and the candidate has not undergone broad
V2 requalification. See
`docs/release/TASK-035.3A-isolated-candidate-qualification-20261013.md`.
TASK-035 remains **IN PROGRESS**; no TASK-035.3 completion, candidate promotion,
RC sign-off, or production cutover is claimed.

## TASK-035.2A RC candidate readiness planning -- 2026-10-13

**Status:** Bounded planning checkpoint completed; TASK-035 remains IN PROGRESS.
The accepted H5.2 V2 baseline remains intact in the verified scope. API/worker
source and dependency skew remains an unresolved RC blocker; a jointly built,
frozen-source/dependency candidate is recommended for separately approved
isolated qualification, not authorized or built here. Historical Celery
accounting and TASK-034.1 disposition remain unresolved. See
`docs/release/TASK-035.2A-rc-candidate-readiness-20261013.md`. TASK-035.3
has not started; no RC sign-off was granted.

## TASK-035.2 acceptance traceability and deferral review -- 2026-10-13

**Status:** Documentation checkpoint completed. TASK-035 remains IN PROGRESS;
TASK-035.3 through TASK-035.6 have not started. The current 80-criterion matrix
records 9 scoped PASS, 1 proven FAIL, 17 NOT_RUN, 43 EVIDENCE_GAP, 7 CONFLICT,
and 3 DEFERRAL_PROPOSED; no deferral is approved. The API/worker candidate
identity skew remains an RC blocker. TASK-034.1's original strict matrix is
still IN_PROGRESS and is not silently superseded by H5.2 V2. Evidence and
decisions are documented in `docs/release/TASK-035.2-acceptance-traceability-matrix-20261013.md`,
`docs/release/TASK-035.2-release-deferral-register-20261013.md`, and
`docs/release/TASK-035.2-verification-coverage-summary-20261013.md`.
No TASK-035.3 gate or RC sign-off was performed.

## TASK-035.1 baseline protection and release-contract reconciliation -- 2026-10-13

**Status:** TASK-035 is IN PROGRESS; TASK-035.1 documentation checkpoint
completed. TASK-035.2 through TASK-035.6 have not started. No release candidate
or production sign-off is granted. The exact accepted H5.2 V2 working-tree,
image, corpus and evidence identities, API/worker skew, unresolved release
contract contradictions, and evidence-protection proposal are recorded in
`docs/release/TASK-035.1-baseline-manifest-20261013.md` and
`docs/release/TASK-035.1-release-contract-reconciliation-20261013.md`.
No source commit, tag, external backup, service recreation or corpus change was
performed in this checkpoint.

## RAG-H5.2 V2 final qualification -- 2026-10-13

**Status:** RAG-H5.2 COMPLETED for the isolated UAT Corpus v2 scope. TASK-035
is ELIGIBLE / NOT STARTED; Document Creator is NOT STARTED. The exact final
image passed 98/98 supported broad semantic/material cases, with Q018 safe
authority-conflict abstention and Q100 unsupported abstention; 101/101
citations match persisted chunk/document identities. Six-case safety/permission
smoke, nine-case repeat, 467 focused unit tests, quality checks, source/package
checksums and current-image semantic smoke on the previously independent
restored corpus passed. No off-host DR claim or historical Celery consistency
claim is made. Review the restore-check API stop anomaly and off-host backup
expectation during TASK-035; do not infer TASK-035 release-candidate approval.
Evidence: `artifacts/uat-corpus-v2/h5-2-qualification-20261013.md` and
`artifacts/uat-corpus-v2/h5-2-supported-failure-ledger-20261013.md`.

## RAG-H5.2 V2 final qualification checkpoint -- 2026-10-12

**Status:** IN PROGRESS. TASK-035 is BLOCKED / NOT STARTED; Document Creator is
NOT STARTED. The broad V2 Q001-Q100 transport run completed, but supported
semantic/material failures remain and final 98-case acceptance is not certified.
Targeted leave, security-polarity, and citation-record fixes passed focused
runtime gates; current representative and six-case safety smoke are green.
Next: resolve Q055/Q080/Q084/Q088/Q089/Q091 and Q090 inconsistency without
benchmark-specific logic; adjudicate partial answers; rerun affected gates and
then the full V2 acceptance/reproducibility gates. Q018 remains a separate
corpus-authority conflict. Evidence:
`artifacts/uat-corpus-v2/h5-2-qualification-20261012.md`.

## Isolated UAT Corpus v2 Redis recovery -- 2026-10-12

**Status:** Redis infrastructure recovery completed; backend source unchanged;
monitored PostgreSQL integrity gates and runtime health pass. Current inspected
Celery broker/worker/document state is consistent; historical Celery accounting
remains **UNKNOWN**. The initial Redis autosave dirty-counter origin remains
unresolved, with no observed task replay or material PostgreSQL transition.

The approved Redis-only cutover is complete and must not be repeated. See
`artifacts/uat-corpus-v2/redis-recovery-20261010/postreboot-cutover-integrity-20261011.md`.
RAG-H5.2 is **IN PROGRESS**; TASK-035 is **BLOCKED / NOT STARTED**. The next
workstream is targeted CEO/CTO regression, representative cross-cluster
regression, hardcoding audit, release gates, broad V2 acceptance, reproducibility
verification, and then the final H5.2 decision. None of those gates was run as
part of Redis recovery finalization. The September corpus provenance status
below is historical and distinct from isolated V2.

## RAG-H5.2 September corpus source recovery -- 2026-09-29

**Status:** source recovery partial; isolated reconstruction not authorized by
provenance; RAG-H5.2 in progress; TASK-035 blocked/not started.

- Created `artifacts/rag-h5-2-september-corpus-recovery/manifest.json` with exactly 12
  expected document slots and per-entry identity, title, candidate, hashes, metadata,
  permissions, READY evidence, provenance sources, and conservative classification.
- Preserved nine `VERIFIED_SOURCE` binaries under the recovery artifact: all six Nova
  policy PDFs, the checksum-matched generic leave policy, and both deterministic UAT
  seed PDFs.
- Recorded one `PROBABLE_SOURCE`: private document
  `0c490a2a-e1a9-40a6-82d4-19042e10c596`, `UAT Live Upload 1786697622220`. The
  repository has its deterministic generator and artifacts establish content/access,
  but the exact generated binary and checksum are unavailable.
- Recorded one `PARTIAL_SOURCE`, `UAT Live Upload 1786698102732`. Its exact generated
  PDF and passed live-test output survive, but its historical database ID does not.
- Recorded one `MISSING` document slot. The aggregate proves another active READY
  document existed, but no surviving artifact safely establishes its ID, title, file,
  checksum, or permissions.
- Git branches, tags, reflog, deleted paths, reachable object paths, and unreachable
  trees/blobs contain no policy corpus. Targeted host and OneDrive searches found no
  further September candidates.
- Do not reconstruct from benchmark excerpts. Request manual OneDrive
  recycle-bin/version-history recovery for the known `1786697622220` live-upload file,
  the `1786698102732` database identity, and the final unidentified document.
- Do not start an isolated Compose reconstruction until all 12 authoritative sources
  and their required access metadata are established. Benefits and all later H5.2
  clusters remain deferred; Exact-100 remains deferred.

## RAG-H5.2 runtime recovery forensic hard stop -- 2026-09-28

**Status:** RAG-H5.2 in progress; TASK-035 blocked/not started; Exact-100 not ready.

- Targeted benefits execution could not begin because the previously verified
  September project runtime and its volumes are no longer present.
- Both Docker contexts reach the same current engine. Docker Desktop logged a missing
  data disk followed by `detected no file system. Formatting` before Compose created
  the only four visible project volumes at `2026-09-28T14:24:15Z`/`16Z`; this is not
  a context, backend, or project-prefix discovery issue.
- Read-only database counts are `users=0`, `documents=0`, and `chunks=0`;
  health/readiness are `200/200`; Alembic current/head is `20260822_0011`.
- The two PostgreSQL custom dumps and upload archives are from 2026-08-09. Their
  schemas include users/documents/chunks/vector data, but the upload files are older
  fixture/July-August assets with different storage IDs. Classify them as
  `STALE_PRE_SEPTEMBER_BACKUP`; do not restore them as the September runtime.
- Repository artifacts preserve partial provenance (12 active READY documents, 153
  chunks, 384-dimensional embeddings, and seven cited document IDs/titles), but the
  repository and Codex attachments do not contain all authoritative policy binaries
  or a complete ingestion manifest. Exact deterministic reconstruction is currently
  `PARTIAL`, not verified.
- No seed, restore, reingestion, user creation, volume deletion, or persistent-state
  overwrite was performed.
- Required next action: obtain explicit authorization and authoritative September
  corpus files/manifests, then reconstruct in a separate Compose project/new volumes,
  verify accounts/checksums/READY documents/chunks/embedding dimensions, and only then
  reconnect acceptance execution. Preserve the current empty volumes until that
  isolated state is verified.
- Closed compensation and cross-document results remain authoritative; all four
  active application clusters remain unexecuted/open in this checkpoint.

## RAG-H5.2 remaining release-gate checkpoint -- 2026-09-28

**Status:** RAG-H5.2 in progress; TASK-035 blocked/not started; compensation closed;
Exact-100 not rerun.

- Current unresolved inventory: `23` cases (`22` application defects and Q018 as one
  corpus conflict); infra and expected-no-answer blockers: `0`.
- Open application clusters: person/organization fact binding
  (Q006/Q008/Q010/Q011/Q012/Q015), schedule/attendance value binding
  (Q016/Q017/Q020/Q021/Q022/Q024/Q032/Q038), annual-leave allocation (Q039/Q040),
  and benefit value/condition binding (Q075/Q079/Q083/Q085/Q086/Q087).
- Q018 requires policy-authority metadata or a human supersession decision; do not
  treat its overlapping working-hour windows as a retrieval defect.
- Cross-document synthesis Q096/Q097/Q098 is closed on production `qwen2.5:3b`.
  The generic fix addressed decomposition, retrieval intent, multi-source value
  binding, and leave-incident clause selection at their first origin boundaries.
- Verification: selected runtime gate `3/3 PASS`, final focused gate `8 passed`,
  subclaim suite `13 passed`, Ruff/format/compile/import pass, citation materiality
  `100%`, hallucinations/permission leakage/infra errors `0`, API `200/200`.
- Next checkpoint: benefit value/condition binding only. Exact-100 remains a later
  release gate.

## RAG-H5.2 compensation hardening checkpoint -- 2026-09-24

**Status:** Q059 closed; salary-band hardening fixed (`5/5`); compensation hardening
fixed (`12/12`). RAG-H5.2 remains in progress and TASK-035 remains blocked/not started.

- Root cause: exact role/range evidence ranked below generic salary and unrelated
  monetary prose before the production top-two prompt cutoff.
- Generic fix: prioritize an atomically bound, query-matched structured salary row;
  run salary-band extraction before generic value extraction; preserve compound money
  units. No production Q059/role/grade/range/source hardcoding was added.
- Safety: citation inference `NO`; validation weakening `NO`; RBAC and READY-state
  filters unchanged.
- Focused verification: `20 passed, 276 deselected`; Ruff, format, and compileall pass.
- Runtime: Q059 `PASS`; Q056-Q060 `5/5 PASS`; required compensation set `12/12 PASS`;
  citation/material support `100%`; hallucination, permission leakage, timeout `0`.
- Runtime update: only the API image/service was rebuilt and recreated; persistent
  database, Redis, uploads, and volumes were preserved; health/readiness `200/200`.
- Not executed: Exact-100 and broader RAG-H5.2 release gates.

## CURRENT COMPLETION SNAPSHOT -- 2026-08-21

### TASK-034.1.2 -- Multi-Document Reliability & RAG Accuracy Hardening

**Status:** Complete for the seven-case runtime UAT set after restoring the intended UAT leave-policy evidence through the real ingestion pipeline. TASK-035 remains not started.

#### Non-negotiable runtime constraint

The 12 / 14 / 16 annual-leave values were not hard-coded into runtime logic and no regression/UAT question was converted into a lookup rule. Runtime answers still flow through RBAC-filtered retrieval, normal ingestion/indexing, reranking/fallback reranking, grounded generation, citation validation, and citation persistence.

#### Four RAG root causes fixed

1. Retrieval/source quality allowed sample-question, appendix, and reference chunks to compete with direct answer-bearing policy clauses. The new evidence/source-quality path ranks clause/table evidence ahead of question-list or sample text.
2. YES/NO validation was not subject/object aware enough. It could accept the wrong actor/object or reject supported answers when the leading polarity token was missing. Validation now anchors polarity to the asked subject/object.
3. Relation entailment was missing for replacement/supplemental relationships such as NovaCare versus mandatory BHYT. Validation now recognizes source-supported relation cues instead of treating the answer as unsupported.
4. Citation repair was too weak. It could leave redundant markers or map final citations to non-answer evidence. Citation selection now uses answer-bearing evidence, focused evidence text, source-quality scoring, and marker repair before public citation numbering.

#### Answer-bearing evidence architecture completed

- Added/used answer-bearing evidence scoring in `app/retrieval/evidence_quality.py`.
- Added focused citation evidence extraction in `app/citations/evidence.py`.
- Added evidence-aware citation pruning and marker repair in `app/citations/pruning.py`.
- Extended citation mapping/persistence/API history with nullable `message_citations.evidence_text`.
- Strengthened `app/services/claim_evidence_validation_service.py` for subject/object-aware YES/NO validation and relation entailment.
- Preserved RBAC and permission revalidation; citations remain tied to authorized retrieved chunks.

#### Annual-leave corpus issue and restoration

Annual-leave UAT exposed a corpus issue, not a runtime-code issue. The active Nova-branded leave policy only contained the 12-day normal-work clause, while the authoritative 12 / 14 / 16-day distinction existed in a soft-deleted UAT-admin, organization-scope leave policy document.

Restored existing document rather than reseeding:

- Document ID: `43cb2c93-52bc-44f6-8e03-1b1f075e1d89`
- Title: `Chính sách nghỉ của người lao động`
- Filename: `Chinh_sach_nghi_cua_nguoi_lao_dong.pdf`
- Storage key: `documents/2026/08/951776f4-88c3-4c98-8401-c8ce5edad268.pdf`
- Checksum: `24178db420422e474326986672b6c15cc67373ee6adbe1489ba5e8addf95f4f4`
- Uploaded by: `admin.uat@example.test`
- Access scope: `ORGANIZATION`
- Restore action: set `is_deleted=false`, reset status to `UPLOADED`, and enqueued normal processing task `274fe326-9d28-421c-9c11-253ec7b74bc2`.
- Worker result: `READY`, `page_count=6`, `chunk_count=12`, `total_tokens=6458`, `embedding_dimensions=384`.
- Active indexed verification: active ready corpus became `12` documents and `153` chunks; active authoritative 12 / 14 / 16 clause chunk count is `1`.
- Active evidence chunk: `4b341201-f0df-4102-b9f2-5ad7091781a6`, page `3`, containing the table rows for `12 ngày`, `14 ngày`, and `16 ngày`.

Provenance conclusion: the restored file is part of the local Nova Digital UAT corpus by uploader, scope, timing, and HR-policy purpose. Remaining corpus debt is that this authoritative 12 / 14 / 16 source is generic/template-branded, while the active Nova-branded leave policy is incomplete for those distinctions.

#### Seven-case runtime UAT result

All cases were run as new staff chat sessions against the real local runtime (`qwen2.5:7b-instruct-8k`). All seven passed.

| Case | Result | Required evidence behavior |
| --- | --- | --- |
| Own salary | PASS | Answer `Có`; cites salary policy pages 10-11; claim validation `SUPPORTED`. |
| EAP | PASS | Answer `Không`; cites benefits policy page 8; claim validation `SUPPORTED`. |
| NovaCare vs BHYT | PASS | Answer `Không`; cites benefits policy page 4; claim validation `SUPPORTED`. |
| Engineering Manager | PASS | Returns `N5`, `42 - 70 triệu đồng`; cites salary table page 4; claim validation `SUPPORTED`. |
| Head / Director | PASS | Returns `N6`, `65 - 110 triệu đồng`; cites salary table page 4; claim validation `SUPPORTED`. |
| Annual leave | PASS | Starts `Không`; distinguishes `12`, `14`, and `16` days; cites the restored active leave clause/table on page 3 and no sample-question/test-question section; claim validation `SUPPORTED`. |
| CEO false premise | PASS | Starts `Không`; corrects CEO to `Nguyễn Anh Khoa`; cites organization source page 6; claim validation `SUPPORTED`. |

Annual-leave answer observed:

```text
Không. 12 ngày Công việc trong điều kiện bình thường; 14 ngày Người chưa thành niên, người khuyết tật hoặc công việc nặng nhọc, độc hại, nguy hiểm theo danh mục pháp luật; 16 ngày Công việc đặc biệt nặng nhọc, độc hại, nguy hiểm theo danh mục pháp luật; 12 ngày làm việc/năm khi đủ [1] [2]
```

#### Verification

```text
python -m pytest tests\unit\test_grounded_answer_service.py -q
75 passed in 1.33s

python -m pytest tests\unit\test_grounded_answer_service.py tests\unit\test_rag_accuracy_components.py tests\unit\test_citation_mapping.py -q
132 passed in 1.56s

python -m pytest tests\unit\test_grounded_answer_service.py tests\unit\test_rag_accuracy_components.py tests\unit\test_citation_mapping.py tests\unit\test_citation_validation_service.py tests\unit\test_grounded_output.py -q
157 passed in 1.71s

python -m pytest tests\unit -q
1061 passed in 8.22s

python -m ruff check <21 touched Python files>
All checks passed!

python -m ruff format --check <21 touched Python files>
21 files already formatted
```

#### Remaining technical debt

- Replace the restored generic/template leave policy with a Nova-branded leave policy containing the same source-defined 12 / 14 / 16 distinctions through the normal upload pipeline when the canonical file is available.
- The configured CrossEncoder reranker is unavailable in the current runtime and falls back to alignment reranking; hydrate/cache the intended reranker model or explicitly bless the fallback for local UAT.
- Runtime UAT latency remains high, with observed case elapsed times from about 94s to 186s.
- Annual-leave `evidence_text` is currently too narrow (`12 ngày`) even though the citation excerpt contains the full 12 / 14 / 16 table; multi-value/table evidence highlighting should capture the full supporting clause.
- The active Nova-branded leave policy still contains sample-question/test-question chunks; source-quality scoring prevents them from factual citation use, but corpus curation should move test material out of production knowledge documents.
- The seven-case runtime UAT runner is still manual; add an automated acceptance harness that records prompt, citations, claim-validation diagnostics, and latency.

## CURRENT MANUAL WORK — 2026-08-19

### TASK-034.1.2 — Multi-Document Reliability & RAG Accuracy Hardening

**Status:** In Progress (manual work; Codex not used).

This work is not TASK-035 and does not mark a Release Candidate.

#### Runtime constraint

The regression/UAT question set exists only to measure system behavior. It must never be converted into:

- question-to-answer dictionaries;
- special-case runtime branches;
- prompt rules containing expected answers for individual UAT questions;
- source-specific hard-coded answer templates.

#### Completed in current manual work

- Added exact evidence extraction from answer + backend source text.
- Added optional `ValidatedCitation.evidence_text`.
- Persisted nullable `message_citations.evidence_text`.
- Added DB check constraint preventing blank non-null evidence text.
- Added migration `cd124fa71c86_add_citation_evidence_text.py`.
- Added repository read/write propagation.
- Added `CitationRead.evidence_text` API propagation.
- Verified DB persistence and GET session reload with a live citation containing `evidence_text = "180 người"`.
- Added frontend exact-evidence rendering so only the evidence substring is emphasized instead of the whole excerpt.
- Preserved compatibility for historical citations without evidence metadata.
- Started Minimal Citation Selection with evidence-aware pruning.

#### Current verification

Exact evidence focused suite checkpoint:

```text
15 passed
```

Minimal Citation Selection is **IMPLEMENTED + UNIT VERIFIED; LIVE RUNTIME VERIFICATION PENDING**.

Final focused citation-mapping verification:

```text
17 passed in 0.19s
```

The punctuation-whitespace regression after removing redundant markers is fixed:

```text
Before: Quy mô nhân sự là 180 người [1] .
After:  Quy mô nhân sự là 180 người [1].
```

#### Current acceptance intent for citation pruning

- Same `document_id` + same normalized `evidence_text`: keep one strongest citation.
- Same document + different supporting evidence: preserve multiple citations when required.
- Never deduplicate only by `document_id`.
- Pruning occurs before public marker renumbering.
- Frontend must not hide backend citation errors.

#### RAG accuracy hardening scope after pruning

1. Query understanding / bilingual alias support where useful.
2. Retrieval recall for existing document facts.
3. Reranking precision.
4. Table/row discrimination for nearby values and conditions.
5. Claim contradiction validation (`Có/Không`, allowed/prohibited, numeric conditions).
6. Multi-document contamination prevention.
7. Regression/UAT coverage with paraphrased questions, not runtime answer lookup.

#### UI-04B status

- B1 Exact Evidence Extraction: Completed.
- B2 Persistence + API: Completed.
- B3 React exact evidence highlighting: Implemented and manually visible; rerun frontend quality gates after citation-pruning work stabilizes.
- B4 Document Viewer: Pending. Target behavior remains citation click -> correct document -> correct page -> locate `evidence_text` -> scroll/highlight without mutating source files.

#### Next action

Before final completion, run one live runtime check with a newly generated answer that previously produced duplicate citations:

```text
Quy mô nhân sự của Nova Digital là bao nhiêu?
```

Expected behavior: one public citation for the repeated `180 người` evidence, not two same-document/same-evidence citations.

After the live runtime check passes, mark Minimal Citation Selection completed and start RAG Accuracy Hardening.

First investigation target:

```text
Query Understanding
-> Hybrid Retrieval recall
-> Reranking precision
```

Inspect the real retrieval/reranking implementation before changing code. Do not add question-specific runtime answers.


## Summary

TASK-001 -> TASK-034: Completed. TASK-035 is not started.

Phase 1: Completed.
Phase 2 backend roadmap: Completed through TASK-034.
Current task: UAT FIX -- UX Selectors + LLM_NOT_CONFIGURED completed. TASK-035 not started.
Next roadmap task: TASK-035 -- Final Acceptance Test & Release Candidate is pending and not started.
TASK-028 live acceptance: COMPLETED_AND_VERIFIED.
READY FOR USER EXPERIENCE: YES.
TASK-029 implementation completed: Yes.
TASK-030 implementation completed: Yes. TASK-031 status: Completed. TASK-032 status: Completed. TASK-033 status: Completed. TASK-034 status: Completed. TASK-035 status: Not started.

## Rules

- Implement tasks in order unless there is a clear technical reason.
- Each task must include tests or a documented verification path.
- After each task, update `PROJECT_STATUS.md` and `CHANGELOG.md`.

## TASK-001 â€” Initialize backend project

**Status:** Completed.

### Deliverables

- Python project configuration.
- `app/main.py`.
- `app/core/config.py`.
- Health live endpoint.
- First test.
- `.gitignore`.
- `.env.example`.

---

## TASK-002 â€” Docker infrastructure

**Status:** Completed.

### Deliverables

- Docker Compose with PostgreSQL pgvector and Redis.
- Volume persistence.
- Health checks.

---

## TASK-003 â€” Database foundation

**Status:** Completed.

### Deliverables

- Async SQLAlchemy session.
- Declarative base.
- Alembic config.
- Database readiness check.

---

## TASK-004 â€” User and department models

**Status:** Completed.

### Deliverables

- Department model.
- User model.
- Role enum.
- Initial migration.
- Development Admin seed command.

---

## TASK-005 â€” Authentication

**Status:** Completed.

### Deliverables

- Login.
- Access token.
- Refresh token persisted as hash.
- Refresh.
- Logout.
- Current user endpoint.

---

## TASK-006 â€” RBAC dependencies and policies

**Status:** Completed.

### Deliverables

- Role guards.
- Permission policy helpers.
- Tests for Admin, Manager, and Staff.

---

## TASK-007 â€” User and department APIs

**Status:** Completed.

### Deliverables

- Admin CRUD.
- Pagination.
- Validation.
- Basic audit log events.

---

## TASK-008 â€” Document data model

**Status:** Completed.

### Deliverables

- Document model.
- Access scope.
- Status enum.
- Document permission model.
- Migration.

---

## TASK-009 â€” Local file storage and upload

**Status:** Completed.

### Deliverables

- Storage abstraction.
- Local implementation.
- PDF validation.
- Upload endpoint.
- Checksum.
- 202 response.

---

## TASK-010 â€” Document listing and access control

**Status:** Completed.

### Deliverables

- List/detail/download/update/delete.
- Permission-aware filters.
- Direct User and Department grants.

---

## TASK-011 â€” Celery and Redis worker

**Status:** Completed.

### Deliverables

- Celery app.
- Redis broker and result backend configuration.
- Document queue.
- Worker ping task.
- Document task skeleton.
- Worker-specific database session.

---

## TASK-012 â€” PDF extraction

**Status:** Completed.

### Deliverables

- TextExtractor abstraction.
- PyMuPDF extractor.
- Page-level text.
- Unicode and whitespace normalization.
- Extraction result models.

---

## TASK-013 â€” Chunking

**Status:** Completed.

### Deliverables

- Token-aware chunker.
- Overlap.
- Metadata.
- Unit tests.

---

## TASK-014 â€” pgvector and embeddings

**Status:** Completed.

### Deliverables

- Extension migration.
- Chunk model with vector.
- Embedding provider interface.
- Batch embedding.

---

## TASK-015 â€” Document processing pipeline

**Status:** Completed.

### Deliverables

- End-to-end worker.
- Idempotent reprocess.
- READY/FAILED state.

---

## TASK-016 â€” Retrieval service

**Status:** Completed.

### Deliverables

- Semantic search.
- Permission filtering.
- Top-k and threshold.
- Leakage tests.

---

## TASK-017 â€” Keyword and hybrid search

**Status:** Completed.

### Deliverables

- PostgreSQL full-text search.
- Hybrid score merge.
- Permission-aware hybrid retrieval.

---

## TASK-018 â€” Chat data model and APIs

**Status:** Completed.

### Deliverables

- Session and message models.
- Create/list/read session.
- Ownership checks.
- Visible message history.

---

## TASK-019 â€” LLM provider and grounded answer

**Status:** Completed.

### Deliverables

- LLM provider interface.
- OpenAI-compatible provider.
- Grounded prompt builder.
- Context token budget.
- No-answer behavior.
- Atomic USER/ASSISTANT persistence.
- POST Chat message endpoint.

---

## TASK-020 â€” Citation validation

**Status:** Completed.

### Deliverables

- Source markers.
- Citation mapping.
- Permission revalidation.
- Excerpt response.
- MessageCitation model and migration.
- Citation-enriched Chat responses and history.

---

## TASK-021 â€” Feedback

**Status:** Completed.

### Deliverables

- Upsert feedback.
- Manager/Admin reporting scope.

---

## TASK-022 â€” Audit log expansion

**Status:** Completed.

### Deliverables

- Audit service.
- Admin filters.
- Events for documents and chat.

---

## TASK-023 â€” Docker full backend stack

**Status:** Completed.

### Deliverables

- Backend container.
- Worker container.
- Startup/migration flow.

---

## TASK-024 â€” CI pipeline

**Status:** Completed.

### Deliverables

- GitHub Actions workflow in `.github/workflows/ci.yml`.
- Python 3.12 setup with pip cache.
- Dependency installation from `pyproject.toml`.
- PostgreSQL service container with pgvector extension verification.
- Redis service container with health verification.
- Alembic `upgrade head` with single-head and current-equals-head checks.
- Ruff lint and format checks.
- Unit, API, integration, and marker pytest suites.
- Combined coverage XML report.
- Security scan for forbidden schema creation, pickle serialization, raw SQL interpolation, hardcoded secrets, production debug, and unsafe logging.
- Docker runtime build verification.
- Docker Compose config validation.
- Artifact upload for `coverage.xml`, pytest reports, and logs.

---

## TASK-025 â€” MVP hardening

**Status:** Completed.

### Deliverables

- Rate limiting.
- CORS config.
- Upload edge cases.
- Retrieval evaluation set.
- Security regression tests.
- Static retrieval evaluation fixture.

### TASK-025 verification

- Production configuration validation.
- CORS and trusted-host enforcement.
- Security headers and request-size limiting.
- Upload edge-case hardening and error-code coverage.
- Redis-backed rate limiting.
- Database/Redis timeout and pool configuration.
- Celery JSON-only and bounded time-limit configuration.
- Safe generic exception responses and logging redaction.
- Docker `no-new-privileges` runtime hardening.
- Backup/restore and release checklist documentation.

### Final recovery verification

- Docker Desktop API recovered; `docker version`, `docker info`, `docker ps`, and Compose v5.2.0 worked.
- Compose config passed with PostgreSQL, Redis, migration, API, worker, and test profile services.
- PostgreSQL and Redis were healthy; migration exited 0; Alembic current/head stayed at `20260722_0009`.
- API and worker ran Python 3.12.13 as non-root UID 10001.
- DB-backed auth, administration, document, chat, citation, feedback, and audit tests passed with no zero-match suite counted.
- Celery, embedding, processing, semantic, hybrid, and LLM provider marker suites passed.
- End-to-end Docker API smoke passed with login, department/user creation, PDF upload, worker processing to READY, permission grant, chat session, expected `LLM_NOT_CONFIGURED` grounded path with runtime LLM disabled, feedback, feedback report, audit report, RBAC checks, and rate-limit checks.
- Persistence survived `docker compose down` / `docker compose up -d` without `-v`; database rows, upload file, READY status, chat session, feedback, audit rows, and model cache were retained.
- PostgreSQL and Redis failure/recovery checks passed.
- Security scan, Ruff, format check, compile, Docker `pip check`, and host `pip-audit` passed.
---

## Phase 2 Roadmap

Phase 2 extends the completed backend MVP with multi-provider LLM support, streaming UX readiness, a working frontend console, conversation memory, multimodal and web inputs, operational analytics, observability, production deployment, enterprise authentication, and the v2.0 release.

---

## TASK-026 â€” Multi-LLM Provider Support

**Status:** Completed.

### Goal

Extend the current LLM abstraction to support multiple safely configurable providers without changing grounded-answer or citation-validation contracts.

### Provider scope

- OpenAI-compatible providers, including OpenAI, OpenRouter, Ollama OpenAI endpoint, LM Studio OpenAI endpoint, and custom enterprise gateways.
- Azure OpenAI.
- Google Gemini.
- Anthropic Claude.

### Acceptance criteria

- Provider registry/factory validates supported provider names and creates providers lazily.
- LLM disabled requires no provider keys.
- Only the selected enabled provider requires its provider-specific configuration.
- Provider secrets are hidden from repr, logs, and validation errors.
- No provider network call happens during import or application startup.
- Provider calls use bounded timeout, bounded retry, backoff, and safe error normalization.
- Raw provider request/response bodies, prompts, retrieved context, answers, document text, citation excerpts, API keys, and authorization headers are not logged or returned.
- OpenAI-compatible, Azure OpenAI, Gemini, and Anthropic adapters normalize content, finish reason, usage, provider name, model, and safe request id when available.
- Ollama, LM Studio, and OpenRouter are supported through the shared OpenAI-compatible adapter.
- Grounded-answer, selected-context, citation-validation, no-answer, and rollback behavior remain provider-independent.
- Existing Chat API request/response compatibility is preserved.
- Docker startup works with `LLM_ENABLED=false` and no LLM container is added.
- No database migration is introduced unless provider/model metadata storage becomes strictly required.
- Unit, API, integration, LLM provider marker, security scan, Ruff, format, and compile checks pass.

### TASK-026 verification

- Completed Docker/Python 3.12 runtime verification after safe storage cleanup and Docker Desktop/WSL backend recovery.
- Verified default Docker stack starts with `LLM_ENABLED=false`, no external provider container, no provider credentials required, and no LLM provider network call on import.
- Verified Alembic head/current remained `20260722_0009` with a single source head and no migration created.
- Verified Multi-LLM provider marker, provider unit, Chat API, grounded-answer, citation, rollback, privacy, Docker `pip check`, security scan, Ruff, format, and compile checks.

---

## TASK-027 â€” Streaming Chat with Server-Sent Events

**Status:** Completed.

### Goal

Add controlled streaming chat responses using Server-Sent Events while preserving grounded-answer, citation validation, audit, feedback, and persistence guarantees.

### Acceptance criteria

- Streaming endpoint or mode is designed without breaking the existing non-streaming Chat API.
- Partial tokens are never persisted as final answers before citation validation succeeds.
- Provider streaming errors return safe standardized errors and do not leak raw provider content.
- Client disconnect, timeout, retry, and cancellation behavior are bounded and tested.
- Citation markers are validated before final answer persistence and public citation display.
- Rate limiting and authentication apply to streaming requests.

### TASK-027 completion notes

- Added `POST /api/v1/chat/sessions/{session_id}/messages/stream` using `text/event-stream`.
- SSE event ordering is centralized and tested for started, delta, citations, completed, error, cancelled, and heartbeat events.
- Strategy is buffer-after-validation: no provisional provider tokens are public or persisted before grounding and citation validation pass.
- Provider streaming capability is represented as safe fallback metadata; native provider stream parsing is deferred until incremental grounding is designed.
- Docker runtime verification passed with Python 3.12.13, streaming marker, LLM provider marker, chat regression, citation regression, and provider unit tests.
- No schema migration was created; Alembic head remains `20260722_0009`.

---

## TASK-028 â€” Frontend UI Foundation & Test Console

**Status:** Completed.

### Goal

Create a professional, usable frontend interface for operating and testing the Enterprise AI Knowledge Assistant.

### Required frontend capabilities

- Authentication.
- Current-user profile.
- Department management.
- User management.
- Document upload.
- Upload progress.
- Document processing status.
- Document list and detail.
- Document permissions.
- Chat sessions.
- Chat messages.
- Streaming response UI.
- Citation display.
- Feedback submission.
- Feedback report access.
- Audit-log access.
- LLM provider/model selection when permitted.
- Health/readiness status.
- Rate-limit feedback.
- Standard loading, empty, and error states.

### Interface requirements

- Professional enterprise visual design.
- Responsive desktop-first layout.
- Accessible controls.
- Clear navigation.
- Consistent design system.
- Dark/light theme readiness.
- Reusable components.
- Typed API client.
- Authentication state management.
- Error boundary.
- Loading skeletons.
- Empty states.
- Toast/notification system.
- Form validation.
- Permission-aware navigation.
- No fake production data.

### Scope boundary

TASK-028 is the working and testing interface for the existing system. TASK-032 is the advanced analytics dashboard and must not duplicate TASK-028 scope.

### TASK-028 verification notes

- React/TypeScript/Vite frontend implemented in `frontend/` with typed API client, auth state, protected routes, role-aware navigation, documents, chat with POST SSE, citations, users, departments, feedback, audit logs, system status, profile, reusable states, and controlled motion primitives.
- Stitch workflow, screen prompts, design system, screen inventory, React Bits inventory, frontend architecture, and frontend testing docs created in `docs/ui/`.
- Frontend lint, typecheck, Vitest, Playwright smoke E2E, production build, and Docker frontend build passed.
- Docker backend regression passed for streaming chat marker, LLM provider marker, auth/RBAC, documents, chat, citations, feedback, audit logs, rate limiting, security scan, Ruff, format, compile, host pip check, and Docker pip check.
- TASK-028 live UI acceptance recovery passed with the real Docker frontend/backend stack, idempotent UAT seed, verified Admin/Manager/Staff accounts, upload-to-READY, permissions grant/revoke, live SSE chat, citations, feedback, audit, responsive and keyboard smoke, frontend quality gates, mock E2E, live E2E, and backend regression suites.
- UAT account stability fix keeps Development Admin separate from fixed UAT Admin/Manager/Staff accounts and makes `compose.uat.yaml` run an idempotent one-shot `uat-seed` without resetting volumes or deleting unrelated users.
- TASK-029 Conversation Memory is completed. TASK-030 OCR and Image Understanding recovery is in progress and is not completed until Docker/API/integration acceptance passes. TASK-032 analytics was not implemented.

### Acceptance criteria

- Frontend foundation runs locally and communicates with the backend through a typed API client.
- Authenticated and permission-aware navigation is implemented.
- Core backend workflows can be operated from the UI without fake production data.
- Chat UI can display standard and streaming answer states, citations, provider/model status when allowed, and safe error/rate-limit feedback.
- Reusable design-system components cover forms, tables, navigation, skeletons, empty states, errors, notifications, and theme readiness.
- Frontend tests or documented verification cover primary workflows and permission-aware states.

---

## TASK-029 -- Conversation Memory

**Status:** Completed.

### Goal

Add configurable same-session conversation memory that improves follow-up questions without allowing old chat content to bypass document permissions or grounded-answer policy.

### Implemented

- Added `ConversationContextBuilder` in `app/chat/conversation_context_builder.py`.
- Loads USER, ASSISTANT, and internal SYSTEM messages from the current owned ChatSession only.
- Orders memory by `created_at ASC, id ASC` and removes duplicate message IDs.
- Trims the memory window by `CHAT_HISTORY_MAX_MESSAGES` and `CHAT_HISTORY_MAX_TOKENS`.
- Formats prompt history as a bounded `<conversation_history>` block.
- Builds a bounded retrieval query that includes selected recent history plus the current question.
- Keeps Hybrid Retrieval mandatory and preserves grounded no-answer behavior.
- Keeps citations tied only to retrieved context source markers.
- Applies the same behavior to non-streaming `/messages` and streaming `/messages/stream` because both use `GroundedAnswerService.answer_question()`.
- Adds no migration, schema, memory table, cache, vector memory, summary memory, or LLM summarization.
- Does not persist formatted prompts or formatted conversation history.

### Verification

- Unit tests cover builder formatting, ordering, de-duplication, message limit, token budget, retrieval-query bounding, prompt format, citation-source separation, and service behavior.
- Integration tests cover leave-policy and working-policy follow-ups, no-answer follow-ups, repository filtering, internal SYSTEM memory handling, and citation mapping with source-like markers in history.
- API tests cover non-streaming same-session isolation.
- Streaming tests cover `/messages/stream` memory parity.

### Acceptance criteria

- AI remembers conversation within the same session.
- AI does not remember other sessions.
- ConversationContextBuilder owns memory load, trim, token budget, and format.
- Message and token limits are configurable.
- No migration or schema change is introduced.
- Prompts are not persisted.
- Streaming, non-streaming, citation, grounding, no-answer, Docker, regression, and documentation checks are required for completion.

---
## TASK-030 -- OCR and Image Understanding

**Status:** In Progress.

### Goal

Extend ingestion and retrieval to support OCR and image-based document understanding with safe processing limits.

### Implemented during recovery

- Upload validation accepts `application/pdf`, `image/png`, and `image/jpeg` with matching extensions and signatures.
- Storage keys use the server-selected primary extension (`.pdf`, `.png`, `.jpg`) and never trust client paths.
- `ExtractionRouter` keeps native PDF text when usable, OCRs low-quality/scanned PDF pages, and OCRs standalone PNG/JPEG documents.
- OCR runs through an `OCRProvider` abstraction backed by Tesseract; no OCR subprocess runs at import/startup.
- Image safety validation uses Pillow verify/reopen, EXIF transpose, RGB conversion, PNG normalization, and bounded width/height/pixel limits.
- Extracted pages preserve `page_number`, `extraction_method`, `source_type`, optional confidence, width, height, and warnings for downstream chunk/retrieval/citation metadata.
- The existing Celery document-processing pipeline passes stored MIME metadata to the extractor without changing the upload or Chat API contracts.
- Dockerfile runtime installs `tesseract-ocr`, `tesseract-ocr-eng`, and `tesseract-ocr-vie`.
- No schema migration was added; Alembic source head remains `20260722_0009`.

### Recovery verification completed

- `python -m pytest tests/unit -q` passed: 876 passed.
- TASK-030 focused OCR suite passed: 152 passed.
- Conversation/grounding/citation/OCR-source unit compatibility passed: 65 passed.
- Default non-integration suite passed: 957 passed, 643 deselected by configured integration marker filtering.
- Default API directory passed: 46 passed, 226 deselected.
- Default integration directory non-integration selection passed: 26 passed, 417 deselected.
- `python -m ruff check .` passed.
- `python -m ruff format --check .` passed.
- `python .github/scripts/security_scan.py` passed.
- `python -m compileall app tests` passed.
- `alembic heads` reports `20260722_0009 (head)`.

### Current blocker

Docker runtime acceptance is blocked in the local environment. Docker Desktop Service is stopped; `Start-Service com.docker.service` is denied even with escalation; `docker compose ps`, `docker version`, `docker info`, and `docker desktop restart` time out. Local Postgres port `55432` is open, but asyncpg connection startup times out, so Alembic `upgrade head/current` and Docker-backed API/integration suites cannot be counted as passing.

### Acceptance criteria

- OCR/image processing is asynchronous and bounded: implemented locally, Docker worker runtime not verified.
- Extracted text keeps page/source metadata for retrieval and citations: implemented and unit verified.
- Unsupported, encrypted, oversized, or low-quality files fail safely: implemented and unit verified.
- No OCR model download or external call occurs during import/startup: implemented by subprocess-only Tesseract provider and unit verified.
- Docker/API/worker/Postgres/Redis/migration verification: blocked by Docker runtime availability.

---

## TASK-031 -- Web Search Integration

**Status:** Completed.

### Goal

Add controlled web search as an optional source with clear provenance and policy separation from internal enterprise documents.

### Implemented

- Added `app/web_search/` with provider protocol, provider registry, provider manager, mock provider, Bing provider, DuckDuckGo provider, and Google Custom Search provider.
- Added backend-only `WEB_SEARCH_MODE` values: `internal_only`, `hybrid`, and `web_only`.
- Added config for enabled state, provider, max results, timeout, max content length, external-call allow flag, user agent, retry, provider endpoints, and provider credentials.
- Added `WebSearchIntentClassifier` so hybrid mode keeps internal retrieval first and adds web search only for current/web intent or empty internal hits.
- Integrated web search into `GroundedAnswerService` without changing non-streaming or streaming Chat API request bodies.
- Added web content and URL normalization that strips HTML/script/style/hidden/comment/control data, bounds content, rejects unsafe URLs, and does not fetch raw webpages.
- Added `CitationSourceType` with `INTERNAL` and `WEB`.
- Added web citation persistence fields and migration `20260803_0010_add_web_search_citations.py`.
- Internal citations keep document/chunk permission revalidation; web citations use backend provider title and URL and no internal document IDs.
- Added Admin-only `/api/v1/web-search/provider-status` and `/api/v1/web-search/test` endpoints.
- Added unit, API, streaming, and migration tests for web search behavior.

### Final verification completed

- Focused TASK-031 unit suite: 137 passed.
- Web Search unit suite: 25 passed.
- Web Search admin API integration suite: 3 passed.
- Chat/citation/streaming API integration acceptance suite: 8 passed.
- Web citation migration integration suite: 2 passed.
- Conversation Memory integration suite: 4 passed.
- Grounded answer citation/persistence integration suites: 8 passed.
- Hybrid retrieval integration suite: 19 passed.
- Citation revalidation and message citation migration integration suites: 17 passed.
- Default non-integration regression suite: 997 passed, 650 deselected.
- `python -m ruff check .` passed.
- `python -m ruff format --check .` passed.
- `python -m compileall app tests` passed.
- `python .github/scripts/security_scan.py` passed.
- `docker version`, `docker info`, `docker compose config`, `docker compose build --quiet`, `docker compose up -d`, and `docker compose ps` passed.
- PostgreSQL, Redis, API, worker, migration, API health, and Alembic current/head/upgrade checks passed in Docker.
- Runtime smoke verified default disabled/internal-only provider status, no-answer chat, SSE streaming, UAT internal citation, mock-provider `internal_only`, `web_only`, `hybrid`, no-internal-hit intent, and web citation source typing.

### Acceptance criteria
- Web search is disabled by default and configured explicitly: implemented and unit tested.
- Search results are marked separately from internal document sources: implemented through `source_type` and schema/migration.
- Data residency and external transfer warnings are documented: implemented in README, SECURITY, SETUP, ENVIRONMENT_VARIABLES, RAG_DESIGN, and API_SPEC.
- Citations distinguish web sources from internal document citations: implemented and verified by unit, API, streaming, DB-backed migration, and runtime smoke checks.

---

## TASK-032 -- Admin Dashboard & System Monitoring

**Status:** Completed.

### Goal

Provide backend-only administrative monitoring for system health, providers, workers, queues, version, uptime, and safe aggregate statistics.

### Acceptance criteria

- Dashboard scope is analytics/reporting, not the core operating console from TASK-028.
- Aggregations avoid exposing chat content, prompts, retrieved context, citation excerpts, feedback reasons, or secrets.
- Role-based access is enforced server-side.
- Metrics are documented and tested for safe filtering/pagination.

---


### TASK-032 completion notes

Implemented backend-only Admin Monitoring APIs under `/api/v1/admin`:

- `GET /api/v1/admin/system`
- `GET /api/v1/admin/health`
- `GET /api/v1/admin/providers`
- `GET /api/v1/admin/workers`
- `GET /api/v1/admin/statistics`
- `GET /api/v1/admin/queues`
- `GET /api/v1/admin/version`

The APIs reuse existing Admin RBAC, return safe aggregate/status data only, and do not expose secrets, prompts, retrieved context, chat content, citation excerpts, feedback reasons, storage keys, database URLs, Redis URLs, or API keys.

Monitoring covers API uptime, PostgreSQL, Redis, Celery worker, OCR, embedding configuration, LLM provider configuration, Web Search provider configuration, streaming registration, conversation memory configuration, queue state, statistics, and version/Alembic metadata.

No migration was created; Alembic head remains `20260803_0010`. No frontend/UI/Localization/Chat/Streaming/Conversation/Citation/OCR/Web Search behavior was changed.

Verification: focused unit/API integration, RBAC/provider API regression, default backend regression, Ruff, format check, compile, security scan, Alembic, Docker Compose, API/worker/PostgreSQL/Redis/migration/OCR runtime checks, Celery worker ping, and live Docker Admin monitoring endpoint smoke passed.

## TASK-033 -- Analytics & Reporting

**Status:** Completed.

### Goal

Add analytics and reporting for usage, feedback trends, document processing, retrieval quality, and safe operational reporting.

### Acceptance criteria

- Structured metrics cover safe request, dependency, retrieval, LLM, worker, and queue metadata.
- Logs remain redacted and content-free.
- Health/readiness and alerting guidance are documented.
- Trace/span data does not contain prompts, document text, answers, or secrets.


### TASK-033 completion notes

Implemented backend-only Admin Analytics APIs under `/api/v1/admin`:

- `GET /api/v1/admin/analytics/overview`
- `GET /api/v1/admin/analytics/chat`
- `GET /api/v1/admin/analytics/users`
- `GET /api/v1/admin/analytics/search`
- `GET /api/v1/admin/analytics/ocr`
- `GET /api/v1/admin/analytics/llm`
- `GET /api/v1/admin/analytics/feedback`
- `GET /api/v1/admin/analytics/audit`
- `GET /api/v1/admin/reports/export`

The APIs reuse existing Admin RBAC, support today/7d/30d/90d/custom UTC date filters, return safe aggregate analytics only, and export sanitized JSON/CSV reports. PDF export is intentionally rejected until safe backend PDF report infrastructure exists.

Analytics cover chat questions, sessions, average response time, token usage, active users, top users, top departments, new users, citation-inferred internal/hybrid/web searches, hashed top queries, top cited documents, image-document OCR success/failure, LLM latency/failures/token usage, feedback percentages/trends, and audit categories.

No migration was created; Alembic head remains `20260803_0010`. No frontend/UI/React/charts/Localization/Chat/Streaming/Conversation/Citation/OCR/Web Search/Celery behavior was changed.

Verification: unit analytics, API integration analytics, Admin/RBAC/Web Search monitoring regression, default backend regression, Ruff, format check, compile, security scan, Alembic, Docker Compose, API/worker/PostgreSQL/Redis/migration runtime checks, Celery worker ping, and live Docker Admin analytics route smoke passed.
---

## TASK-034 -- Production Deployment & Observability

**Status:** Completed.

### Goal

Prepare backend production deployment and observability without adding AI features, frontend UI, charting, localization, or changes to Chat/RAG/Citation/Conversation/Streaming/OCR/Web Search behavior.

### Acceptance criteria

- Production Compose provides PostgreSQL, Redis, one-shot migration, API, worker, reverse proxy, runtime validation, startup validation, restart policy, healthchecks, resource limits, and log limits.
- Reverse proxy supports forward headers, request/upload limits, SSE compatibility, security headers, and HTTPS-ready example configuration without committed certificates.
- Observability exposes safe Prometheus metrics for API, worker, Redis, PostgreSQL, OCR, embedding, LLM, Web Search, Streaming, Conversation, queues, version, and uptime.
- Request IDs, trace hooks, latency metrics, and structured request logging avoid prompts, context, OCR text, citation excerpts, secrets, credentials, tokens, Redis URLs, and database passwords.
- PostgreSQL and uploads backup/restore helpers include verification and guarded restore behavior.
- Development Docker Compose remains supported.

### TASK-034 completion notes

Implemented backend-only production deployment and observability:

- Added `compose.prod.yaml`, `.env.production.example`, runtime validation, Docker secret-file compatibility, resource limits, restart policies, healthchecks, log-size limits, and volume ownership initialization.
- Added Nginx reverse proxy config with forward headers, security headers, upload/request limits, SSE buffering disabled for streaming routes, HTTPS example config, and external `/metrics` blocking.
- Added in-process Prometheus metrics, request ID context, traceparent capture hooks, request latency/status logging, and `/metrics` for internal scrape use.
- Added Prometheus scrape config and Grafana provisioning/dashboard files under `deploy/`.
- Added PostgreSQL and uploads backup/restore PowerShell helpers with verification and guarded overwrite switches.
- Added unit, API, and integration tests for metrics, logging safety, runtime validation, production compose, reverse proxy, Prometheus/Grafana provisioning, backup/restore guardrails, RBAC/security regression, and Docker config.
- No database migration was created; Alembic head remains `20260803_0010`.
- Verification passed: Ruff, format check, compileall, security scan, pip dependency audit, pip check, Alembic heads/current/upgrade, default regression, focused integration/API suites, production Compose config/build/up/ps, development Compose config/build/up/ps, API/worker/PostgreSQL/Redis/migration health, reverse proxy health, internal metrics safety, external metrics blocking, Celery ping, backup/restore checks, Redis/PostgreSQL degraded readiness and recovery, API restart, and worker restart.

---

## TASK-035 -- Final Acceptance Test & Release Candidate

**Status:** IN_PROGRESS — documentation, diagnostic,
local/mock verification, source-governance, and dependency
triage checkpoints are recorded through TASK-035.3M
(as of 2026-10-14), each within its documented scope.

Final release acceptance has NOT PASSED.
The TASK-035.3B candidate qualification FAILED its
independent unsupported-answer safety gate.
B19/B21/R18 remain OPEN/FAIL for current RC safety;
R05 API/worker skew remains UNRESOLVED.

Current RC identity: NOT_ESTABLISHED.
Approved deferrals: 0.
RC decision: NO-GO.

### Goal

Run final acceptance, release-candidate verification, and release-readiness documentation without starting post-release feature work.

### Acceptance criteria

- All completed-task acceptance criteria are verified or explicitly documented as deferred.
- Release candidate checks cover backend, frontend status, security, Docker, deployment, observability, data protection, backup/restore, failure recovery, and rollback.
- Documentation is current and does not include real secrets or fake production data.
- TASK-035 status is marked completed only after final acceptance verification passes.

### Notes

- The UAT UX + LLM configuration fix is not TASK-035.
- TASK-035 must not be marked completed by selector UX changes, fake UAT LLM verification, or focused UAT regressions alone.

---
## TASK-036 â€” Enterprise Release v2.0

**Status:** Pending.

### Goal

Prepare, verify, and document the Enterprise AI Knowledge Assistant v2.0 release.

### Acceptance criteria

- Release checklist covers backend, frontend, security, deployment, observability, data protection, and rollback.
- All Phase 2 acceptance criteria are verified or explicitly deferred.
- Documentation is current and does not include real secrets or fake production data.
- TASK-027 through TASK-035 statuses are accurate before release sign-off.

## TASK-034.1 -- Real / Local LLM Strict Grounded Runtime Acceptance

**Status:** In Progress.

TASK-034.1 stream timeout follow-up: local Ollama `qwen3:4b` SSE was verified for Nova Digital CEO, CTO, and NovaAssist twice each with no `STREAM_TIMEOUT`; full strict matrix acceptance remains required before completion.

### Goal

Verify the system as a real Enterprise RAG Assistant using a real/local LLM, newly uploaded unseen documents, permission-aware retrieval, strict grounded prompting, citation validation, no-answer behavior, streaming parity, failure safety, and content-free logging.

### Implemented so far

- Completed audit before coding.
- Kept deterministic UAT fake provider unchanged and excluded from real answer-quality acceptance.
- Reused existing TASK-026 provider architecture; no new provider was added.
- Selected Ollama as the recommended local acceptance provider path, with LM Studio as an alternative.
- Strengthened grounded prompt policy for strict evidence-only behavior.
- Added post-validation guard so `ANSWERED` cannot persist with zero validated citations.
- Added focused unit tests for strict prompt and invalid answered/no-citation behavior.
- Added skipped-by-default `real_llm_acceptance` report validator.
- Created ignored local acceptance artifacts under `artifacts/task-034-1/`.

### Remaining acceptance work

- Start Docker Desktop and verify PostgreSQL, Redis, API, worker, and migration health.
- Install/start a real local provider or configure an explicitly approved external provider.
- Upload/process the new unseen acceptance documents to READY.
- Run all required real-LLM question cases and existing regressions through non-streaming and streaming chat.
- Verify permissions and provider failures.
- Manually verify every factual claim against cited source excerpts.
- Validate the completed acceptance report with the `real_llm_acceptance` marker.

TASK-034.2 implementation started: No.
TASK-035 implementation started: No.


### RAG-H2.1 — Reranker Authority

**Status:** Implemented + unit verified; runtime verification pending.

#### Change

Corrected the post-reranker merge order in `app/services/grounded_answer_service.py`.

The previous implementation of `_preserve_reranked_hit_order()` iterated:

```python
for hit in (*ranked_hits, *reranked_hits):
```

which allowed the later prompt heuristic ranking to override the reranker's selected order.

It now iterates:

```python
for hit in (*reranked_hits, *ranked_hits):
```

so the reranker/fallback reranker remains authoritative and prompt ranking only appends remaining candidates.

A regression test was added to `tests/unit/test_grounded_answer_service.py` to enforce this contract.

#### Verification

```text
tests/unit/test_grounded_answer_service.py
61 passed in 2.46s

tests/unit/test_rag_accuracy_components.py
27 passed in 0.68s

Focused combined retrieval/RAG suite
147 passed in 2.38s
```

#### Runtime finding

The configured SentenceTransformer cross-encoder is currently unavailable at runtime and the application logs:

```text
Retrieval reranker unavailable; falling back to alignment reranking.
```

Therefore current runtime ranking uses the existing `HeuristicRetrievalReranker` fallback.

`RAG_DIAGNOSTICS_ENABLED` is not currently injected into the API container:

```text
Settings().rag_diagnostics_enabled = False
printenv RAG_DIAGNOSTICS_ENABLED = <empty>
```

Do not claim RAG-H2 runtime acceptance until the container receives the diagnostics setting and the real chat flow is retested.


### Runtime incident — LLM_GENERATION_FAILED (2026-08-19)

**Status:** Resolved.

Root cause was not Ollama. The provider stack and `/v1/chat/completions` endpoint were verified working with `qwen2.5:7b-instruct-8k`.

The application failure was a Python `NameError` in `GroundedAnswerService._draft_from_generation()`: a partially applied H5.1 change attempted to call claim validation with `question=grounding_question`, but `grounding_question` was not in that method's scope and the current validator signature did not accept `question`.

The invalid argument was removed to restore the previously supported validator contract.

Verification:

```text
pytest tests/unit/test_grounded_answer_service.py -q
61 passed in 1.34s

focused combined RAG/retrieval suite
147 passed in 2.41s

container source verification:
"question=grounding_question" in _draft_from_generation -> False
```

Live chat no longer returns `LLM_GENERATION_FAILED`. Accuracy work remains open: the `Head` salary query currently returns NO_ANSWER even though the source document contains the answer.

Diagnostics setting is `True`, but the expected INFO-level RAG diagnostic messages are not visible in current Docker logs. Logging visibility must be investigated before changing retrieval logic.

### RAG salary amount quality-gate fix — 2026-08-19

**Status:** PASS (unit + runtime).

Root cause: generic quantity completeness logic treated salary `AMOUNT` questions as generic quantity questions and could misread grade labels such as `N6 Head` as number/unit evidence. This caused already-supported salary answers to be retried repeatedly and converted to NO_ANSWER.

Fix:
- gate generic quantity completeness by analyzed answer type rather than raw `bao nhieu` / `how many` wording;
- preserve DURATION/COUNT/NUMBER protections;
- prefer exact question value units before normalized-family fallback.

Verification:
- `tests/unit/test_grounded_answer_service.py`: 63 passed.
- focused combined RAG/retrieval suite: 149 passed.
- runtime: `Head` -> `65 - 110 triệu đồng`.
- runtime: `Engineering Manager` -> `42 - 70 triệu đồng/tháng`.

Next:
- YES/NO presentation/quality issue is confirmed separately. Retrieval and claim validation pass, but three supported drafts are rejected by `yes_no_missing_leading_polarity`.
- Citation evidence UX refinement remains pending: highlight the minimal supporting evidence used to derive the answer, not merely text copied verbatim into the final answer.
