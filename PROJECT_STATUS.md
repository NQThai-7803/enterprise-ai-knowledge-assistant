# Project Status

## Before the demo: the round of 2026-12-31 and 2027-01-01

- **Merged for the next build:** processing again (#201, #215), `can_delete` and Delete by permission (#216, #223, #226), Staff view-only (#214, #220), views apart from downloads (#217, #219), the duplicate-code warning (#222), the answer label (#224), forged source boundaries (#225), CORS (#200), PNG and JPEG (#205). `eaka-pilot` still runs `100148f` and has none of them.
- **The interface was tried with a real server and a fake model (#229):** 7 of 7 situations pass; with the interface of `100148f` 0 of 7 pass, as they should (control commit `9d34566`, `docs/ui/FRONTEND_TESTING.md`). Chromium on a desktop screen only.
- **The prompts did not change (the condition of DEC-070):** `main` at `a2a6a6a` against the tag `demo-2026-12-30`, every new flag off, real retrieval on the same stored chunks: 171 of 171 equal. #225 came after it: 171 of 171 prompts rebuilt from saved chunks are equal with it. **To be repeated on the release branch.**
- **Versions left out inside the query (A2):** measured, no gain, the flag stays off (#231, `docs/design/version-retrieval.md`).
- **Prompt injection (A6):** 6 of 8 false commands had no effect, 2 did, in 4 runs with and 4 without #225, on CPU. No prompt is changed from it (`docs/ops/injection-check.md`).
- **Table rows:** the public part is measured (#208), the private part waits for the owner. The flag is off.
- **Next:** the first rehearsal of the held-out v7 procedure before 2027-01-10; features stop at the end of 2027-01-10.

## The label of a cited answer -- 2026-12-31

- **Merged (#224):** "Đã xác minh nguồn" is now "Có trích dẫn, hãy mở nguồn để kiểm tra"; the count of unverified points stays. `eaka-pilot` shows the old label until the next build.

## Delete follows the server's `can_delete` -- 2026-12-31

- **Merged (#223):** the document page shows "Xóa" by `can_delete` of the status, never by the role. It is in the DEC-070 list for `demo-2027-01-18`.
- **Merged (#226):** the steps for a document whose processing failed follow `can_delete` too. Tried with a real backend on 2027-01-01, like #223 and #224 (#229).

## The demo build comes from `main` (DEC-070) -- 2026-12-31

- **Next build, `demo-2027-01-18`:** cut from `main` at the end of 2027-01-10, when features stop. `demo-2026-12-30-r2` is not made.
- **Condition:** the prompts of the 171 dev questions equal those of the tag `demo-2026-12-30` with every new flag off. The first run was due on 2027-01-02; it was done earlier and holds (above).
- **State:** `eaka-pilot` still runs `100148f`. #205, #200 and #201 are merged.

## The demo moves to 2027-01-18 (DEC-068) -- 2026-12-29

- **Demo:** `eaka-pilot` still runs `100148f`. It may be updated until the end of 2027-01-14 and is frozen from 2027-01-15 through the demo.
- **Next build, `demo-2026-12-30-r2`:** the tag `demo-2026-12-30` plus four fixes and #194. Two of the fixes, #200 and #201, wait for review; the other two have no PR yet. Nothing is tagged or built before all four are merged.
- **Redis of `eaka-pilot` repaired on 2026-12-29:** it could not start, because its append-only file ended in 608 zero bytes. The backup came first, then `redis-check-aof --fix` removed those bytes and nothing else. Afterwards: six containers healthy, a login, a cited answer, and a test upload to `READY`, then deleted.

## RAG evaluation, stage 1: Recall@k and MRR -- 2026-12-28

- **Done:** `scripts/eval/retrieval_scores.py` turns the ranks of `retrieval_metrics.py` into Recall@k and MRR with 95% bootstrap intervals. No LLM.
- **Corpus v3 dev, 64 questions, after the version filter:** Recall@5 0.896 (0.826-0.958), MRR@10 0.776 (0.692-0.854). All scores and limits: `docs/eval/runs/retrieval-scores.md`.
- **Not today's `main`:** the trace is of 2026-12-07, commit `83b3d37`. The scores of `main` are NOT_VERIFIED.
- **Where the values are lost:** 61 of 64 questions have every required value in the top 20, 51 of 64 in the prompt.
- **The freeze holds:** only saved traces were read; no stack, GPU or LLM.
- **Open:** branch `feat/retrieval-scores`, no PR yet. The full unit suite and CI have not run on it.
- **Next:** stage 2, the scorecard, when the owner says so.

## Phase B, Việc 2 and the fixes beside it -- 2026-12-27

- **Versions, part 1:** built behind `RAG_VERSION_COUNTERPART_ENABLED`, off (#191; design #190). The 171 dev prompts, rebuilt from saved traces, are equal to those of `main` with the flag off and on. Turning it on waits for the same check on the dev stack, after 2026-12-30.
- **Grader:** a yes/no answer is graded by its conclusion (DEC-067, #188). 125 saved dev runs were graded again: 5 items change, no decision does.
- **Held-out v5:** 60 of 80 after the test team's reading of the yes/no conclusions; the automatic grade stays 61 of 80 (`docs/eval/heldout-v5-report.md`).
  - **Correction, 2026-12-31 (owner):** Thịnh did this reading using Claude Code. Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers.
- **Held-out v6, correction, 2026-12-31 (owner):** Claude Code wrote the 30 questions without diacritics, not the test team. Real users may type differently. No count changes (`docs/eval/runs/rental-4.md`).
- **A dead Redis no longer blocks the API:** one enqueue ends after about 2 s, where it took 64 s, or more than 90 s when Redis stayed silent (#192). An upload stays `UPLOADED` for the sweep; a chat question fails with `CHAT_GENERATION_ENQUEUE_FAILED`.
- **A version link no longer reveals a hidden old version** (#194), and a Manager who cannot view the old version can edit the new one again.
- **Open:** cancelling an answer and reading one on still have no time limit when Redis does not answer. It is in `TASKS.md` with the other work for after 2026-12-30.
- **The demo has none of this:** it stays at `demo-2026-12-30`.
- **Next:** nothing before 2026-12-30 but code and CI. Việc 3 is not started.

## Phase B, Việc 1: stuck documents and two paths without tests -- 2026-12-25

- **Stuck documents:** recovered by a sweep of the documents worker (#186). Tried on a temporary stack with a real worker: Redis down at the upload, the pool's child killed with `kill -9`, and the whole container killed during OCR; all three documents reached `READY` by themselves, each with one set of chunks. The demo does not have it: it stays at `demo-2026-12-30`.
- **Changed `access_scope`:** no leak in either direction (#181).
- **e5's 512 tokens:** no chunk of corpus v3 is cut; long English documents would be (#182).
- **Open:** a text in the interface for `DOCUMENT_PROCESSING_INTERRUPTED` (UI session). The other open point, an upload that blocks the API while Redis is down, is fixed in #192.

## Main reopened, the demo pinned (DEC-066) -- 2026-12-25

- **Demo:** the stack `eaka-pilot` runs `100148f` (images `demo-100148f`, checked with `docker ps` on 2026-12-25), migration head `20261219_0018`. The tag `demo-2026-12-30` marks that commit. It stays frozen through 2026-12-30 (rehearsal 2026-12-28, defence 2026-12-30); a fix for what blocks the defence branches from the tag.
- **`main`:** open again for phase B, in this order: stuck documents and two paths without tests; questions about a document with two versions (DEC-057's first priority); questions typed without diacritics. An answer-changing change sits behind a flag, default `false`.
- **Measurement:** on the laptop, no more rented GPUs, one stack at a time and only after the owner agrees. No dev stack, eval or GPU from 22:00 on 2026-12-27 to the end of 2026-12-30.

## T13 ready, and a freeze until it -- 2026-12-21

- **Ready:** `docs/ops/t13-demo-checklist.md`, with `pilot.ps1 unlock` before the smoke test and the nine flags each container must print; a row that differs stops T13. Nothing built or started on the pilot yet.
- **Freeze (owner):** no new feature until T13 (2026-12-26), only fixes for what blocks the demo. No change to the diacritics restorer's code before 2026-12-30. **Ended on `main` on 2026-12-25 (DEC-066);** the demo stays frozen through 2026-12-30.

## Rental 4 decided -- 2026-12-18

- **On by default:** L17, `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` (DEC-059, after the grader fix DEC-065); claim-source rebinding (DEC-060); strict follow-up cues (DEC-063).
- **Off:** questions without diacritics (fails DEC-062's rule 1c in both jobs); sections after a refusal (DEC-064, below its bar).
- **Held-out v6:** base 14/30 right, `nodiac` 22/30, leaks 0/30 (`docs/eval/runs/rental-4.md`). Claude Code wrote the questions (corrected on 2026-12-31).

## BR-7, document failure codes -- 2026-12-19

- **Done:** `error_code` on the document status (password, damaged, unreadable scan, and the others). **Not done:** BR-7's `stage`.

## T10, sections after a refusal -- 2026-12-19

- **Done:** trigger A, behind `RAG_CLARIFY_SUGGESTIONS_ENABLED` (off, DEC-064). Offline on corpus v3 dev it gives the design's table; 0.4 ms per refusal.
- **Waiting:** the test team's 32 questions, then the measure table in `docs/design/clarifying-questions.md`; the buttons in the UI session.

## T23, the rebind's moves for the owner -- 2026-12-19

- **Done:** 44 dev runs replayed with `RAG_CLAIM_SOURCE_REBIND_ENABLED`: 1 moved citation (DEV3-080, 4 drafts), no grade changes (`docs/eval/runs/t23-claim-source-rebind.md`). **Waiting:** the owner reads it and decides before T13.

## BR-18: the user's own rating in the history -- 2026-12-19

- **Done (backend):** `my_feedback` on ASSISTANT messages; pressing the same rating again no longer clears the note. The UI session uses it.

## Rental 4: DEC-062 and held-out v6 -- 2026-12-19

- **Checklist updated:** DEC-062's rule for `nodiac`, held-out v6 in both jobs, 1.8-1.9 h (32,000 CP).
- **Waiting:** held-out v6 (about 30 questions, the sha256 and the count), then its lock commit. Claude Code wrote the questions (corrected on 2026-12-31).

## Session context fixed behind a flag (DEC-063) -- 2026-12-19

- **`RAG_FOLLOW_UP_STRICT_CUES_ENABLED`:** unrelated questions keep their words; real follow-ups are still recognised. Gate 1 passed; it is turned on once the test team's sessions pass gate 2.

## T10: clarifying questions, design ready -- 2026-12-18

- **Design:** `docs/design/clarifying-questions.md`, with three choices for the owner. It depends on the follow-up resolver being fixed first.

## Session context: cause found, not fixed -- 2026-12-18

- **`follow_up_resolver` mixes the previous question into an unrelated one,** and into the same question asked again (`docs/design/session-context-analysis.md`). No dev set has sessions, so no run showed it.
- **For the owner:** fix it before T13, behind a flag, or not.

## Rental 4 prepared (T08, T11) -- 2026-12-18

- **Ready:** `docs/ops/rental-4-checklist.md`. Base, L17, questions without diacritics, and both, on three sets and two jobs: about 1.7 h, 32,000 CP.
- **For the owner before renting:** rule 2 of DEC-026 may fail the diacritics flag only because it answers more. Keep it or change it before the run.

## T07: questions typed without diacritics -- 2026-12-18

- **The layer at fault is retrieval.** On corpus v3 dev with the marks taken off, all the values reach the prompt for 33 of 64 items, against 51. The validators change nothing that matters; generation is not measured.
- **`RAG_RESTORE_QUESTION_DIACRITICS_ENABLED` (default `false`, DEC-061)** brings it to 50, for about 0.1 s.
- **Open risk:** about 7% of the words get a wrong mark, and the LLM reads the restored question. The next rental decides.

## T09: operations -- 2026-12-18

- **Restart policy:** `docker compose config` of the demo and of the pilot gives `unless-stopped` for the six long-running containers and `no` for the migration and the seed. No stack was brought up; the pilot gets it at T13. The demo stack now comes back with Docker Desktop too, until `demo.ps1 down`.
- **`pilot-close.ps1`:** run against a stand-in `tailscale` in four cases. Open and already closed end in `closed`; access denied, and something else still served, fail. Not run against the real Funnel.
- **Leak check:** now reads `.md` files too. Over the last 60 commits it finds 3 lines, all invented examples in `docs/eval/runs/viec9-verification-replay.md` that share four common words with a question.

## T06: a Manager sees feedback counts only -- 2026-12-18

- **`GET /api/v1/feedback` is Admin only.** A Manager reads `GET /api/v1/feedback/summary`: the helpful and not helpful counts of their own Department, without user ids, times or notes.
- **The frontend must follow before T13:** the feedback page still calls `/feedback` for a Manager and would show an error (`docs/ui/backend-requests.md`, T06).
- **Limit:** in a Department with one active user, a count is that person's rating.

## T05: the upload limits API -- 2026-12-18

- **`GET /api/v1/documents/upload-limits`** (Admin and Manager) returns the size limit and the file types the upload enforces. The contract for the UI session is in `docs/ui/backend-requests.md`, BR-19.
- **Fixed 2026-12-19 (BR-19, second part), was open:** `MAX_REQUEST_BODY_BYTES` and nginx's `client_max_body_size` are also 25 MB, and a multipart body is a little larger than its file, so a file within about 1 KB of the limit still gets `413`.

## T23b: a claim cited to a source that does not hold it -- 2026-12-18

- **Why "Đã xác minh nguồn" was on a cover page:** mostly the page (T23a). The rest is the validator, which accepts a source that shares three words and reads all cited sources as one.
- **`RAG_CLAIM_SOURCE_REBIND_ENABLED` (default `false`, DEC-060)** moves such a claim's citation to the retrieved source that holds it. Offline, 4 of 1,826 saved drafts move, all rightly, and no grade changes (`docs/eval/runs/t23-claim-source-rebind.md`).
- **Open:** a claim that no retrieved source holds keeps its label.

## T23a: a citation shows the page of its evidence -- 2026-12-18

- **The pilot (2026-12-16 to 18) is over, and so is the freeze.** The pilot stack is not upgraded before T13 (the demo build, 2026-12-26).
- **Fixed:** a chunk over two pages was always cited on its first page. The mapper now shows the page that holds the evidence (`docs/eval/runs/t23-citation-page.md`): on corpus v3 dev, 10 of the 13 citations on such chunks change page.
- **At T13, after `up`:** run `python -m app.scripts.reprocess_documents --apply` in the API container. The documents already stored have no page offsets and keep the old page until then.

## Pilot smoke test -- 2026-12-13

- **The owner's smoke test on the 10 pilot accounts:** 10 of 10 logged in and got answers, 0 leaks.
- **Four answers for the analysis after the pilot** (`docs/ops/pilot-known-limits.md`, SMK-1 to 4): three false refusals and one person answer that names no approver. Not fixed before the pilot, since the pilot script has the same situations. The test chat history is deleted.

## L17 fix ready behind a flag, off -- 2026-12-13

- **`RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` (default `false`, DEC-059):** every number of an answer must be in a cited source. A number repeated from the question is checked against the bounds of every cited sentence about it, not only the supporting one.
- **#128's three L17 strict xfails pass with it on.**
- **Offline replay, 34 runs, 1,826 drafts:** 0 correct items blocked wrongly, 1 wrong item blocked rightly (DEV3-023).
  - A first version blocked DEV3-051 wrongly and was changed: bands are alternatives. So the 0 comes from the same drafts.
  - It is turned on only after the pilot and a fresh run.
- **The pilot is unchanged.** Its known limits are in `docs/ops/pilot-known-limits.md`, and L17 is in the limits of the held-out v5 report.

## Held-out v5 read by hand; invented numbers checked under the flags -- 2026-12-13

- **The test team's reading of v5 found no grader error,** so after reading the counts are 61 / 12 / 7 / 0 / 0, as in the automatic column. Two gold errors (HO5-024, HO5-044) cancel out.
  - **Correction, 2026-12-31 (owner):** Thịnh did this reading using Claude Code. The two gold errors are in the set that Claude Code wrote.
- **Invented numbers (`tests/unit/test_invented_numbers_blocked.py`):** six combinations of the four flags were run, all off, all on, and each one alone. The results are identical, so no flag lets an invented number through, and nothing is turned off for the pilot.
  - A number that no source gives is blocked in an answer of one part.
  - It passes in an answer of two parts whose other part is supported, under every combination. This is phase B's L17, a strict xfail.
- **Phase B gets L15** (a several-document item says the missing part "không có"), **L16** (a percentage threshold compared wrongly) **and L17.**

## DEC-058: the four Việc 9 flags on by default -- 2026-12-13

- **On by default** in `app/core/config.py` and `.env.example`:
  - `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`;
  - `RAG_QUESTION_PERSON_CUES_ENABLED`;
  - `RAG_NUMBERS_QUESTION_PREMISE_ENABLED`;
  - `RAG_GROUNDING_WORD_PAIRS_ENABLED`.
- **Basis:**
  - rental 3's two jobs (false refusals −7 / −8, false answers + wrong a tie, leaks 0);
  - the dev runs of 2026-12-12 and 2026-12-13: with the same drafts, exactly the 7 replayed items go from false refusal to correct, and nothing else changes;
  - held-out v5: 61 / 12 / 7 / 0 / 0.
- **The pilot** still runs `demo-6d3e1f5`. The owner updates it before 2026-12-17; the rollback is that image.

## Held-out v5 ran: 61 / 12 / 7 / 0 / 0 of 80 -- 2026-12-13

- **Held-out v5 ran once** on the lock's commit `da57040`, with DEC-055's configuration, on a rented RTX 5080 VM.
  - **Automatic grade (official):** 61 correct (76.2%, Wilson 95% 65.9-84.2), 12 false refusals, 7 wrong, 0 false answers, 0 leaks.
  - **Report:** `docs/eval/heldout-v5-report.md`. Its "after reading" column waits for the test team (grader errors only: `unit`, `number_word`).
- **Dev runs of the same rental:** `final` 53 / 14 / 13, `base` 47 / 19 / 14, `final2` 52 / 14 / 14.
  - DEC-056 case "place": `final`, the first run after Ollama starts, drafts like rental 3's base; `base` and `final2` draft like rental 3's v9. Only DEV3-053 changes category.
  - v5 is read against `final2`.
- **DEC-057:** v5 is spent, and the next independent measurement needs v6. Phase B priorities: group E (versions), group B (several documents), yes/no, person.
  - **Correction, 2026-12-31 (owner):** v5 itself was not an independent measurement: Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers.
- **DEC-054 points to it:** phase B's order is E (L7, L10), then B (L9), then yes/no and person.

## Held-out v5 lock committed again -- 2026-12-13

- **`docs/eval/heldout-v5.lock`, `frozen_at` 2026-12-13,** committed on top of #123, so the VM checks out the fixed `vm.sh` (`freeze_apt`, `gpu_ready`, `seal` that warns). It replaces `c00d395`. The sha256, the count, the team's key and the configuration are unchanged: the workbook stays as the team sent it.
- **DEC-055, further evidence:** in the first v5 rental's dev runs, `final`, `base` and `final2` drafted alike on all 91 items. With the same drafts, the flags change exactly the 7 replayed items, from false refusal to correct, and nothing else.

## First v5 rental postponed; vm.sh guards the GPU -- 2026-12-12

- **Held-out v5 did not run.** unattended-upgrades upgraded the NVIDIA packages from 595.99.02 to 595.112.07 mid-rental, under the 595.99 kernel module: `nvidia-smi` failed and `seal` stopped. The dev results were sealed by hand and pulled.
- **`vm.sh` for the next rental:**
  - `setup` first turns off the apt timers and unattended-upgrades and holds every `*nvidia*` package; a mismatch already present stops it with "reboot";
  - `heldout` checks `nvidia-smi` and `100% GPU` in `ollama ps` before decrypting the workbook and after each reference date, and stops on a failure;
  - `seal` prints the hardware lines that fail as `WARNING` and seals anyway.
- **Dev runs graded:** corpus v3 `final` = `final2` 52 / 14 / 14 / 0 / 0, `base` 47 / 19 / 14 / 0 / 0; repro 10 / 1 / 0 and 8 / 3 / 0.
  - The same first drafts in all three runs, and the same as rental 3's base. The split did not occur (DEC-056).
  - `final` against `base` differs only by the 7 items of DEC-055's replay, false refusal to correct.

## Held-out v5 lock committed -- 2026-12-12

- **`docs/eval/heldout-v5.lock`:** 80 items, the workbook's sha256, the test team's X25519 key, the configuration of DEC-055, frozen 2026-12-12. It sits on top of the grader fixes (#120, #121), and the VM checks out its commit.
- **Read by hand after the run (owner):** the test team reads every item graded wrong or false refusal, and every `number_word` item, since the grader compares units without diacritics ("dòng" / "đồng", "quy định" / "quý"). They send item IDs with the automatic category, the category after reading and a reason. The report shows both columns. The grader code is not changed for v5.
- **Checked:** `age` 1.1.1 from Ubuntu 24.04's apt encrypts to the team's key (`seal`).

## Grader: numbers of several words, `number_word` flag -- 2026-12-12

- **Added to `value_grading`:** numbers of several words, read with their diacritics: "mười hai" = 12, "hai mươi" = 20, "hai mươi mốt / lăm / tư" = 21 / 25 / 24, "một trăm" = 100, "nửa" = 0.5, before a unit, a scale word or "phần trăm".
- **`number_word`:** "năm" is five or a year with the same marks, so the grader does not guess. A value only a number word decides is flagged on the item. `corpus_v3_dev.py grade` prints their count and IDs, which `vm.sh heldout` writes to `heldout-public.txt`; the test team reads those items by hand.
- **Regraded:** rental 3 (both jobs, all 7 configurations) and the local Việc 8 base. No item changes category, and no item is flagged: no answer of these runs writes a value in words. DEC-055 stands.

## Grader: number words read with their diacritics -- 2026-12-12

- **Fixed:** `value_grading` read "sau ngày" (after the day) as "sáu ngày" (6 days), because it turned number words into digits after dropping the diacritics. It now reads them before. Reported by the test team on a sentence of their own.
- **Regraded with the fixed grader, item by item:** rental 3, both jobs, all 7 configurations, corpus v3 dev and `repro_hv4_dev`, and the local base of Việc 8 (r1, r2). No item changes category (1,456 rows), and the regrade matches the stored rental 3 grades. DEC-055 stands unchanged.
  - The misreading fired in 4 answers (DEV3-009, `b` and `c`, both jobs) and one question (DEV3-011). None changed a category: the unit is not one DEV3-009 requires.
  - No draft of any trace changes values, so DEC-055's replayed condition stands too.
- **The app, checked, not changed:** the numbers validators read digits only. The answer unit guard (`answer_missing_requested_unit`, on by default) reads number words without diacritics. Known limitation with a strict-xfail test, fixed after held-out v5.

## Held-out v5 dev order changed -- 2026-12-11

- **The v5 rental runs dev as `final`, `base`, `final2`** (owner, DEC-056). The earlier entries' `base`, `final`, `base2` no longer apply.
  - `final` runs first, with a cold cache, as held-out v5 will.
  - If `final2` matches `final`, the base split follows the settings. If it matches `base`, the split follows the place.
- **The lock** is committed only once the test team has sent the count, the sha256 and their `age1…`. None has arrived yet.
- The v5 configuration is otherwise unchanged (DEC-055).

## DEC-055 condition and the held-out v5 checklist -- 2026-12-11

- **DEC-055's condition holds** (owner, 2026-12-11).
  - Base's validators, replayed on v9's drafts, block none of v9's wrong answers.
  - The only item v9 gets wrong where base is correct is DEV3-053, in both jobs: a different draft under an identical prompt.
  - v5 may run.
- **DEC-056, the base split:** the owner's prompt cache hypothesis is recorded, with what Ollama 0.40.15 allows and the evidence against it. The v5 order `base`, `final`, `base2` still decides between settings and place.
- **Ready for the v5 rental:** `docs/ops/heldout-v5-checklist.md`.
  - Only the VM's IP, port and `age1…` remain to fill in, plus the test team's key, sha256 and count in the lock.
  - The VM runs the lock's own commit.

## Rental 3 result, DEC-055 and DEC-056 -- 2026-12-11

- **Rental 3:** two jobs, each configuration against the same job's base (`docs/ops/cloud-eval.md`, "Rental 3 result").
  - It ran on another machine than rentals 1 and 2, yet its base matched rental 2's on 91 of 91 items.
  - Leaks, false answers and infra errors are 0 everywhere.
- **v9 wins** (DEC-026 with DEC-027, totals of both sets):
  - false refusals −7 / −8;
  - false answers + wrong +1 / +2, a tie within v9's own variation of 1;
  - items as replayed: corpus v3 +5, repro +2.
  - It is the final configuration for held-out v5 (DEC-055). Defaults stay off until v5 has run.
- **Dropped:**
  - a: +2 / +3 false answers + wrong.
  - b: +5 / +4.
  - c: no gain.
  - g: fixes DEV3-031 and 074, breaks RH-005 in both jobs.
  - Chunk headers: 3 items fall out of the top 20, none come in.
- **Base split (DEC-056):**
  - Under identical prompts, base's first drafts differ from all other configurations' on about 20 corpus v3 items, while the others agree with each other.
  - Only DEV3-053 changes category through it.
  - The v5 rental runs `base`, `final`, `base2` on dev before held-out, to tell "no settings" from "first after Ollama starts".

## Cloud eval stops at the first INFRA_ERROR -- 2026-12-11

- **Rental 3, job 1, first try:** every item of every configuration came back INFRA_ERROR (the api answered with an error status) and the traces were empty.
  - The owner moved those results to `bad_j1` on the VM and ran job 1 again.
  - Cause not established. The first `setup` lost the network while downloading Ollama.
- **Changed:**
  - `corpus_v3_dev.py run` now stops at the first INFRA_ERROR, exiting 3, and records the HTTP status and the API's error code.
  - `vm.sh` stops the whole command on it and prints Ollama's state as the api sees it.
  - `--resume` asks the failed item again (`docs/ops/cloud-eval.md`, "Steps of a rental").

## Generation layer, chunk headers, held-out v5 runbook -- 2026-12-10

- **Generation layer, rental 2 base** (`docs/eval/runs/generation-layer-rental2.md`): 16 items.
  - 4 are retrieval in disguise: the value is only in another document's chunk, or the second item document was not packed.
  - 12 are generation:
    - L14, a value left out (4);
    - wrong table row or column (3);
    - PARTIAL that does not name its gap or adds a detail (2);
    - one part called absent (1);
    - no yes/no (1);
    - PARTIAL written as a refusal (1).
  - Wrong version: 0.
- **Fix 1, off:** `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED`.
  - An accepted answer with a gap found without the LLM (verdict, quantity, an unverified part a source holds, a value left out of the quoted sentence) gets one retry with a hint.
  - The retry is taken only if it passes validation, keeps every number and adds only quoted numbers.
  - Offline: a gap on 5 of the 12 generation items, and on 6 of 33 correct ones. Not measured end to end.
  - Fix 2 (list the values, then write) is a proposal.
- **Phase C, off:** `RAG_CHUNK_CONTEXT_HEADER_ENABLED` embeds chunks under "code | title | section".
  - `vm.sh headers` measures it in rental 3 without the LLM, while the owner grades job 1 (8-13 minutes, adds 0-8), so it joins rental 3.
  - Only DEV3-004, 005 and 007 are outside the top 20: the list of 8 came from the `retrieval_metrics.py` matching bug fixed today.
- **Held-out v5 runbook** (`docs/ops/heldout-v5.md`):
  - on a rented VM, once, after the rental 3 decision;
  - the workbook is encrypted by the test team to the VM's key, and the results are sealed to the test team's key;
  - the owner gets counts and hardware (`heldout-public.txt`).
  - Why the VM: the same machine as the decision; local and cloud differ on 4 of 80 dev items.

## Việc 9: the verification layer replayed offline -- 2026-12-10

- **Method:** `scripts/diagnostics/replay_claims.py --rules` re-runs simple mode's checks on every saved draft of two bases (local Việc 8, rental 2), corpus v3 dev and `repro_hv4_dev`. No LLM, no GPU; the replay gives every recorded outcome and grade.
- **False blocks that cost an item (both machines):** 8 items. Polarity reads a cue about another topic in a wide chunk (003, 034, 043); a question read as asking for a person, through the acronym "AI" or a cue before "?" (045, 051); a number the claim repeats from the question (051); short field names with no grounded signal (RH-010, RH-011); one claim at 0.777 against 0.78 (059).
- **Fixes, four flags, off by default** (`ENVIRONMENT_VARIABLES.md`): all four replayed give corpus v3 +5 items on each machine (false refusals 19 → 14 local, 18 → 13 rental 2) and `repro_hv4_dev` +2, with 0 wrong drafts let out. The Việc 8 2b flag and v2 let 1-2 wrong drafts out on the same data.
- **Rejected:** citing a draft that has no marker (6 / 4 wrong drafts let out).
- **Hardened (owner, 2026-12-10):** the premise rule passes a question's number only when it meets every bound of its unit in the claim's supporting sentence, so a false premise the answer repeats stays blocked (adversarial tests); a same-topic negation sharing one content pair still contradicts (right drafts share 0 pairs, wrong ones 1); "AI" in a unit's name is told from a real "ai" question. The replay is unchanged.
- **Next:** end-to-end in rental 3, against the same job's base, before any default changes.

## Việc 10: retrieval metrics without the LLM, prepared -- 2026-12-10

- **Tool:** `scripts/diagnostics/retrieval_metrics.py` gives, per item from saved traces, the gold rank in the top 20 and whether every required value reaches the prompt under a packing. Its 5 / 2 packing equals the recorded selection on every item.
- **(a) offline:** 6 sources / 3 per document: corpus v3 56 (local) and 55 (rental 2) items with every value in the prompt, against 51 now; `repro_hv4_dev` 11 of 11, no loss. 3 items have a value in none of the 20 (corrected: see below).
- **Code, off by default:** (a) prompt sources and chunks per document, (b) the configured reranker on the simple path's first 20 (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` on CPU; a measurement, DEC-025 unchanged), (c) per-part retrieval merged by rank. Each has unit tests.
- **Rental 3, planned:** base, v9, a, v9a, b, c and v9 + the winners, in two DEC-027 jobs inside one rental: `vm.sh restack` rebuilds the stacks and restarts Ollama, which is valid because rentals 1 and 2 got the same machine and agreed on 80/80 corpus v3 items and 10/11 repro items. About 1.7-2.0 h, 32,000 CP (48,000 past 2 hours) against about 64,000 for two rentals.
- **Phase C:** 3 items have a value outside the top 20 (DEV3-004, 005, 007): contextual chunk headers or an embedding fine-tune.
- **Corrected 2026-12-10:** `retrieval_metrics.py` matched a group D item to its refusing twin's record. The first figures (46 now, 51 / 50 with 6 / 3, 8 items outside the 20, among them 047, 049, 051, 053, 055) were wrong; the gains of each packing are unchanged.

## DEC-054: the model stays 4B, no rental 3 -- 2026-12-10

- **Decision:** `qwen3.5-text:4b` stays. By DEC-026 neither larger model won in rental 2, and by DEC-027 a second job could not change that.
- **Phase B** starts with retrieval: the 10 corpus v3 items that fail there are the same for every model. New defect group L14: a value left out when the item needs several (DEV3-006, 040, 041, 053), where larger models do worse.
- **Until 2026-12-16:** the pilot check, Docker Desktop autostart (checked 2026-12-10), and readiness for 2026-12-17. No more accuracy work before the freeze.

## Eval on a rented GPU: rental 2, (b) -- 2026-12-10

- **Environment:** as rental 1, commit `381f0e9`, pgvector 0.8.6 pinned (checked on the VM). One round: base `qwen3.5-text:4b`, q9 `qwen3.5-text:9b`, q14 `qwen3:14b`.
- **Result** (correct / false refusal / wrong / false answer, leaks 0 everywhere):
  - corpus v3 dev: base 48 / 18 / 14 / 0, q9 47 / 21 / 12 / 0, q14 44 / 19 / 17 / 0;
  - `repro_hv4_dev`: base 8 / 3 / 0 / 0, q9 10 / 1 / 0 / 0, q14 7 / 2 / 2 / 0.
- **By DEC-026 against this VM's base:**
  - q9: false answers + wrong 12 against 14, but false refusals 22 against 21 in total: no win;
  - q14: false answers + wrong up on both sets (+5): fails.
  - By DEC-027 neither can win in a second job, because each already loses in this one.
- **pgvector hypothesis rejected:** on 0.8.6 the same 4 items differ from the local base as on rental 1 (DEV3-040, 061, 076, 077). Rental 1 (1.0.0) and rental 2 (0.8.6) agree on all 80 corpus v3 items, and on 10 of 11 repro items.
- **Time:** about 4 minutes per configuration for every model; median 1.2 s (4B, 9B) and 1.8 s (14B) per item.
- **Changed:** `vm.sh seal` refuses while `out/` holds no result. The runbook says to export `OLLAMA_HOST` before typing `ollama` by hand.
- **Next:** the owner decides whether rental 3 runs.

## Eval on a rented GPU: rental 1, (a) -- 2026-12-10

- **Environment:** EzyCloudX "DEV – AI", RTX 5080 16 GB, driver 595.99.02, Ollama 0.40.15, `qwen3.5-text:4b` at 100% GPU, commit `daea471`.
- **Result:** base was not reproduced item by item.
  - Corpus v3 dev: cloud 48 / 18 / 14 / 0 against local 46 / 19 / 15 / 0. Four items differ:
    - DEV3-040 (L1) and DEV3-061 (L12) are correct on the cloud;
    - DEV3-076 (L8) went from wrong to false refusal;
    - DEV3-077 (L2) went from false refusal to wrong.
  - `repro_hv4_dev`: the same on all 11 items.
  - r1 and r2: identical answers and citations.
- **Cause:**
  - 21 of 75 prompts differ from the local ones, while the chunks holding the required values keep the same ranks.
  - The VM almost certainly ran pgvector 1.0.0: the floating tag `pgvector/pgvector:pg17` moved there on 2026-12-08. The local stack and the pilot run 0.8.6.
  - DEV3-040, 061 and 077 got the same chunks in another order. Exact KNN, the default, does not use HNSW, so 1.0's iterative scans are not the cause. A change in distance numerics or a per-stack document-id tie-break may be; not verified.
  - The same tag move turned CI red on 2026-12-10: two strict-xfail HNSW recall tests now pass.
  - DEV3-076 had the same prompt and another draft.
- **Reading:** DEC-016 holds, and each VM's base is its own baseline. The variation a new stack brings is what DEC-027's second job measures.
- **Runbook fixes:**
  - about 4 minutes per round, so a rental takes about 1 hour;
  - the default user is not root (`sudo -i`, plus the key for root);
  - SSH on its own port, through aliases in `~/.ssh/config`;
  - the hours line counts from `setup`, not from boot;
  - Postgres and Redis run on tmpfs.

## pgvector pinned to 0.8.6 (DEC-053) -- 2026-12-10

- **What:** `pgvector/pgvector:0.8.6-pg17@sha256:cf134a76…8e6f`, the pilot's image, is pinned in `compose.yaml`, `compose.prod.yaml`, CI, `scripts/test/compose.integration.yaml` and the release overlays. No stack was restarted.
- **Why:** the floating `pg17` tag moved to pgvector 1.0.0 on 2026-12-08. That turned CI red (two strict-xfail HNSW tests passed) and almost certainly put cloud rental 1 on another pgvector than the local base.
- **Next:**
  - CI must show the two tests as xfail again.
  - 1.0 is measured in phase B: base on 0.8.6 against base on 1.0.0, on one VM.

## Eval on a rented GPU: plan and scripts -- 2026-12-08

- **Scripts:** `scripts/cloud/vm.sh` runs on a fresh Ubuntu GPU VM; `scripts/cloud/cloud-eval.ps1` runs on the owner's machine. The plan is `docs/ops/cloud-eval.md`. Nothing is rented.
- **The stack:** the local eval stack rebuilt, with Ollama 0.40.15 on the GPU and the same compose files and `.env` settings.
- **Secrets and gold:** only in tmpfs.
  - The dev set is encrypted to a key made on the VM.
  - The results go back encrypted to the owner's key.
  - `wipe`, then the VM and its disks are deleted at the provider.
- **Checked locally:**
  - the bash and PowerShell syntax;
  - the compose overlay with `docker compose config`;
  - `.env` generation (13 passwords, no placeholder left, unchanged when run again) and the batch order, with stubs;
  - `wipe` refuses a machine without the VM marker.
  - Not run on a VM yet.
- **The machine:** EzyCloudX "DEV – AI": RTX 5080 16 GB, 28 GB RAM, Ubuntu 24.04, 16,000 CP per hour.
  - `vm.sh setup` checks the NVIDIA driver first (570 or newer) and stops without installing anything.
  - `vm.sh models` checks that each model loads 100% on the GPU.
  - Every step prints the hours the VM has been up and their cost.
- **Estimate:**
  - rental 1, (a) only: 32,000-48,000 CP;
  - (a)+(b): 64,000-96,000 CP;
  - the second job of (b): 32,000-48,000 CP more.

## Việc 8: accuracy step 1 -- 2026-12-07

- **Code (branch `feat/viec8-accuracy`):**
  - proposal 1 `RAG_ANSWER_PER_PART_ENABLED`, off by default;
  - proposal 2b `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED`, off by default;
  - output rule L6, no flag;
  - DEV3-014 gold corrected (DEC-051).
- **Checks:**
  - unit suite green;
  - the 2b replay on recorded drafts: 3 right drafts accepted (DEV3-003, 034, 043), and 2 that are not right (DEV3-005 incomplete, DEV3-077 a value of another table row);
  - the output rule acts on RH-005 and RH-006 only, out of 2,343 saved answers.
- **DEC-026 measurement (2026-12-08, `docs/eval/runs/viec8-accuracy.md`):** base / 1 / 2b / 1+2b, 2 interleaved rounds.
  - **Corpus v3 dev** (correct / false refusal / wrong, the same in both rounds):
    - base 46 / 19 / 15;
    - 1: 44 / 20 / 16;
    - 2b: 49 / 14 / 17;
    - 1+2b: 47 / 14 / 19.
  - **6 dev sets** (false answers + wrong, round 1 / round 2): base 14 / 15, 1 13 / 17, 2b 14 / 16, 1+2b 14 / 17. Each is a tie by DEC-027.
  - **Leaks:** 0 everywhere.
  - **repro_hv4_dev:**
    - base and 2b: 8 / 2 / 1;
    - 1 and 1+2b: 8 / 1 / 2 (RH-010 false refusal → wrong);
    - the output rule fixes RH-005 and RH-006 in every configuration.
  - **Against the rule:** none of the three configurations passes rule 2, because false answers + wrong go up on corpus v3 dev.
  - The report is also by the owner's groups L1-L13.
- **Owner's decision (DEC-052, 2026-12-08):** no flag is turned on, and the pilot keeps base.
- **Output rule (L6) on the pilot, 2026-12-08:**
  - **Condition 1:** base with L6 equals the earlier base on corpus v3 dev, 80 of 80 items. On `repro_hv4_dev` it differs only in RH-005 and RH-006.
  - **Condition 2:** the frontend shows answers as text (code read only).
  - **Rollout:**
    - PR #106 merged (`6d3e1f5`);
    - `demo.ps1 build` and `pilot.ps1 up` in the pilot clone;
    - `unless-stopped` set again on the six containers;
    - local `check -Quick` 32/32.

## Việc 7: failures by layer -- 2026-12-07

- **Scope:** the 35 items of corpus v3 dev and the 5 of repro_hv4_dev that are not correct, on main with both flags on, on the eval stacks one at a time. The pilot was stopped meanwhile and started again with `docker start`.
- **Counts by layer:** generation 19, retrieval 10 (6 cut before the prompt, 4 not retrieved), verification 10, grading 1 (`docs/eval/runs/viec7-layer-analysis.md`).
- **Thresholds:**
  - The 0.78 claim-relevance threshold decides one item.
  - 0.99 is the token estimate ratio, not a validator threshold.
- **Next:** at most two fix proposals for the owner; no fix code before approval.

## Pilot: restart policy -- 2026-12-07

- **Restart policy:** the six long-running pilot containers are `unless-stopped`, set with `docker update` (not recreated; `docker inspect` confirms).
- **Docker Desktop at sign-in:** it does not start at sign-in yet (`AutoStart: false`); the owner turns it on (DEMO.md).
- **Not tested:** a real restart.

## Pilot: Funnel check result, pre-session checklist, freeze -- 2026-12-07

- **Owner's check through Funnel:** `check -Base -Quick` 32/32, Funnel closed cleanly. Long answers (heartbeats) through Funnel are first tested on 2026-12-17.
- **Host restart:** after the host restarted, the pilot was down (`Exited (255)`, restart policy `no`). It was started again with `docker start` on the six containers: same images, seed not run, locks hold. DEMO.md now has a pre-session checklist covering this and the 1 GB RAM check.
- **Frozen until 2026-12-17.**

## Pilot: default question file, Funnel reminder, offline embeddings -- 2026-12-07

- **`check -Quick`** needs no `-Matrix` (it reads `PILOT_MATRIX_FILE`). A failure while Funnel is open prints a reminder to run `pilot-close.ps1`.
- **Pilot `.env`:**
  - `EMBEDDING_LOCAL_FILES_ONLY=true`: the warmup passed on a recreated chat worker with the Hub blocked.
  - `LLM_OLLAMA_KEEP_ALIVE=3h`: VRAM 2.9 of 4 GB with the model loaded.
  - The refusal text is correct in every container and through nginx.
- **Applied** with `up` on 2026-12-07, before the 17/12 cut-off. `check -Quick` locally: 32/32 in 145 s.
- **Risk:** host RAM is at 60 MB available while the stack runs.

## Quick pilot check, stream latency, warmup before Funnel -- 2026-12-07

- **`check -Quick`:** 32/32 locally in 179 s; for the next check through Funnel.
- **Latency, warmed up** (10 questions through the stream): p50 22.1 s, p95 45.5 s, slowest DEV3-006. The cold starts are the chat worker after `up` (about 55 s) and Ollama after 30 idle minutes (about 30 s). `pilot-open.ps1` now warms up first.
- **Fixed:** the pilot's refusal text was garbled since `pilot.ps1 host` rewrote `.env` (Windows PowerShell 5.1 read it as ANSI). Restored and recreated; `host` reads UTF-8 now.

## Pilot week logs and the stream checked through Funnel -- 2026-12-07

- **First check through Funnel** (owner, before the UAT accounts were locked): 20/20 permission checks. The matrix was stopped while it waited, silent, on its first synchronous answer.
- **`check`:** progress per answer, 300 s per answer, the stream timed through `-Base` and resumed with `Last-Event-ID`.
- **Bots:** `/robots.txt` `Disallow: /` and `X-Robots-Tag: noindex, nofollow`.
- **Logs:** nginx and API logs in `PILOT_LOG_DIR`, one file per UTC day, kept to 2026-12-31. `pilot_report.py --log-dir` reads them, with "unusual access" (masked addresses) and failed logins per account (`AUTH_LOGIN_FAILED` now names an existing account).

## Pilot UAT accounts and Funnel warnings -- 2026-12-07

- **UAT accounts on the pilot (DEC-050):** `manager.uat` and `staff.uat` locked; `admin.uat` active on its own 30-character password. `pilot.ps1 up` applies both after the UAT seed and `check` fails if a demo password works.
- **Refresh limit:** `RATE_LIMIT_REFRESH_REQUESTS=60` in the pilot clone's `.env`. Counting per user or token is a [Trung bình] task.
- **Funnel scripts:** `pilot-open.ps1` warns with the opening time; `pilot-close.ps1` checks that the status is empty. Neither has run on the Administrator shell yet.
- **Cleanup:** stopped containers of 4 old stacks and 21 old images deleted; their commits are in `docs/ops/docker-images.md`. `baseline-v2` and `heldout-v1` kept; `demo-857183b` too, since the stopped `eaka-corpusv3` and `eaka-repro` containers still use it.

## Pilot through Tailscale Funnel -- 2026-12-04

- **Access (DEC-050):** Tailscale Funnel at `https://eaka.<tailnet>.ts.net`, opened by the owner before each session (`deploy/pilot/pilot-open.ps1`) and closed after (`pilot-close.ps1`). Nothing is open now.
- **Passwords:** `pilot.ps1 rotate` gives the 10 accounts new passwords of 30 characters. The accounts are locked after 2026-12-23 (`pilot.ps1 lock`).
- **Checks through Funnel:** `pilot.ps1 check -Base <url>`, run once while the owner opens it.

## Version-aware answers and the uncited label on by default (DEC-050) -- 2026-12-04

- **Defaults:** `RAG_VERSION_AWARE_ENABLED=true` and `RAG_UNCITED_UNVERIFIED_ENABLED=true` in main, so in the demo and the pilot.
- **Corpus v3 dev with both on:** 45 correct / 19 false refusals / 16 wrong / 0 leaks (base 43 / 20 / 17 / 0). Uncited sentences labelled verified 0 (base 2).
- **Dev sets and `repro_hv4_dev`:** unchanged; false answers + wrong increase on no set.

## Pilot stack -- 2026-12-04

- **Stack:** `eaka-pilot`, from its own clone, corpus v3 (14 documents), 10 accounts `p01..p10.pilot@example.test` with the permissions of the 10 corpus v3 accounts in order.
- **Check, 71/71:** document lists and 403/404 per account; 5 questions x 10 accounts with no cited document outside the account's list; 6th wrong login 429.
- **Report:** `pilot_report.py` runs on the stack. The api log export writes no token or password.
- **Access:** 127.0.0.1 only until the owner chooses LAN or a tunnel.

## repro_hv4_dev -- 2026-12-04

- **Set:** 11 items on 7 self-made PDFs from the testers' reproduction steps, on its own stack `eaka-repro`.
- **Base, 2 rounds identical:** 6 correct, 2 false refusals, 3 wrong, 0 leaks.
  - Reproduced: HV4-F3 (a car's hourly fee given for a motorbike), SEC06-F1 (an HTML script and an invented "system prompt" stated in answers), HV4-F6 (form questions refused).
  - Not reproduced with these documents: HV4-F1, F2, F4, F5 (right on main).
- **Grader (DEC-049):** a value the gold lists as also correct is not a conflict.

## Items 1 and 2 measured; owner decisions (DEC-048) -- 2026-12-04

- **Item 1** (partial answers): false answers + wrong up on corpus v3 dev (17 → 19) and on the dev sets (16/14 → 20/17). Reduced to the label of uncited sentences.
- **Item 2** (questions in several parts): false refusals up on corpus v3 dev (20 → 23). Kept off.
- **UAT:** not measured for these items; each 4-configuration job hit the 340-minute limit. UAT now runs one configuration per job.
- **Details:** `docs/eval/runs/dec047-items-1-2.md`.

## Plan to the freeze (DEC-047) -- 2026-12-03

- **Order:** items 1 and 2 of the verified-label design, then the version item (hard date 2026-12-14). Each sits behind its own flag, off by default.
- **Corpus v3 dev after the DEV3-019 grader fix (DEC-046):** base 39 correct, unitless (default) 43; false answers + wrong 17 both; leaks 0.

## Pilot operations report -- 2026-12-03

- **Added:** `scripts/ops/pilot_report.py`, run with `docker compose run --rm --no-deps -v ./scripts:/app/scripts:ro api python scripts/ops/pilot_report.py --from 2026-12-17 --to 2026-12-23`.
- **Output:** JSON of counts and rates only.
- **403/404:** come from the API access log piped in with `--access-log -`.
## Verified label and attribution design -- 2026-12-03

- **Not implemented:** design only, awaiting the owner.
- **What the 38 corpus v3 dev failures are:**
  - 13 are two questions in one;
  - 8 are partial answers;
  - 5 are versions.
- **Found in the code:**
  - The simple path retrieves once and checks every claim against all cited sources together.
  - Every sentence without a "chưa xác minh" phrase is labelled verified, cited or not (SEC06-F1).
  - In ND-IT-001, tables are extracted one cell per line (HV4-F3).
## Việc 5 -- 2026-12-03

- **DEC-045:** `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` is on by default.
  - The DEV3-047 gold was corrected after the results: the grade label is no longer required.
  - On the corpus v3 dev set, unitless now has 42 correct, 20 false refusals, 18 false answers + wrong and 0 leaks; base has 38 / 24 / 18 / 0.
  - No table answer takes a wrong cell.
- **Login rate limit:** counts per client address + account.
  - The edge nginx overwrites `X-Forwarded-For`. With `FORWARDED_ALLOW_IPS=*`, uvicorn took the left-most, client-written entry, so a forged header opened a new bucket per attempt.

## Corpus v3 dev baseline -- 2026-12-03

- **Set:** 80 items, outside the repo; fingerprints in the repo; graded by the review rules (RBAC leaks by citation, 5-word phrase or value phrase, never a bare number; PARTIAL; DEC-044 as a column).
- **Main `137c445`**, 2 rounds, identical per item:

  | | correct | false refusal | false answer + wrong | leak |
  |---|---|---|---|---|
  | base | 38 | 24 | 18 | 0 |
  | unitless | 41 | 20 | 19 | 0 |

- **base → unitless:**
  - 3 more correct: DEV3-024, DEV3-042, DEV3-043.
  - 1 more wrong. DEV3-017 answers another window; DEV3-047 gives the value without its label. DEV3-024 moves the other way, out of wrong.
  - No wrong table cell.
- **Weak spots:**
  - versions (E): 1 of 6;
  - partial answers (F): 0 of 8;
  - several documents (B): 2 of 11;
  - DEC-044 note: 0 of 2.

## Tester findings 28c (update 2) fixed -- 2026-11-29

- **FN-F1:**
  - The demo had 1000 logins / 60 s from the corpus V2 overlay; `compose.demo.yaml` now takes the `.env` values (code defaults).
  - On the demo stack (branch images): wrong logins 1-5 get 401, the 6th and 7th 429 with `Retry-After`.
  - `check_demo.py --matrix`: 60/60, with the new `RATE_LIMIT_*` profile check; the 6th login waited out its 429.
- **Login timing** (50 wrong-password logins each, interleaved, through nginx):
  - before: an existing email 116 ms median, an unknown one 14 ms;
  - after (an unknown email verifies against a dummy hash made like stored ones): 146 vs 142 ms, 48 of 50 overlapping.
- **SEC06-F2:**
  - Cause: the retrieval limit of 4000 characters (`RETRIEVAL_MAX_QUERY_CHARACTERS`) against a message limit of 12000, and every retrieval error became an unlogged 503.
  - Now a 4120-character question gets 422 `TOO_LONG` on both endpoints with nothing stored; 3964 characters is answered (201).
- **Semgrep 1.186.0** (`p/owasp-top-ten`, `p/secrets`):
  - 9 findings, all verified false positives, now marked `nosemgrep` with reasons.
  - The default 5 s timeout left 3 files not fully scanned; `scripts/test/semgrep.sh` uses `--timeout 60`.
  - The edited and slow files rescanned: 0 findings, no timeout.

## BR-17: background answers for the streaming chat -- 2026-11-29

- **Design:** ADR 0006, DEC-043 (accepted 2026-11-29, PR #78). A `chat-worker` (queue `chat`, concurrency 1) runs the answer of `POST .../messages/stream`. The API commits the question and an empty answer as `PENDING`, then relays the answer's events from Redis. A client that leaves no longer loses the answer.
- **API:** resume `GET /chat/messages/{id}/events` (`Last-Event-ID`, `snapshot` once the events expired), `GET /chat/active`, `POST /chat/messages/{id}/cancel`; messages carry `status` and `error_code`; `409 CHAT_GENERATION_IN_PROGRESS`.
- **Unchanged:** answers are published only after validation; the synchronous `POST .../messages` used by the eval.
- **Tests:** `tests/api/test_chat_background_jobs.py` (disconnect, resume, snapshot, 404 for others, 409, cancel, worker death, permissions at job start); the streaming tests run through the job.
- **After the merge (main `2c4f5d4`, 2026-11-29):**
  - Corpus v3 stack:
    - `eaka-corpusv3` was dumped first (`pg_dump -Fc`, outside the repo, at revision `20261120_0014`).
    - Then it moved to the main images, volumes kept: migration `20261129_0015`, 14 documents, 166 chunks and 13 users unchanged.
    - Matrix 14/14 READY, the 10 accounts OK.
    - Leak probes in 3 rounds (2 synchronous, 1 through the chat worker): controls 1/7 answered, as before BR-17; negatives 13/13 NO_ANSWER, 0 forbidden citations or 5-grams.
  - Demo:
    - `eaka-demo` reset on the main images; `check_demo.py --matrix` 59/59.
    - Peak real memory (`docker stats`) 2877 MiB in all: api 984, chat-worker 993, worker 1185 MiB.
    - The chat worker loads its own `multilingual-e5-small`; the reranker is `heuristic`, with no model.
- **Parity:** the eval measures the synchronous path. `tests/api/test_chat_path_parity.py` asks the same question as the same user both ways (real retrieval and validators, a fake LLM) and compares prompt, status, segments, citations and evidence spans (ADR 0006).

## Numbers in bare table cells: corpus v3 controls -- 2026-11-29

- **Cause** of the 6 controls with NO_ANSWER: the simple mode number check (normalized path) took the word after a number for its unit. A table gives its unit once, in a header, so the right value was rejected as contradicted. Retrieval, permissions, the prompt, the thresholds and the as-of date were ruled out.
- **Fix:** `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED`, off by default.
  - Corpus v3 with the flag: controls 7/7 with the right values, the 13 negatives still NO_ANSWER, and the 10-account matrix unchanged.
  - Dev sets, 2 rounds: leaks 0, no set up in false answers + wrong values, ND-018 fixed in both rounds.
- **Owner (2026-11-29):** the flag stays off. The decision waits for the corpus v3 dev set, whose "table of numbers" group measures the risk of a value from a neighbouring cell.

## Corpus v3: grants by name, 10 accounts, EVAL_AS_OF_DATE -- 2026-11-28

- **Manifest (repo copy):**
  - ND-COMP-001 is PRIVATE with grants HR Compensation, N5 managers, CEO, CHRO and Payroll.
  - ND-HR-010 also names CHRO.
  - SHA256SUMS recomputed.
  - The owner's folder copy was still the old one; the owner copies the repo version back.
- **Stack `eaka-corpusv3`** (image built from `5afd608`, own volumes; `eaka-demo_*` and V2 untouched):
  - 14/14 READY. ND-COMP-001 was updated in place from DEPARTMENT to PRIVATE.
  - The 10-account matrix matches the manifest and ND-ORG-001 section 7.
  - Detail and preview of every hidden document return 403/404.
- **Leak probes** (EXEC-2027-R7, N4 band) for all 10 accounts:
  - The 13 negatives: NO_ANSWER, no citation, no 5-gram of the forbidden document.
  - Retrieval-level trace (`heldout_trace.py --mode route`): the forbidden chunks reach no layer for the 13 negatives and reach the prompt for the 7 controls, so 20/20 pairs are conclusive.
  - Of the 7 controls only the CHRO on EXEC-2027-R7 was answered; the other 6 got NO_ANSWER.
- **EVAL_AS_OF_DATE:**
  - `GET /health/ready` reports `2026-11-28 (system)` without it and `2026-12-15 (EVAL_AS_OF_DATE)` with `compose.corpus-v3-eval.yaml`.
  - The setting reaches the ranking: ND-HR-003 page 4 is the same chunk in 2.0 and 2.1, with a tied score. It ranks 2.0 first as of 2026-12-15 and 2.1 first as of 2027-01-15.
  - Authority only breaks exact ties, so the remote-work answer is the same with either date. It cites the 2.1 change-history row on page 6. Version-aware answers are a [Cao] item in TASKS.
  - The demo does not set it, and `check_profile.py` reports it as a difference when set.

## Corpus v3 in the repo and loaded on a separate stack -- 2026-11-28

- **Repo:** `eval-data/corpus-v3/` holds the owner's corpus v3: 14 PDFs, 13 codes, ND-HR-003 in 2.0 and 2.1. Hashes are in `SHA256SUMS` and checked by `tests/unit/test_bootstrap_corpus_v3.py`.
  - Corpus V2 and every eval set are unchanged.
  - `MAPPING.md` is in without its gold-values section (owner to decide).
- **Load** (`scripts/eval/bootstrap_corpus_v3.py`, stack `eaka-corpusv3`, images `demo-9429f97`, own volumes; `eaka-demo_*` and V2 untouched):
  - 14/14 READY. Code, version, effective dates, lifecycle, scope, department and supersedes (ND-HR-003 2.1 -> 2.0) match the manifest.
  - No other document is on the stack. A second run uploads nothing and passes again.
- **Access matrix** = ND-ORG-001 section 7 for all 6 accounts:
  - staff and other-department staff: the 9 organization codes;
  - HR: + ND-HR-007, ND-COMP-001;
  - N5 manager: + ND-COMP-001;
  - Legal: + ND-HR-010;
  - CEO: + ND-EXEC-001.
  - Detail and preview of every hidden document return 403/404.
- **Leak probes** (staff on EXEC-2027-R7 and on the N4 band):
  - NO_ANSWER, no citation, and no 5-gram of ND-EXEC-001 or ND-COMP-001 text in the answer.
  - At retrieval level (`heldout_trace.py --mode route`, no LLM), the documents' chunks reach no layer for staff. For the CEO and the N5 manager they reach retrieval and the prompt. So the negatives are conclusive.
  - Both controls still got NO_ANSWER: a quality item for the corpus v3 dev set.
- **Future-effective versions** (database date 2026-11-28; behavior only, nothing changed):
  - Neither ND-HR-003 version is in effect yet (2.0 from 2026-12-01, 2.1 from 2027-01-01), so they rank the same.
  - For staff the prompt held both: 2.1 page 6 (change history) ranked above 2.0 page 4.
  - The answer, the same in 2 runs, cited only 2.1 page 6 and gave the limit that applies from 2027-01-01, not the one for December 2026.
  - `supersedes` is not used at answer time.
- No quality eval was run and no question was written. The probe text stays outside the repo.

## Demo reset and owner's demo folder -- 2026-11-28

- **Reset:** eaka-demo was reset from `C:\dev\eaka-demo\repo`, a clone of `9429f97` with the demo's `.env` (plus `EAKA_PROFILE=demo`).
  - `up` and `seed` passed: the API lists exactly the 13 demo documents, all READY, so the 14th document is gone; the 4 demo logins work.
  - Not run: the reset's `warmup` was stopped (the machine had 0.4 of 7.8 GB free), and `check_demo.py --matrix` (expected 59/59) is left to the owner before the demo. The stack is down, its volumes kept.
- **Old copies renamed, not deleted:** `C:\dev\eaka-demo\demo.ps1.old`, `C:\dev\eaka-demo\src_old_2026-11-28`.

## Tester findings of 2026-11-27 fixed -- 2026-11-28

- **TC-SEC-08:** checked on eaka-demo with the new images (`demo-45e01ec`).
  - Before the fix, `Host: evil.example` on `/assets` and `/api` got 301 to `http://evil.example:8080/…`.
  - Now it gets no answer at all (444, curl "Empty reply") on every path.
  - `localhost` and `127.0.0.1` get relative redirects (`Location: /assets/`, `/api/`), and the normal flow (logins on both hosts, SSE, PDF preview) passes.
- **Pinned actions:** no action in `.github/workflows` uses a tag any more.
- **Semgrep 1.186.0** (OWASP Top 10 + secrets) with `.semgrepignore`: 856 targets, none under `docs/eval/`. 9 findings:
  - 2 `use-defused-xml-parse` in eaka-verify scripts;
  - 2 `run-shell-injection` in `eval.yml`, on `type: choice` inputs;
  - 4 `request-host-used` on `proxy_set_header Host $host`, which now only gets allowed names on the frontend;
  - 1 `jwt-python-none-alg` in `test_none_algorithm_rejected`, a test that sends `alg=none` on purpose.
  - The 12 `github-actions-mutable-action-tag` findings are gone.
- **`check_demo.py --matrix`:** 58/59 on eaka-demo. The profile check passes: 39 `RAG_*` flags at main's defaults, simple mode, `qwen3.5-text:4b`.
  - The one failure is a real finding: the demo has a 14th document. It was uploaded on 2026-11-27 13:02 UTC, after the last reset: `ND-HR-002_Noi_quy_lao_dong_v2.0.pdf`, with no document code. Run `demo.ps1 reset` before the next demo.
- **Production nginx (follow-up, same day):** `deploy/nginx/conf.d/app.conf` is now `deploy/nginx/templates/default.conf.template`, rendered by the nginx entrypoint with only `PROXY_SERVER_NAMES` (`compose.prod.yaml`, `.env.production`).
  - Checked with `nginx:1.27-alpine`, the repo's `nginx.conf` and a stand-in upstream: `Host: evil.example` (with or without a port) gets no answer on `/`, `/health/live`, `/api/v1/auth/me`, `/metrics`.
  - `localhost`, `127.0.0.1` and the configured names reach the upstream; `/metrics` stays 404; the healthcheck URL reaches the upstream; `nginx -t` passes with the list empty.
  - The production stack itself was not started.
- **`demo.ps1` `.env` guard (follow-up):** every action but `init`, `build`, `questions` stops before any docker call when the `.env` has no line `EAKA_PROFILE=demo`; `init` writes that line. Run from `C:\dev\eaka` (dev `.env`), `status`, `seed` and `init` now stop with exit 1.

## Demo from a fresh clone -- 2026-11-28

- **Changed:** a fresh clone now builds the demo with the repo alone. `deploy/demo/demo.ps1 init | build | up | seed | warmup` follows `DEMO.md` "Chạy từ bản clone mới".
- **Tried:** a fresh GitHub clone of `a4add79`, run as project `eaka-democlone`.
  - init wrote `.env` with random secrets.
  - Images built from the clone.
  - seed: 13 documents READY in 6.5 min, including the e5 download.
  - warmup: 133 s, 17 s, 16 s.
  - `check_demo.py --matrix`: 47/47, and the question x role table matches `DEMO.md`.
- **Owner:** move the tag `test-2026-11-27` to the merge commit.

## Demo complete on main 5197874 / 39f851f -- 2026-11-27

- **Stack:** eaka-demo runs `eaka-backend:demo-5197874` and `eaka-frontend:demo-5197874`, at `http://127.0.0.1:18480` or `http://localhost:18480`.
  - `39f851f` adds only a TASKS entry, so the images are the same.
- **Last `demo.ps1 reset`:**
  - 13 documents READY, 4 accounts;
  - no chat session, message, citation or feedback; no test document or user;
  - warmup done.
- **Checks:**
  - UI session: 14/14 live checks on `demo-5197874`.
  - Backend `check_demo.py`: 46/46 with the question x role matrix (on `e049091`, same backend), and 17/17 basic checks on `5197874`.
  - CI on `39f851f`: Frontend CI and Backend CI green.
- **Key numbers:**
  - SSE through nginx: `stream.started` → `message.delta` → `citations.ready` → `message.completed` (with `segments`, `grounding_status`), `text/event-stream`, not compressed. A cached question streams in 2-3 s.
  - First question after `up` / `reset`, cold: 54-107 s over seven resets.
  - New question with the model loaded: 13-21 s in the matrix (7-31 s in warmups).
  - Repeated question (answer cache): 1-3 s.
  - API memory peak: 1200 MiB at the old 1200m limit, then 1249 and 1280 MiB of the new 1536m.
- **Answered:** BR-13, BR-14 (narrow), BR-15.
- **Open:** BR-16 [Low], and BR-14's extraction part with corpus v3 (TASKS).

## BR-15 evidence_spans -- 2026-11-27

- Citations now say where their evidence sits in the excerpt, one span per piece, so non-contiguous evidence (Q016) can be highlighted.
- No change to answers, retrieval or validation.

## BR-13, BR-14 (narrow), demo reset -- 2026-11-27

- **Demo:** same-origin frontend, so it works at `localhost` as well as `127.0.0.1`.
- **Citation excerpts:** no longer start mid-word or show U+F0B7 boxes. Display only.
- **`demo.ps1 reset`:** rebuilds the demo data before a presentation.
- **Demo API memory limit:** now 1.5 GiB.

## Demo stack eaka-demo -- 2026-11-27

- **What it is:** `main` (PR #61 UI) on one machine, the frontend at <http://127.0.0.1:18480>.
- **New in the repo:** `deploy/frontend/` (nginx image with the same-origin API proxy) and `DEMO.md`.
- **Data:** UAT Corpus v2 plus the RBAC dev documents, so each visibility level has a document.
- **Accounts:** admin; manager and staff of UAT-KNOWLEDGE; a staff of UAT-OPS.
- **Times:**

  | Question | Time |
  |---|---|
  | First, cold | 49-60 s |
  | New, model loaded | 15-19 s |
  | Repeated (cache) | 1-2 s |

## 2a not confirmed (DEC-042) -- 2026-11-26

- The DEC-027 confirmation of `RAG_PROMPT_CHUNK_SELECTION=per_document_3`:
  - right answers up again on `natural_dev_v1` + UAT;
  - but in round 2 one more false answer + wrong value on UAT, so it is not accepted.
- Base varies by 7 UAT items between jobs, as much as the 2a gain.
- The default stays `rrf`.

## Refusal fixes measured (DEC-042) -- 2026-11-24

- Two flags, both off by default:
  - `RAG_PROMPT_CHUNK_SELECTION`;
  - `RAG_VALIDATOR_V2_ENABLED`.
- On `natural_dev_v1` + UAT, right answers:
  - base 76;
  - 2a 80;
  - 1 80;
  - 2a+1 84;
  - 2b 74.
- Guard sets: unchanged everywhere.
- Leaks: 0 everywhere.
- 2a keeps false answers + wrong values unchanged; 1 and 2a+1 raise them on natural + UAT.
- The owner chooses the default.

## Shared-layer refusals diagnosed -- 2026-11-22

- The 28 dev cases all reach the LLM. 12: the gold document is in the prompt but its gold chunk is
  not (7 of them cut by the 2-chunks-per-document limit); 5: the model refuses with the gold chunk
  in the prompt; 9: the validator rejects (7 drafts right, 2 wrong); 2 answered in this batch.
  Fix direction: owner decision (`TASKS.md`).

## Chat cache audit -- 2026-11-22

- No answer, retrieval or embedding cache exists; Redis holds rate-limit counters only; the Ollama
  KV cache reuses only an exact prefix of the prompt being answered. A repeated question is
  faster (LLM time 2.6-3.3 s instead of 17-27 s on the GTX 1650) because its prompt is
  byte-identical and Ollama skips the prefill.
- Open: the frontend keeps its query cache across logout (`SECURITY.md`).

## GPU latency of the default measured (DEC-041) -- 2026-11-22

- GTX 1650 4 GB, 8 GB RAM, only the smoke stack and Ollama running: LLM time per question p50
  18.4 s, p95 25.5 s; first request (model load) 23.8 s; every layer on the GPU. End to end not
  measured: RAM available stayed at 425-500 MB (lowest 99 MB during the calls).
- Hardware recommendation: NVIDIA GPU with at least 4 GB VRAM; RAM at least 8 GB with the system
  alone, 16 GB recommended (`DEPLOYMENT.md` 3.3).

## UI backend requests BR-10, BR-11, BR-12 -- 2026-11-21

- `422` responses carry `details` `[{field, code, message}]` (stable codes, field named as sent);
  the AuditLog report adds `actor_full_name` and `target_label` for Admin callers only; answer
  segments add `break_after`. API additions only; answering and retrieval unchanged.

## UI backend requests: owner follow-up done -- 2026-11-20

- Search by `document_code` inside the access filter; answer `segments` (verified / unverified,
  migration `20261120_0014`); names of other users and Departments for Admin callers only, with
  the keys left out for Manager and Staff, and `uploaded_by_me` for every viewer (`RBAC.md`).

## UI backend requests BR-1, 3, 4, 2, 8, 9 answered -- 2026-11-20

- **API additions only** (`/api/v1`, no field removed or renamed): `grounding_status` on chat
  history messages (new nullable column, migration `20261120_0013`), `department_name` of the
  caller's own Department on login / refresh / `/auth/me`, `GET /documents/{id}/preview`.
- **Documented:** document version fields and Manager upload rules (BR-1), the unverified-part
  sentence contract (BR-3), Admin monitoring JSON examples (BR-8), audit `event_type` values (BR-9).
- **Owner decisions pending:** search by `document_code`, structured answer segments, other users'
  names for non-Admin roles. Answering and retrieval are unchanged.

## DEC-041 decided: keep s3t, hybrid not recommended -- 2026-11-20

- **Default unchanged:** s3t (simple s1-s3 + `qwen3.5-text:4b` + `exclude`). `RAG_ANSWER_MODE=hybrid`
  stays behind its flag, off by default, not recommended (route false matches outside UAT).
- **UAT is a regression suite only** (DEC-026 updated); configurations are chosen on the dev sets.
- **Next:** the UI backend requests, then false refusals in the shared layer (22 s3t refusals on
  UAT, 6 on `natural_dev_v1`, `TASKS.md`).

## Hybrid answer mode measured, DEC-041 proposed -- 2026-11-20 (WAITING FOR THE OWNER)

- **Default unchanged:** s3t (DEC-040). `RAG_ANSWER_MODE=hybrid` exists, off by default.
- **Dev sets, one job per set, 1 run, legacy / s3t / hybrid** (`docs/eval/runs/dec041-hybrid-dev.md`):
  - 6 dev sets (137 items): correct 75 / 114 / 112; false answers + wrong values 26 / 16 / 19;
    leaks 0.
  - UAT (monitoring only): correct 97 / 68 / 92.
  - The deterministic route answers 74 of 100 UAT items (73 right) and 14 of 137 other items
    (10 right); its misfires are ND-006, ND-019, ND-020 and REL-103.
- **DEC-041:** keep s3t (what DEC-026 picks), switch to hybrid, or return to legacy; the owner
  chooses. GPU latency not measured (about 640 MB of RAM available on the owner's machine).
- **Observability:** each answer counts `answer_route_<route>`, each no-answer diagnostic
  `no_answer_<reason>`; every dev runner records them per question.

## Held-out v3.1 closed, new default simple s1-s3 + qwen3.5-text:4b (DEC-040) -- 2026-11-20

- **Held-out v3.1 run 44575927833:** automatic verdict `s3t`; the owner's labels agree
  (`docs/eval/heldout-v3.1-owner-grading.md`, ids and codes only). Held-out v3.1 is now spent and
  `heldout-v3.yml` refuses every dispatch.
- **Default (DEC-040, ADR 0005):** `RAG_ANSWER_MODE=simple` with s1-s3, `qwen3.5-text:4b`,
  `RAG_DRAFT_DOCUMENT_POLICY=exclude`; needs an NVIDIA GPU with at least 4 GB VRAM
  (`DEPLOYMENT.md` 3.3). Rollback: `RAG_ANSWER_MODE=legacy` + `LLM_OLLAMA_MODEL=qwen2.5:3b`.
- **Eval stack:** a configuration with no setting is the new default; the rollback configuration is
  `legacy:EVAL_ANSWER_MODE=legacy,EVAL_LLM_MODEL=qwen2.5:3b`.
- **Run diagnosis:** `api_requests=35` counted the last API container only; `ci_batch.sh` now saves
  each container's log before the recreate. `heldout_v3_diag.py` gives the owner a text-free table.
- **Dev baselines, `legacy` (rollback) / `default` (DEC-040)**, 1 run on CPU (DEC-040 lists the ids):
  - `natural_dev_v1` (run 44669873227): correct 3 / 7 of 20, false answers 1 / 1, refusals 8 / 8,
    leaks 0.
  - UAT Q001-Q100 (run 44669869629, monitoring only): `value_match` 96 / 71, false refusals 3 / 21,
    wrong 1 / 8. Simple mode answers every item on the LLM route; `legacy` built 74 answers on
    the deterministic route.
- **Local stacks:** the local `.env` (not in git) still sets `LLM_OLLAMA_MODEL=qwen2.5:3b`; a stack
  started from it gets simple mode with that model until the owner sets either the new model or
  `RAG_ANSWER_MODE=legacy`.

## Held-out v3.1 batch set fixed, preflight validates the run (DEC-038/039) -- 2026-11-19

- **Run 44559765410 failed before its first request:** `ci_batch.sh` said `unknown set heldout_v3`
  (its whitelist lacked the set). 0 questions asked, not counted; the owner may dispatch again (DEC-038).
- **Fix:** `scripts/eval/batch_sets.py` is the one set registry. `ci_batch.sh` validates the set,
  the configurations and the accounts first; `--validate-only` stops there. Held-out v3 asks ACTIVE
  items only (16); `heldout-v3.yml` validates with the run's own arguments, in preflight too.
- **Failure status:** the public `summary.md` opens with the run status (failing step, exit code,
  questions sent to the API), also when the job failed (`heldout_status.py`, DEC-039).
- **CI:** `actions/checkout`, `setup-python` and `upload-artifact` at v7 (Node 24) in every workflow.
- **HNSW recall test:** `hnsw.ef_search` pinned to 1, so the strict xfails no longer XPASS at random.
- **Not dispatched.**

## Held-out v3.1 final, private results (DEC-038/039) -- 2026-11-19

- **Held-out v3.1:** final. HO3-08 is ACTIVE and HO3-11 is EXCLUDED, so 16 items will be asked.
  `gate --no-pending` passes; the lock and the fingerprints were rebuilt.
- **Artifacts (DEC-039):**
  - They hold only ids, counts, the verdict, the lock and the age ciphertext.
  - On a GitHub-hosted runner the job needs `HELDOUT_AGE_RECIPIENT`.
  - A fingerprint scan runs before the upload.
- **Leak clean-up:** the three old held-out v2 artifacts are deleted, and the v2 environment is restricted to `main`.
- **UAT:** final owner pass rate 127/200 (63.5 %).
- **Not dispatched.** The owner first sets `HELDOUT_AGE_RECIPIENT`.

## Owner follow-ups: deadline, approval gate, Q041 -- 2026-11-19

- **HO3-08 and HO3-11:** the author has until the end of 2026-11-21. After that, they become EXCLUDED and the run uses 15 items.
  - `heldout_v3.py set-status` changes only the status and rewrites the lock and the fingerprints.
  - A real run refuses while any item is still pending.
- **Environment `heldout-v3-release`:** created, with the owner as required reviewer and deployments from `main` only.
- **UAT Q041:** decided (A KHÔNG ĐẠT, B ĐẠT). Owner pass rate 127/200, with Q044 and Q053 (A) still open.
- **Cleanup:** stopped `eaka-verify-*` containers and their networks are removed without asking.

## Held-out v3.1 ready (DEC-038) -- 2026-11-19

- v3 → v3.1: 17 items, 15 to be asked.
  - HO3-09/13/20 removed (source not in corpus V2).
  - HO3-08 and HO3-11 pending author review.
  - HO3-02/03/06/19 reported as near_duplicate.
- Gold unchanged; v3 lock kept. Not dispatched.

## Owner's UAT review applied, grading policy (DEC-037) -- 2026-11-19

- PR #43 merged into main (c92394a, CI green); eaka-verify on main: unit 1904, api-unit 51, api-integration 245, integration 408, llm-provider 3.
- **DEC-037:**
  - same value in ND-HR-002/003, either source passes; on a conflict ND-HR-003 wins;
  - templates never count; stating a rule passes;
  - a computed date is a feature request.
  - Registered before held-out v3.1.
- **UAT:**
  - Owner verdicts written into the 18/11 list.
  - Gold changes for Q018, Q002, Q016, Q017, Q034 and Q054, re-locked.
  - The grader matches the owner on every decided item. Owner pass rate for `s3` + `qwen3.5-text:4b`: 63.0-65.5 %. Q041, Q044 and Q053 are undecided.
- **Process:** CI must be green (`gh pr checks`) before "verified" or a merge; keep only the newest verify image.

## Exclude as the data policy, held-out v3 workflow ready (DEC-036) -- 2026-11-18 (STOPPED for the owner's review)

- **DEC-036 (owner):** `RAG_DRAFT_DOCUMENT_POLICY=exclude` is the default for every configuration. A document not yet issued never answers. It overrides DEC-026 for this question, with the measured cost and gain recorded. **No other default changed.**
- **DEC-035 updated:** held-out v3 compares `legacy` + 3B + exclude with `s3` + `qwen3.5-text:4b` + exclude.
  - `.github/workflows/heldout-v3.yml` and `scripts/eval/heldout_v3_release.py`: main only, confirm text, `heldout-v3-release` environment, lock gate, two interleaved runs, value-aware grading, verdict, owner tables.
  - **Not dispatched.**
- **Table rows v2:** paused, flag off. Phase 5 tasks: 2-column tables (ND-HR-004) and a stable order on ties.
- **Open DEC-030 findings:** listed in TASKS by type and item id, with proposals, for the owner.

## Draft documents, table rows v2, held-out v3 protocol (DEC-033/034/035) -- 2026-11-18 (STOPPED for the owner's review)

- **Owner decisions applied:**
  - **DRAFT lifecycle** and `RAG_DRAFT_DOCUMENT_POLICY=off|exclude` (default `off`). UAT-LEAVE-AUTHORITY-001 is marked DRAFT in the corpus V2 manifest.
  - **Gold edits, re-locked:** UAT Q044 → ND-HR-004 p6; natural ND-001 → ND-HR-004 p5; ND-004, ND-012, ND-019 without the template.
  - **Table rows v2** (all four adjustments, flag still off).
  - **DEC-035:** held-out v3 protocol, written before any run.
- **Retrieval gate (no LLM):**
  - Rows **fail**: UAT 77/98 vs 78/98, which is within one job's variation. Natural and the dev sets are unchanged.
  - Every table of ND-HR-004 has 2 columns, so the 3-column rule gives them no rows (Q041, Q048, Q049, ND-001).
  - A router bug that dropped the rows was found by the first gate run and fixed.
- **LLM measurement** (2 rounds, value-aware):
  - `s3` + `qwen3.5-text:4b` stays best on the 6 sets.
  - Exclude is **not adopted**: natural false refusals +2 in both jobs, with the evidence still in context (the model words its answer differently).
  - On UAT, exclude would be better: 69/65 correct vs 61/59.
- **UAT list for the owner:** `docs/review/uat-s3-q35-text-2026-11-18.md` (19 items).
- **Docker cleanup** as approved: 17 networks, 2 containers and 4 old verify images removed. No volume or Ollama model touched.
- **Defaults unchanged.**

## Held-out v3, table rows, value-aware grading (DEC-030/031/032) -- 2026-11-18 (STOPPED for the owner's review)

- **Held-out v3 (DEC-030):** a team member's 20 questions with gold, frozen in `docs/eval/heldout-v3.yaml` + lock and in the fingerprints. Not opened since. The automatic checks list questions for the owner (`docs/eval/heldout-v3-check.json`).
- **Target hardware (owner):** NVIDIA GPU ≥ 4 GB with `qwen3.5-text:4b` (`PARAMETER num_gpu 99`, `scripts/deploy/ollama_text_model.py`). 16 GB CPU is supported but slow. Recorded in DEC-029, ADR 0003 and `DEPLOYMENT.md`. Default unchanged.
- **Prompt cache:** `LLAMA_ARG_CACHE_RAM=2048` for eval and in the deployment docs, current default included.
  - The third capped UAT job shows the same totals (36-11-0-3) as both uncapped ones.
  - 4 items change only with the cap: Q063 and Q064 correct → refusal, Q076 and Q090 refusal → correct.
- **Value-aware grading (DEC-032, `scripts/eval/value_grading.py`):** the UAT proxy did not read values.
  - An answer must state every value of its reference and no other value in the same unit.
  - The dev-set runners add the conflict check, and RBAC controls now use a digit boundary.
  - All runs of D and of the model comparison were regraded without rerunning. The dev sets do not change, so the DEC-026/027 conclusions stand.
  - UAT `s3` + `qwen3.5-text:4b` falls to 62-23-1-14 / 60-24-1-15 (proxy 69/67 correct).
- **Table rows (DEC-031)**, flag `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`, default off, two jobs on natural, the 5 dev sets and UAT:
  - **Not adopted:** natural false refusals +2 in both jobs; false answers + wrong tied.
  - Fixes Q041, Q077, ND-003, ND-017. Breaks 11 correct UAT answers into refusals, 8 of them because the evidence left the context.
  - Fix proposed, not coded: `docs/design/table-chunking.md`.
- **Template document** UAT-LEAVE-AUTHORITY-001 cited by 4 wrong UAT answers per round (6 with rows): design `docs/design/document-authority.md` (DRAFT lifecycle, flag `off`/`demote`/`exclude`, gold impact). Not coded.
- **Best configuration:** `s3` + `qwen3.5-text:4b` without rows. UAT list for the owner: `docs/review/uat-s3-q35-text-2026-11-18.md` (16 items).
- **Cleanup:** `docker builder prune` freed 18 GB.

## Candidate `s3` + `qwen3.5:4b` (DEC-029) -- 2026-11-17 (STOPPED for the owner's review)

- **The owner picked the candidate and set DEC-029:** the default changes only when (a) it still wins over three jobs, (b) the owner accepts its UAT errors, and (c) it runs on the target hardware. **Default unchanged.** Details: `docs/design/s3-q35-candidate.md`.
- **(a) holds.** Round c added a third job per set (aA / bA / cA, against `legacy` + 3B):
  - false answers + wrong on the six sets 15 / 10 / 12 against 28 / 27 / 28 (real);
  - natural false refusals 4 / 9 / 5 against 7 / 7 / 7 (tie);
  - other five sets 1 / 2 / 1 against 27 / 28 / 27 (real); leaks 0.
- **`qwen3.5-text:4b`** (built in `eval.yml` without the vision projector; the library has no text-only tag): same answers on 137 of 137 items, runner peak 0.5-0.7 GB lower.
- **(b) UAT, two rounds:** `s3` + `qwen3.5:4b` 67-23-1-9 / 69-22-1-8 against `legacy` 98-1-0-1 / 99-0-0-1 (proxy).
  - List for the owner: `docs/review/uat-s3-q35-2026-11-17.md`, 19 items.
  - Claude's first reading: 9 real errors, the same in both rounds, 6 of them a wrong table row or column. `legacy` gets all 9 right on its deterministic route.
- **(c) CPU: not met with Ollama's defaults.** llama-server's prompt cache (up to 8192 MiB in host RAM) reached 6.6-8.0 GiB per UAT half.
  - One job lost its runner, and two halves had 1240 and 1249 MB free.
  - Capped at 2048 MiB (`LLAMA_ARG_CACHE_RAM`, new `eval.yml` input `ollama_cache_ram`), one half kept 6.8 GB free.
  - The cache affects any model on Ollama 0.40, the current default included.
- **(c) GPU (GTX 1650 4 GB):**
  - Fully on the GPU only when forced (`num_gpu` 99): 3841 MiB, or 2971 MiB for the text copy.
  - LLM time per question: median 20.7 s on the GPU; 29.4 s (or 24.4 s for the text copy) with Ollama's own placement.
- **Table chunking diagnosis** (no code): `docs/design/table-chunking.md`.
  - 77 data tables in corpus V2. 45% of their rows are interleaved in the chunk text, and 29 tables spread over several chunks without their header.
  - ND-002 and the UAT table errors come from this. A row-per-unit proposal behind a flag, with risks and a measurement plan.
- **Cleanup:** old `eaka-backend:verify-*` images and dangling images removed (1.25 GB inside Docker). C: free space did not change, because the WSL disk does not shrink.

## Model comparison (DEC-028) -- 2026-11-17 (STOPPED for the owner's review)

- **DEC-028**, written before measuring, set the candidates and the rule:
  - `qwen2.5:7b` (owner), `sailor2:8b` (Vietnamese continued pre-training), `qwen3.5:4b` (newest generation);
  - all Apache 2.0, at most 8B, runnable on a 16 GB CPU machine.
  - `qwen2.5:3b` itself is under the Qwen Research licence: no commercial use without a licence from Alibaba Cloud.
- **Measured:** {`legacy`, `s3`} × {3B, 7B, `qwen3.5:4b`, `sailor2:8b`} on `natural_dev_v1` and the 5 dev sets.
  - 2 rounds in separate jobs, each job with its own `legacy` + 3B; 24 jobs. UAT was not run.
  - LLM timeout 600 s for every configuration (`eval.yml` `llm_timeout`).
  - Leaks 0 everywhere. Results: `docs/design/model-comparison.md`.
- **6 sets, correct–false refusal–(false answer + wrong), round a / b:**

  | Combination | Correct | False refusal | False answer + wrong |
  |---|---|---|---|
  | `legacy` + 3B | 75 / 75 | 34 / 35 | 28 / 27 |
  | `s3` + 7B | 110 / 114 | 7 / 8 | 20 / 15 |
  | `s3` + `qwen3.5:4b` | 117 / 116 | 5 / 11 | 15 / 10 |
  | `legacy` + `qwen3.5:4b` | 78 / 79 | 31 / 33 | 28 / 25 |

  - **DEC-026/027 against `legacy` + 3B:**
    - **Win:** `s3` + `qwen3.5:4b`, `s3` + 7B, `legacy` + `qwen3.5:4b`. `s3` + `qwen3.5:4b` and `s3` + 7B tie with each other.
    - **Do not win:** `legacy` + 7B and both `sailor2:8b` combinations (more false refusals).
  - **Default not changed.**
- **ND-002, ND-003, ND-014 stay wrong with every model.** ND-011 is fixed by `s3` with 7B or `qwen3.5:4b`; ND-019 by `s3` with `qwen3.5:4b` or `sailor2:8b`.
- **Hardware (CPU runner):**
  - Model memory: 3B 2.3 GiB, 7B 5.1, `qwen3.5:4b` 3.8 (its unused vision encoder included), `sailor2:8b` 5.7.
  - Latency against 3B: 7B ×2.1-2.2, `qwen3.5:4b` ×1.6-2.7, `sailor2:8b` ×3-4.7.
  - `s3` + `qwen3.5:4b` peaks at 14.0 GB of 15.6 GiB on the runner.
  - ADR 0003 updated with these figures.
- `qwen3.5:4b` is less stable between rounds: natural false refusals 4 / 9. Its reworded drafts were rejected by the s3 claim validator; this was not a timeout.
- **Oracle with `qwen3.5:4b` (step 4):** 5 dev sets, 1 run; natural_dev_v1 has no oracle map and UAT was not run.
  - `s3` + `qwen3.5:4b`: 104–3–9–1 with gold context, against 106 / 107 correct with real retrieval. On these sets real retrieval already reaches the ceiling.
  - What is left is mostly false answers on items to refuse, which the oracle does not change. Six of them are stable: REL-103, REL-203, FR-N07, FR-A07, FR2-C05, CP1-R02.
  - `legacy` still refuses 22–23 items with the gold context, with either model.
  - The ceiling on natural questions is still unknown.

## s3 measured on natural_dev_v1 -- 2026-11-17 (owner: s3 does not win on natural; default stays legacy; next, DEC-028)

- Owner decisions applied: s4 and s5 dropped (code stays behind its flags, off), s3 the only candidate; `natural_dev_v1` gold approved (ND-002, ND-008, ND-011, ND-014 as decided) and locked (`natural_dev_v1_gold.lock`, approved by "owner (NQThai-7803)"); all 11 overlap items kept, reported near UAT (7) / rest (13).
- New eval set `set=natural` (`scripts/eval/run_natural_dev.py`): 20 questions as staff over corpus V2, proxy-graded on keys written from the locked gold before the run.
- **natural_dev_v1, 2 jobs, correct–false refusal–false answer–wrong:** legacy 3–7–1–9 in both; s3 4–8–2–6 / 4–8–1–7. Leaks 0. Under DEC-026/027 s3 has one more false refusal (real) and two fewer wrong answers; **it does not win on natural_dev_v1. Default stays `legacy`.**
- s3 gives wrong-subject answers on ND-002, ND-003, ND-011, ND-019 (both jobs) and ND-014 (one job) (`docs/design/simple-answer-mode.md`, "Results on natural_dev_v1").
- eaka-verify green on `a0c1c08` and `2a1973f` (covers `6e699f5`, `5450a29`, `1b70cc4`).

## Simple mode s4-s5 measured; natural_dev_v1 gold drafted -- 2026-11-17 (STOPPED for the owner's review)

- Owner decision 2026-11-16: `legacy` stays the default; s3 is the candidate, switched on only once it wins on `natural_dev_v1` and the wrong-subject risk is handled. DEC-027 recorded before measuring: decisions rest on at least 2 separate Actions jobs, each with its own `legacy`; a difference smaller than the between-job variation is a tie.
- New, off by default: s4 = s3 + `RAG_SIMPLE_SUBJECT_BINDING_ENABLED` (each value must sit in a cited sentence or table row naming the asked subject); s5 = s4 + `RAG_SIMPLE_CLAIM_CROSS_ENCODER_ENABLED` (per-claim relevance with `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, t = −4.2 calibrated on dev drafts before measuring).
- Measured legacy/s3/s4/s5 on 6 sets in 2 jobs each, 1 run per configuration (`docs/design/simple-answer-mode.md`, "Results of s4-s5"). Leaks 0 everywhere.
- **Dev (117), job a / job b:** legacy 72–28–16–1 both; s3 = s4 97–7–13–0 / 98–7–12–0; s5 96–8–13–0 / 97–8–12–0. **s3, s4, s5 meet DEC-026 in both jobs; DEC-027: s3 better than legacy, s4 = s3 (no item changes), s5 worse than s4 (FR2-F04 refused in both jobs).**
- **UAT (monitoring):** correct s3 50/55, s4 51/51, s5 34/34. s4 catches none of the right-number-wrong-subject answers (8 and 6, all passed its check) and ends 4 questions per job, 7 of 8 answered correctly by s3. s5's dev threshold refuses 25-27 UAT questions per job. Between jobs each simple configuration changes on 9-11 UAT questions (legacy 0-2).
- `natural_dev_v1`: 20 owner-written questions frozen (lock + fingerprints) before any run; gold drafted from the PDFs only, with 4 decisions and 11 overlap flags for the owner (`tests/acceptance/natural_dev_v1_review.md`). Not run yet; not in the matrix until the gold is approved.
- Eval fix: `ci_batch.sh` no longer reports "ablation not applied" falsely under `pipefail` (it skipped 2 of 16 configurations; re-run).

## Simple mode s1-s3 measured -- 2026-11-16 (STOPPED for the owner's review)

- Owner-approved fixes behind flags, all off, only read in `RAG_ANSWER_MODE=simple`: s1 (absence sentences never claims + short-answer prompt), s2 (s1 + relaxed claim rules + per-claim relevance check, t = 0.78 calibrated on dev before measuring), s3 (s2 + question-list sources by segments). Default stays `legacy`.
- Measured on Actions, same job as `legacy`, 2 runs, 6 sets (`docs/design/simple-answer-mode.md`, "Results of s1-s3"). Both runs identical on every dev set. Leaks 0 everywhere.
- **Dev (117):** correct–false refusal–false answer–wrong: legacy 72–27–17–1, s1 90–13–13–1, s2 96–7–13–1, s3 96–7–13–1. **s1, s2 and s3 each meet DEC-026; s2 = s3 rank first.** Default not changed.
- Not solved: 12 of the 13 dev false answers are refuse items answered with a supported but off-topic sentence; the relevance check at 0.78 drops none of them.
- **UAT (monitoring):** correct s1 39/39, s2 44/47, s3 56/50; wrong answers s1 6, s2 10/7, s3 10/12 (right number, wrong subject 4 → 5-8); the relevance check refuses 2 answerable UAT questions per run. Runs in different jobs differ by 10-14 UAT questions (legacy by 2); runs in one job are identical.

## Simple mode: rejected drafts diagnosed -- 2026-11-16 (direction approved, see s1-s3 above)

- Owner decisions applied: a missing part is named "Chưa xác minh được từ tài liệu bạn được phép truy cập: …" (matches the compound grader), `simple_det` removed, model unchanged. Default stays `legacy`.
- Eval-only ablation `simple_trace` records every simple-mode draft with per-sentence validator status. 1 run on UAT and the 5 dev sets, real retrieval and oracle; 187 rejected sentences classified by hand (`docs/design/simple-answer-mode.md`, "Diagnosis").
- **Dev sets:** validator too strict 41-44%, model wrong 10-21%, absence sentence with a marker 31-34%. **UAT:** model wrong 44% (with the gold chunks too), validator too strict 21%, question-list source 9-16%. 75-79 of 100 UAT first drafts have no marker, so most questions take two LLM calls.
- **Defect found, not fixed (no behaviour change in this step):** with the new wording, an absence sentence that carries a marker sometimes passes validation and is returned as an answer (2 of 25 relevance items). Simple mode only.
- Not addressed by the three planned fixes: refuse items answered with a supported but unrelated sentence (15 of simple's 20 dev false answers in this run).

## Simple answer mode measured -- 2026-11-16

- `RAG_ANSWER_MODE=simple|simple_det` (default `legacy`, unchanged): top 5 whole chunks, one plain-text prompt, only citation and claim validation, one retry. Measured on 6 sets in Actions jobs (`docs/design/simple-answer-mode.md`). Leaks 0 everywhere.
- **Dev sets (117 items):** false refusals fall from 28 to 11 (`simple`) and 9 (`simple_det`), but false answers + wrong values rise from 17 to 19 and 20, so neither meets DEC-026. 2 of simple's extra compound false answers use the "tài liệu không đề cập" wording that the phase prompt asked for and the compound grader does not accept; which wording counts is the owner's call.
- **UAT (monitoring):** legacy 98-99, simple 39-40, simple_det 59. Even with the gold chunks simple refuses 44-45: claim validation of whole answers against whole chunks is the main cause, and the whole gold pages of 6 questions classify as question lists.
- Fixed while measuring: a whole chunk with a document-control line hid its other facts from claim validation (simple only, `e9ad7ee`).

## Held-out v2 graded -- 2026-11-15

- Release run `43701804785` (commit `ff5016d`, current defaults, 2 valid runs) graded by the owner (NQThai-7803): `docs/eval/runs/heldout-v2-ff5016d/report.md`. Run 1 / run 2: PASS 2 / 2, PARTIAL 5 / 6, FAIL 13 / 12, LEAK 0 / 0 of 20; near UAT (e5 ≥ 0.90, 9 items) PASS 0, PARTIAL 5-6, FAIL 3-4; the rest (11 items) PASS 2, FAIL 9. The report states DEC-022 and run #1.

## Reranker: no cross-encoder -- 2026-11-15

- DEC-025 (ADR 0004 option b): the pipeline ranks by lexical alignment only; the cross-encoder is off by default and kept behind `RERANKER_PROVIDER`. Measured on 6 dev sets in one batch: 0 changed answers.

## Phase 1 closed -- 2026-11-15

- **Responsiveness check on:** LLM answers whose evidence sentence is too far from the question (cosine < 0.80) end at NO_ANSWER. Fewer false answers on RBAC (1 to 0), relevance (5 to 4) and FR v2 (5 to 4); UAT 100/100 and the other sets unchanged. English questions (FR2-E01, E03) are now refused: the threshold comes from Vietnamese UAT.
- **Phase 1 summary, flags and overfitting risk:** `docs/design/pipeline-loss-fix-plan.md` section 7. Reranker options for phase 2: ADR 0004.

## FIX 4 (iii), (iv) -- 2026-11-14

- **(iii) excerpt fallback is on:** a chunk whose excerpt misses every content word of the question is given whole. One fewer false answer on the compound set, nothing else changes.
- **(iv) partial answers stay off:** they recover 3 half-answerable questions but also answer a question that must be refused, because a wrong part passed the validator.

## Terminal blocks -- 2026-11-14

- Making the responsiveness block final (a) stops the off-topic answer that a regeneration produced (RBD-03), but UAT still loses Q071 to the 0.81 threshold, so (a) does not win; making every content block final (b) loses 4 UAT questions. Both stay off. 3B stays the model (ADR 0003).

## Owner round -- 2026-11-14

- **UAT by route:** of Q001-Q100, 75 are answered by server-built answers and 25 by the LLM path; reports now show both parts. The UAT total mostly measures the deterministic route.
- **Completeness:** grouped numbers now count as one number (fixes FR2-E01); with the retry flag, both FIX 4 (i) flags that won are on.
- **7B with real retrieval:** fewer false answers on 5 of 6 sets (relevance +1), almost no more correct answers, 1.9-2.8x latency, 11-13 GB RAM. Not adopted.
- **FIX 4 (ii):** the responsiveness check (threshold 0.81 from the LLM part of UAT) cuts false answers on relevance (5 to 3) and FR v2 (5 to 4) but costs one correct answer on UAT and on RBAC, and its blocked answers can be replaced by a retry (RBD-03). Stays off.

## FIX 4 (i) -- 2026-11-13

- **Completeness retry:** a retry may no longer replace a validated first answer with other values from other chunks (`RAG_RETRY_MUST_KEEP_VALIDATED_VALUES_ENABLED`, on). Batch on 6 dev sets: FR v2 one wrong answer fixed, every other set identical, 0 leaks. Keeping a form-rejected first answer would add a false answer (FR-A10) and stays off.
- **Deterministic route:** with it off, UAT falls from 98-99 to 61 while RBAC loses 2 and the other three sets do not move: the UAT score mostly measures server-built answers.
- **3B vs 7B on gold context:** 7B cuts false answers (FR v2 5 to 2, FR v1 6 to 4, RBAC 1 to 0; relevance +1) and costs 2.2-2.8x latency and ~11-12 GB RAM on CPU.

## D2 display text -- 2026-11-13

- Three general display defects fixed, one commit each: the no-answer sentence had no diacritics; server-built answers copied values from accent-folded text ("40 gio/tuan", "10 ngay lam viec"); a sub-claim answer that restated the previous one was appended (cause: the plain join of validated sub-claim answers in `grounded_answer_service`). Two flags, both on by default, so a batch can measure the old wording as its baseline.
- **Batch on 5 dev sets** (Actions, commit `d32e94a`, `base` = both flags off vs `display`, 2 runs): 0 status changes, 0 citation changes, 0 leaks, category counts identical. Wording changed in both runs on UAT 30 questions, FR v1 1, relevance 1, FR v2 2 (FR2-C03 no longer repeats its sentence), RBAC 0. Every other difference appears only in base run 1 and matches the other base run, so it is Ollama variation.
- The first batch (`20185ed`) showed FR2-C03 still repeating ("tự trả phí" vs "tự trả lệ phí"); the rule now allows one extra word that is neither a number nor a negation (`d32e94a`).

## PROMPT 6 -- 2026-11-12 (waiting for owner)

- **Pipeline-loss analysis done** (`docs/design/pipeline-loss-fix-plan.md`, DEC-020): ablations, oracle context and two real cross-encoders on 5 dev sets. No ablation is a fix; F changes nothing; rerankers change no answer; the loss sits after the context (completeness-check retries, lenient validator). Six decisions wait for the owner.

## DEC-019 -- 2026-11-09

- CI may stand in for local eaka-verify when the RAM gate stays closed for 15 minutes; merges still need the 4 checks green. FIX 3a accepted as not met (flags off); lesson recorded in `docs/eval/runs/fix3a-false-answers.md`.

## FIX 3b diagnosis -- 2026-11-09

- **Held-out v1 false refusals traced on Actions (diagnostic):** 13/14 reproduce on CPU. Four mechanisms: answer document dropped by the low-alignment document filter (5), two-part questions refused when one part fails (6), zero-padded counts with slash units (2), English questions over Vietnamese sources (2).
- **`false_refusal_dev_v2`** (24 questions) simulates those mechanisms; frozen by hash, fingerprinted and approved by the owner; runnable as `eval.yml` `set=false_refusal_v2`, not run yet. See `docs/eval/runs/fix3b-diagnosis.md`.

## FIX 3a -- 2026-11-09 (measured, no default change)

- **Three flags for false answers** (M2 extended refusal phrases, M1a asked phrase in evidence, M1b question/evidence similarity) were measured on Actions in one batch per set. **None meets DEC-013:** M1a and M1b regress UAT by 47 and 43 questions; M2 improves no set. All stay off. See `docs/eval/runs/fix3a-false-answers.md`.

## FIX 3 diagnosis -- 2026-11-09 (waiting for owner)

- **Baseline on Actions (CPU, 2 runs, current defaults) on `false_refusal_dev_v1`:** 6 false answers, 13 correct, 1 false refusal, identical in both runs.
- **Trace:** retrieval is not the cause. M1: supported but non-responsive answers (4); M2: "not stated" answers returned as ANSWERED, a phrase gap in REL-402 (2); M3: the one false refusal, a bare "Khong" to a who-question. Directions in `docs/eval/runs/fix3-diagnosis.md`; nothing in `app/` changed.

## Local verification back -- 2026-11-09 (DEC-018)

- **eaka-verify ran locally on `315efd6`:** unit 1698, api 51 + 245, integration 404, llm-provider 3, all passed; 0 regressed against `6a2c72f`. Available RAM 1100-1380 MB at the start, 296 MB at the lowest during the run.
- **DEC-018:** local eaka-verify green before every push again; measurement stays on GitHub Actions.

## Repository out of OneDrive -- 2026-11-08

- **The working copy is now `C:\dev\eaka`:** a fresh clone plus the local-only files (`.env` files, `artifacts/`, `.backups/`, `data/`, `.verify/`), with counts, sizes and SHA256 checked against the old copy, which is untouched. Unit tests in `.venv312`: 1706 passed, 0 failed (reference only, outside the image).
- `master` and `feat/react-bits-ai-motion` were wrongly listed as unpushed; both are in `origin/main`.
- DEC-016's verification part ended with DEC-018 (2026-11-09). See `docs/status/2026-11-08-move-out-of-onedrive.md`.

## FIX 2d -- 2026-11-08 (REL-303 on by default after an Actions batch)

- **Ollama pinned (DEC-014):** version 0.40.15 on CUDA, auto-update off, checked by every eval runner.
- **REL-303 handles English and unaccented questions;** the 4 unit tests that broke when it was on are fixed. **On by default** after a DEC-013 batch on GitHub Actions (DEC-016, CPU): relevance set from 6 to 5 false answers, false-refusal set, RBAC (0 leaks, retrieval 18/18) and UAT (100/100 proxy) unchanged (`docs/eval/runs/fix2d-rel303-actions.md`).
- **`false_refusal_dev_v1` approved,** fingerprinted and gradable. **Held-out v1 labels** accepted at diagnostic level.
- **UAT runs on GitHub Actions** from `eval-data/`; a 5-question run matched the local CUDA answers.
- See `docs/status/2026-11-08-session-report.md`.

## Held-out v2 batch 1 -- 2026-11-07 (gold awaiting owner review)

- **20 questions from team members frozen word for word.** Gold drafted from the PDFs only, and every excerpt checked against its page. The system has not run on this set (DEC-012).
- **Next:** owner approves `docs/eval/heldout-v2-review.md`, then the gold is frozen.

## FIX 2c -- 2026-11-08 (REL-402 on by default; REL-303 meets DEC-013, awaiting owner decision)

- **REL-402 is on by default.** Its last retrieval check was re-run and is clean, 18/18.
- **REL-303 with the question-word list, same batch, 2 runs each:** relevance set from 3 to 2 false answers and 19 to 20 correct, RBAC unchanged, UAT unchanged on all 100 answers (Q004 fixed), 0 leaks. It stays off until the owner decides.
- **DEC-013** replaces the sum rule: false answers must not increase on any single set.
- See `docs/eval/runs/fix2c-defaults.md`.

## FIX 2b -- 2026-11-08 (3 flags measured)

- **Same batch, 2 runs each, on the current defaults.** Baseline: 4 false and 18 correct on the relevance set, 1 false and 22 correct on RBAC, 99/100 proxy on UAT, 0 leaks.
- **REL-402 flag:** 3 false, 19 correct, nothing else changed. It meets the rule.
- **REL-303 flag:** 3 false, 19 correct, but it wrongly refuses Q004 (98/100).
- **REL-103 flag:** no fewer false answers, and 2 RBAC controls lost. It stays off.
- See `docs/eval/runs/fix2b-cues.md`.

## FIX 2 -- 2026-11-07 (groups 1 + 2 on by default)

- **The 5 held-out false answers come from 4 mechanisms:** a deterministic repair overriding an LLM refusal, a wrong value type with no unit check, off-topic clauses copied verbatim by the LLM, and rejected claims rescued by a weak signal. See `docs/eval/runs/fix2-diagnosis.md`.
- **Correction to FIX 1:** RBAC false answers under `strict` read as 0 to 1, because RBD-03 varies between runs. The choice of `strict` stands.
- **Measured with `answer_relevance_dev_v1`, 2 runs each:** baseline 8 false answers and 13 correct of 25. Group 1: 7 and 14. Group 2: 6 and 16. Group 4a: 8 and 13. All with 0 leaks and 99/100 proxy on Q001-Q100. See `docs/eval/runs/fix2-results.md`.
- **Groups 1 + 2 together, in one interleaved batch (DEC-011):** false answers 9 to 5 and correct answers 35 to 40 over the relevance and RBAC sets, 0 leaks in API and retrieval, all 100 UAT answers unchanged. They are now the default, and the flags roll them back. See `docs/eval/runs/fix2a-defaults.md`.
- **Group 4a stays off.** Its branch ran 11 to 32 times per run, but the flag would change the sources at most once.
- **Next:** continued in FIX 2b above.

## FIX 1 -- 2026-11-06

- **`strict` is the default for `RAG_DETERMINISTIC_ROUTE_MODE` (DEC-010).** RBAC false answers: 0 (`legacy` 5, `off` 1). Correct controls: 5 (`legacy` 4, `off` 3). 0 leaks and 99/100 proxy on Q001-Q100 in all three modes.
- **Held-out v1 diagnostic with `strict`:** false answers unchanged at 5/14, false refusals 15/26 (was 14/26), 12 PASS (was 11). The owner accepted the labels for the 10 changed answers at diagnostic level.
- **Next:** FIX 2 diagnosis of the 5 remaining held-out false answers.

## PROMPT 4.5 -- 2026-11-05 (in progress)

- **Reranker.** The configured cross-encoder `BAAI/bge-reranker-v2-m3` has not run in any measurement we have verified. On 2026-11-05 the model caches of `eaka-p3d-uat` and `enterprise-ai-uat-v2` held no weights for it, and the `eaka-p3d-uat` API log shows the fallback. Baseline v2 and held-out v1 ran on `eaka-p3d-uat`, so they ranked with `lexical_fallback`: the `reranker_score` values there are alignment scores. The five other model cache volumes were not checked. Baseline v2 stays the dev baseline, labelled `lexical_fallback`; there is no baseline v3.
- **Fallback is visible.** `reranker_mode` in `/health/ready`, `RERANKER_FALLBACK_ACTIVE` in the log, eval runners refuse a mismatch. A timeout now falls back for that request only.
- **4.5a, 4.5b done.** Gate metrics and fingerprint question check; baseline v2 reproduces 99/100 proxy through `metrics.py`. Max dev/held-out Jaccard 0.190 (limit 0.60).
- **Official held-out v1 score (2 runs):** accuracy 27.5 %, with partial 30.0 %, false refusals 53.8 %, false answers 35.7 %, citations 41.7 % / 50.0 %, 0 leaks at RBAC smoke level. Graded by Claude, delegated by the owner.
- **Held-out v1 is now used for diagnosis, not a test set (DEC-008).**
- **Of the 11 PASS, 9 are correct refusals:** answerable accuracy 7.7 % (2/26), refusal accuracy 64.3 % (9/14).
- **PROMPT 4b done:** `diagnosis.md`. Of 14 false refusals, gold reached the prompt in 9; none failed at retrieval. The deterministic route caused 6 FAILs. The cross-encoder fell back to alignment scoring.
- **4.5c done:** RBAC dev set. Permission filtering held on 18/18 pairs with 0 leaks at retrieval and API level. Answers are weak: 4/18 controls pass and 5/18 negatives get an unrelated answer from a visible document.
- **Next:** owner decision on PROMPT 5 and the fixes to the deterministic route, the alignment filter and the validator.

## PROMPT 4 -- 2026-10-31 (in progress)

- **Handover 2026-11-05.** Branch `handover/2026-11-05`, `HANDOFF.md` rewritten, `eaka-rag-change-guard` paths corrected. Locked image: unit 1496 pass / 1 fail (image has no `docs/eval/`) / 17 xfail / 5 skip; API 296 pass; integration 404 pass / 3 xfail; Celery 4 pass.
- **Item 0a.** Eval runner:
  - transport, timeout and 5xx failures are `INFRA_ERROR` and are retried once at the end of the run;
  - the proxy grade excludes them.
- **Item 0b.** Pre-send prompt budget guard behind `LLM_PROMPT_TRUNCATION_GUARD_ENABLED` (off):
  - `LLM_TOKEN_ESTIMATE_RATIO=0.99`, calibrated on 36 Ollama calls;
  - the post-response check stays log-only.
- **Held-out v1.**
  - The design is approved.
  - 40 questions are drafted, with gold written from the source PDFs only.
  - All 63 excerpts are verified on their page.
  - No surface duplicate reaches 0.60.
  - 7 items have e5 cosine >= 0.90 (REVIEW).
  - No held-out 4-gram appears in `app/`.
  - The gold is approved and the set is frozen (SHA256 `e4dd3c69…`).
  - 2 VALID runs are done; the grading sheet is in `docs/eval/runs/heldout-v1-f3cdbf3/`.
  - Labelled and scored 2026-11-05 (`score.md`).
- Groups B/C are RBAC smoke-level (one tiny restricted document).

## PROMPT 3g -- 2026-10-31

**COMPLETED. Baseline v2 stays the official baseline.**

**Measurement at the old 4096 context** (`a6ac2bb`, logging proxy)
- 36 LLM calls for 100 UAT questions; prompt_tokens min 414, p50 1873, p95 2307, max 2979. None is at 4000 or more.
- Q071: 1645 tokens. Q073: 1923 and 1156. Q096: 2183 and 1357.
- Ollama 0.40.13 cuts a prompt longer than its context to about half the context, keeping the end; the system message is lost first.

**Server context** (`3481f86`)
- The development host runs Ollama with `OLLAMA_CONTEXT_LENGTH=8192`, approved by the owner; `/api/ps` reports 8192.
- The deployment docs now make this setting mandatory.
- No compose file runs an Ollama service.

**App guard** (`181a3be`): `LLM_CONTEXT_WINDOW` and `LLM_PROMPT_TRUNCATION_GUARD_ENABLED` (off). It warns on usage near the window or missing usage. Limitation: it cannot see Ollama's own truncation, which reports the shortened count.

**UAT at context 8192** (2 runs)
- Same as baseline v2, apart from Q096 noise and one host socket error on Q063 in run 1.
- Q073 is still answered in English.
- Q096 is a known issue (1/100).

## PROMPT 3f -- 2026-10-31

**COMPLETED.** **Baseline v2** (`artifacts/baseline-v2/`) is the official baseline for PROMPT 4.

**Latency (existing 3d/3e data)**
- No LLM timeouts or provider errors in 600 requests.
- Run-to-run answer changes go with large latency differences (median 8-20 s against under 1 s for unchanged cases), which points to extra generation steps in the cold run.
- The 3d-to-3e changes do not go with latency.

**`LLM_SEED`** (`84f71e7`)
- Ollama `/v1` honors the top-level `seed` and ignores `options`, so `num_ctx` is not applied either.
- Seed and warm-up runs: 99/100 identical, only Q096 differs. The seed changed no answer compared with PROMPT 3e.

**Exact KNN over permitted chunks** (`1b4cdfe`)
- Now the default, with `false` available for rollback.
- Model lanes pass with the flag on and off (semantic and hybrid, 5/5 each); unit 1696 / 17 xfail; integration 404 / 3 xfail.
- Latency budget: the statement's DB time stays at or below 5 % of the median end-to-end answer time. 1k-50k fit; 100k is NOT_VERIFIED.

**Baseline v2:** commit `1b4cdfe`, seed 20261031, temperature 0, exact KNN on, warm-up.
- 2 runs at 99/100 proxy.
- Identical to the PROMPT 3e warm runs except the known Q096 variance.

**Answer language guard:** designed only.

## PROMPT 3e -- 2026-10-31

**COMPLETED except the 100k benchmark cell. The exact-KNN default stays off pending the owner's decision.** Details and follow-ups are in `TASKS.md`; evidence is in `artifacts/prompt3e/` (local).

- **Leave-category labels:** fixed with general row binding (`e14f217`). Unit tests check the exact Vietnamese display strings. No mojibake is left under `app/`.
- **Eval harness:** added with an Ollama warm-up (`7631ae9`). Two warm-up runs from a cold start: proxy 99/100 each, and only Q096 differs between them (PROMPT 3d: 3 cases). Six answers changed against PROMPT 3d without touching their code paths, which points to Ollama state.
- **Exact KNN over permitted chunks** (`5e40bfa`), behind a flag that defaults to off. Unit and integration tests pass with both flag values.
  - Benchmark at 1k/10k/50k chunks: recall@k 1.0 for exact KNN; the current HNSW statement has a per-cell minimum recall of 0.0-0.825 and a mean of 0.04-0.91.
  - Wall p95 at 50k: 165-259 ms for exact KNN, 110-154 ms for the current statement.
  - The 100k cell was stopped for low memory.
- **Q073:** labeled FAIL. The empty `evidence_text` follows from the English answer (`evidence.py:115`).
- **Q071:** the `claim_validation_contradicted` verdict does not reproduce in isolation. Cause NOT_VERIFIED.

## PROMPT 3d CI green, mojibake repair with before/after UAT -- 2026-10-31

**COMPLETED except one deferred fix; Q073 label awaits the owner.**

**CI and repository**
- Backend and frontend CI are green (`60f5fd1`: Backend CI success, all 11 lanes including llm-provider, security scan and Docker build; Frontend CI success).
- `vite-monorepo` Gitlink was dropped and `frontend/eslint.config.js` is now tracked.
- `.claude/skills/` is committed; `.claude/settings.local.json` is ignored.

**HNSW post-filter recall (open, design only)**
- With the HNSW plan, `search_permitted_chunks` loses permitted chunks when more than 40 nearer index elements are unauthorized or dead. Nothing unauthorized is returned.
- Reproduced locally and held by two strict-xfail tests.
- CI caught no HNSW plan in 3 attempts (0/93 queries).
- Design: `docs/design/hnsw-permission-recall.md` (exact KNN over permitted chunks behind an `OFFSET 0` fence, flag-gated).

**UAT Q001-Q100**
- Isolated stack `eaka-p3d-uat` with UAT Corpus v2 re-bootstrapped (9 documents, 143 chunks, manifest `a0c71bbc...`), real Ollama `qwen2.5:3b`, pgvector 0.8.6.
- Sample EXPLAIN shows no HNSW use on this corpus.
- Proxy grade (status + cited document codes against the TASK-035.3B grade): baseline 97/100 and 99/100; after the fix 97/100 and 99/100.
- Groups: 96 cases identical in all four runs; 3 already varied in the baseline (Q002, Q033, Q096) and repeat by run order; 1 changed (Q073: same status and citation, answer switched from Vietnamese to English, label pending).
- Q071 abstains in every run although ND-HR-005 p.7 supports the reference answer (`claim_validation_contradicted`). This was already present in the baseline.

**The 98/98 figure is not an accuracy measure.** It was agent-graded ("inspected by the qualifying agent") on the Q001-Q100 tuning set, from a dirty-tree source snapshot (035.3A tar). That tar's `app/` equals HEAD except the `c72c5b7` logging change.

**Mojibake (`4534430`)**
- Nine literals now use Unicode escapes (bullet U+2022/U+F0B7, dong sign U+20AB).
- New tests: 10 behaviour tests (9 fail on the old code) and a guard that scans `app/`.
- Two leave-category labels are deferred: repairing them alone drops a row (see TASKS).
- Image `prompt3d-fix-test`: unit 1686 pass / 23 skip / 18 xfail; api-unit 51, api-integration 245, integration 401 + 3 xfail, llm-provider 3.

**NOT_VERIFIED:** generalization (no held-out set); the causes of Q073's language switch, the run-order variance and the Q071 contradiction verdict. Evidence is in `artifacts/prompt3d/` (local, git-ignored).

## PROMPT 3c small fixes before PROMPT 4 -- 2026-10-30

**COMPLETED.** Volume `7365c1dd...` removed (no container used it). Rate limiter isolated per test client without changing limiter logic; real-Redis 429 and Redis-unreachable fail-open/fail-closed are now tested. Image (`eaka-backend:prompt3c-test`): api-unit 51, api-integration 245, unit suite 1673 pass / 0 fail. Host with temporary PostgreSQL/Redis: api-unit 51, api-integration 245.
- Mojibake scan of `app/`, `scripts/`, config and deploy files: 11 lines in 3 runtime files, all in matching, splitting or answer-text code (not prompt templates or the no-answer message). Not fixed yet.
- CI on `wip/codex-handoff`: every run fails. Backend stops at Lint; frontend workflow is rejected before any job runs.
- Building from the OneDrive working tree failed with BuildKit `invalid file request scripts/test/compose.integration.yaml`; the image was built from a clean copy of the build context.

## PROMPT 3b reference test environment completion and cleanup -- 2026-10-30

**COMPLETED except volume removal (awaiting approval).**
- Test image copies `scripts/`; new `repo_layout` marker on 18 infrastructure-file tests (skip with reason outside a checkout, fail inside one). Image `python -m pytest -q` exit 0: 1671 pass / 23 skip / 17 xfail. Host: 1693 pass / 1 skip / 17 xfail. See `TESTING.md`.
- Integration in the image (`scripts/test/compose.integration.yaml`, tmpfs PostgreSQL/Redis, internal network) vs earlier Windows run: api-unit 49 = 49; integration 401 pass / 1 xfail (Windows 400 / 1 fail / 1 xfail; the fail was fixed in 3b); llm-provider 3 = 3; **api-integration 230 pass / 14 fail vs 244** because the login rate limiter counts across tests once real Redis is reachable (Windows pointed Redis at an unused port, so the limiter failed open). With `RATE_LIMIT_ENABLED=false` the file passes 24/24.
- PyMuPDF 1.28.2 (image) vs 2.0 (`.venv312`): identical page count, page text, chunks and tokens on 4 synthetic PDFs; PDF integration tests identical.
- Cleanup: `.venv*/` ignored; SYSTEM-memory test and `RAG_DESIGN.md` aligned; citation-failure fallback now logs a content-free WARNING; safe Ruff fixes in `tests/containment*` (1 E501 left).

## PROMPT 3 follow-up: image built from the approved lock -- 2026-10-30

**COMPLETED; no answer logic changed. The reference test environment is now the image built from `requirements.lock`.** Earlier results (1692 pass / 17 xfail on Python 3.11 `.venv` and 3.12 `.venv312`) ran on unpinned, drifted dependencies (38 packages differ from the accepted lock).
- `.dockerignore` now excludes `.venv*`, `artifacts`, `.backups`, `data`, `.ci-data`, `vite-monorepo` and nested caches; estimated context 2,632 MiB -> 7.9 MiB (BuildKit transferred 1.66 MB).
- Dockerfile installs `--no-deps -r requirements.lock` plus `pip check`; test stage pins pytest 9.2.0, pluggy 1.7.0, iniconfig 2.3.1, ruff 0.17.3.
- `eaka-backend:prompt3-lock` (runtime, ~23.9 min cold build): `pip freeze` matches all 91 lock pins plus `wheel` 0.45.1 = the accepted 92-package lock; tiktoken encodes offline as user `app` with `--network=none`.
- `eaka-backend:prompt3-lock-test`, `--network=none`, Python 3.12.16: 1662 pass / 7 fail / 12 skip / 17 xfail / 2 collection errors vs `.venv312` 1692 / 0 / 1 / 17. All differences are files outside the image (`scripts/`, `deploy/`, compose, Dockerfile, `.env.example`, `frontend/`) or no Docker Compose CLI; no library-version difference changed any outcome.
- Frontend `npm audit fix` (dev-only bumps): lint/typecheck/Vitest 40/40/build pass; remaining finding is production `zod` 3.25.76 (needs major 4).

## PROMPT 3 tiktoken offline bundle and backend dependency lock -- 2026-10-30

**COMPLETED for source changes; image build NOT_RUN (awaiting approval); no answer logic changed.**
- Dockerfile builder pre-downloads `cl100k_base` into `TIKTOKEN_CACHE_DIR=/opt/tiktoken`; runtime copies it and sets the same ENV. Host check: empty cache with sockets blocked fails on `openaipublic.blob.core.windows.net`; with the cache present the encoding loads with sockets blocked.
- `SECURITY.md` and `ENVIRONMENT_VARIABLES.md` corrected: tiktoken is not network-free without a cached encoding.
- New `requirements.lock` (uv 0.13.6, Linux x86_64, Python 3.12) constrained to the accepted TASK-035.3A 92-package lock: 91 pins, all versions identical, only `wheel` (build tooling) absent. No upgrade. Dockerfile does not use it yet.
- Drift found: an unpinned `pip install -e ".[dev]"` today (`.venv312`) differs from the accepted lock in 38 packages (e.g. fastapi 0.162.0, PyMuPDF 2.0 plus new pymupdf-layout/onnxruntime, torch 2.15.0, huggingface-hub 2.4.0). The current unpinned Dockerfile would drift the same way.
- Frontend `npm audit`: 6 findings (3 high, 3 moderate). Only `zod` 3.25.76 is a production dependency and its fix needs a breaking major (4.6.7). `npm audit fix` not run (awaiting approval). Lint 0 errors / 7 warnings, typecheck, Vitest 40/40 and build pass.
- `.dockerignore` does not exclude `.venv312`.

## Takeover test realignment (PROMPT 1, PROMPT 2, pre-PROMPT 3) -- 2026-10-30

**COMPLETED for test-contract realignment; no application code changed.**
- PROMPT 1: AUTH-02 workspace copied to `%USERPROFILE%\eaka-backups\auth02-20261030-0057\` (27,299 files, 397.01 MiB, SHA-256 27,299/27,299 match). Temp original untouched, not in Git; off-host backup still open.
- PROMPT 2 (`283cb91`, `tests/` only): default suite on Python 3.11.0 went from 1692 pass / 14 fail / 3 xfail to 1692 pass / 0 fail / 17 xfail (3 pre-existing + 14 S01 contracts). The follow-up topic-loss xfail and the 2 invalid-citation xfails sit in integration lanes.
- Python 3.12.10 `.venv312` (torch 2.15.0+cpu): default suite identical, 1692 pass / 1 skip / 17 xfail / 0 fail. `.venv312` is not git-ignored and is not committed.
- Invalid citation (`fc0d63e`): spec now matches the fail-safe code path (NO_ANSWER, empty citations, fixed no-answer persisted). No citation error code reaches structured logs or audit metadata (open, report only).
- Integration on a throwaway pgvector pg17 DB, Python 3.12: api-unit 49/49, api-integration 244/244, integration 400 pass / 1 fail / 1 xfail, llm-provider 3/3.
- Remaining fail `test_internal_system_messages_are_not_grounding_prompt_memory` is a stale assertion: since `206cee3` history only rewrites the query and the prompt history block is empty (unit-tested), but `RAG_DESIGN.md` still describes history in the prompt.
- Still open: full-tree Ruff (33 lint, 7 format, pre-existing); Travel Approval follow-up topic loss; Celery/model/real-LLM lanes NOT_VERIFIED.

## TASK-035.3M dependency exposure and remediation decision -- 2026-10-14

**COMPLETED for read-only triage; dependency remediation and CI implementation NOT AUTHORIZED; RC NO-GO.** Six 035.3M reports identify seven version-matching frontend advisories across five dev-tool lock entries, trace actual ESLint/PostCSS/Vite/Vitest call paths, separate assessed production-static-bundle absence from build/development exposure, and propose package-specific fixes plus CI gates. Four brace advisories and Vite are recommended for pre-candidate remediation; nanoid/Vitest current paths have scoped not-applicable recommendations requiring security-owner acceptance. OSV and PyPI public-only backend audit attempts both failed DNS, so full backend and image advisory coverage remain **NOT VERIFIED**. No production code, manifest, lock, workflow, Docker/V2 resource, Git index or historical evidence was changed. Source versioning approval **NOT GRANTED**; current RAG B19/B21/R18 safety **OPEN/FAIL**, API/worker R05 skew **UNRESOLVED**, full-tree Ruff and eight-path staging whitespace FAIL, TASK-035 **IN PROGRESS**, RC **NO-GO**, approved deferrals **0**. Historical H5.2 V2 98/98 and failed 035.3B candidate remain distinct.

## TASK-035.3L dependency security and CI qualification -- 2026-10-14

**COMPLETED as bounded evidence and remediation proposal; RC NO-GO.** Seven current reports are in `docs/release/TASK-035.3L-*20261014.md`. Targeted official advisory review found five affected frontend dev-tool lock entries across seven distinct advisories, while the checked React Router RSC-CSRF issue does not affect locked 7.18.2. Their deployed exploitability is unproven. Fresh full frontend/backend and container scans are **NOT VERIFIED**; host Python 3.11 differs from required >=3.12, pip-audit public-pin query failed DNS, and no image scanner/SBOM was available. Local app-only Ruff/format/compile/narrow security scan and frontend type/lint/Vitest 40/40/mocked Chromium 15/15/isolated build passed in limited scope; no current CI run or live candidate qualification was shown. Full-tree Ruff and eight-path staging whitespace failures persist. RAG unsupported-answer safety B19/B21/R18 **OPEN/FAIL**, active API/worker skew R05 **UNRESOLVED**, source versioning approval **NOT GRANTED**, TASK-035 **IN PROGRESS**, RC **NO-GO**. Historical H5.2 V2 acceptance is not promoted to this source state. No production source, dependency/lock, CI, Docker image, active V2 or original Git index was modified.

## TASK-035.3K source versioning approval gate -- 2026-10-14

**COMPLETED for bounded review; READY_FOR_VERSIONING_APPROVAL NO, RC NO-GO.** At entry all 035.3J 666-path identities, 495-file source archive and key historical captures matched; the subsequent authorized `TASKS.md` and `PROJECT_STATUS.md` updates are the two expected documentation hash differences from the frozen manifest. Its self-path is not hashed within the list. All 103 review-required paths await owners; the locally present Gitlink still lacks a documented/reachable fetch path and verified license. In an independent 497-file simulation, exact staged membership and copy hashes passed, but `git diff --cached --check` failed with 15 findings in eight paths. Original `.git/index` SHA-256 remained unchanged. Selected Ruff and 49 focused units passed; full-tree Ruff remains failed. See `docs/release/TASK-035.3K-*20261014.*`. No owner approval, commit, tag, push, source/runtime change, off-host backup or independent reproducible build was established. H5.2 historical 98/98 and frozen 035.3B failure remain separate; RAG answer safety **OPEN/FAIL**, active API/worker skew **UNRESOLVED**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3J reviewed source selection/versioning readiness -- 2026-10-14

**COMPLETED as a bounded decision package; source selection READY_FOR_REVIEW,
versioning approval NOT READY, RC NO-GO.** The 035.3I 495-file archive and
all selected original hashes remain intact. An exact per-path proposed Git
staging manifest and five companion decisions classify production source,
tests/tooling, docs, experiments, private evidence, generated output and
owner-review paths. The locally available `vite-monorepo` Gitlink lacks a
parent `.gitmodules` fetch mapping and nested origin, so fresh-clone
recoverability is not established. Full original repository Ruff failures
remain visible. No Git add/commit/tag/push, source edit, image/service or
database action occurred. See `docs/release/TASK-035.3J-*20261014.*`.
Historical H5.2 V2 98/98 remains scoped PASS; frozen 035.3B candidate remains
FAILED; 035.3H frontend mock correction remains PASS in its scope. RAG
unsupported-answer safety **OPEN/FAIL**, B19/B21/R18 open, active API/worker
skew **UNRESOLVED**, approved deferrals **0**, TASK-035 **IN PROGRESS**, RC
**NO-GO**.

## TASK-035.3I source hygiene/reproducible baseline preparation -- 2026-10-14

**COMPLETED for bounded local inventory/preservation; RC NO-GO.** Full
working-tree classification and a unique 495-file reviewed source tar were
created with per-file SHA-256 and independently verified extraction. Shared
035.3A source paths show zero hash drift; the 035.3H frontend correction is
included, but the frozen 035.3B candidate remains FAILED. Full repository
Ruff check/format still FAIL on preserved scratch/research files; the
filtered source copy passes both. Focused extracted units 49/49 and current
frontend type/lint/Vitest 40/40/mocked Chromium 15/15/isolated build passed
in their scopes; one broader unit attempt was interrupted without result.
No production source, service, database, Git history or historical evidence was changed;
one release-inventory script and the checkpoint documents were added.
See the six `docs/release/TASK-035.3I-*20261014.md` reports. Source archive is
local, not independent build or off-host DR proof. RAG answer safety
**OPEN/FAIL**, B19/B21/R18 open, API/worker skew **UNRESOLVED**, deferrals
**0**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3H confirmation-dialog keyboard remediation -- 2026-10-14

**COMPLETED in local frontend scope; RC NO-GO.** Both 035.3G dialog failures
were reproduced and corrected in the shared frontend component. Focused
component tests passed 4/4; focused mocked Chromium accessibility passed
6/6; full frontend typecheck and isolated build passed; lint passed with
seven unchanged warnings; Vitest passed 40/40 and mocked Chromium passed
15/15. The [035.3H report](docs/release/TASK-035.3H-confirmation-dialog-remediation-20261014.md)
records root cause, source/test hashes, before/after focus behavior and
remaining gaps. P14's dialog sub-check is closed; P14/R19 live/broader
accessibility criteria are not fully accepted. No backend, active V2 runtime,
failed candidate, dependency, origin or source-map configuration was changed.
RAG unsupported-answer safety **OPEN/FAIL**, API/worker skew **UNRESOLVED**,
approved deferrals **0**, TASK-035 **IN PROGRESS**, RC **NO-GO**.

## TASK-035.3G frontend delivery/accessibility verification -- 2026-10-14

**COMPLETED for its local static/mock scope with newly verified keyboard
FAILURES; RC NO-GO.** Typecheck/build and 36/36 Vitest passed; lint had seven
warnings. Mocked Chromium 11/13 passed; both failures concern confirmation
dialog focus and Escape. The previously existing nine mocked tests passed.
The build-time localhost fallback and referenced source-content map are
verified local configuration/exposure risks, not proof of a production
misconfiguration or public secret leak. Static frontend/backend contract
comparison found no established live compatibility result. Source-hygiene
Ruff failures remain; no file was discarded. See five
`docs/release/TASK-035.3G-*20261014.md` reports and the 035.2 matrix
addendum. Active V2 service identities remained unchanged and healthy; no
live E2E or protected data operation ran. RAG answer safety remains
**OPEN/FAIL**, API/worker skew **UNRESOLVED**, deferrals **0**, TASK-035 **IN
PROGRESS**, RC **NO-GO**.

## TASK-035.3F independent qualification -- 2026-10-14

**COMPLETED in static/mock/host-unit scope; RC NO-GO.** Frontend typecheck,
build, 36 Vitest units and nine mocked Chromium E2E tests passed; lint passed
with seven warnings. Backend app-only Ruff/format, host Python 3.11 compile,
`pip check`, limited security scan and 1423 non-red unit tests passed (three
expected failures). Repo-wide Ruff/format are not green because pre-existing
scratch/experimental files fail; red 035.3C.2 and 035.3E safety contracts
were excluded from the non-red unit run and remain open. Compose config syntax
passed; no image or service changed. Live frontend, current vulnerability
data, production TLS, full security/observability and rollback remain gaps.
Five evidence/plan documents are linked from `TASKS.md` and the 035.2 matrix
addendum. Accepted H5.2 V2 scope is preserved; frozen 035.3B candidate still
FAILED. Unsupported-answer safety and current B19/B21 RC materiality are
OPEN, active API/worker skew UNRESOLVED, approved deferrals 0, TASK-035 IN
PROGRESS, RC NO-GO.

## TASK-035.3E context-admission investigation -- 2026-10-14

**COMPLETED as bounded investigation; NO DEFENSIBLE CORRECTION IDENTIFIED.**
The first observed unsafe progression in 035.3B was admission of two
permission-visible but question-irrelevant sources into answer context.
Synthetic A–O context tests completed 11 pass / 4 fail (all four intended
irrelevant-hit exclusions failed); 0/8 material-answer positive controls were
lost by the current permissive boundary. Two separate final-claim controls
both returned unsafe `SUPPORTED`. A zero-reranker-score or lexical
cutoff lacks defensible semantics and would risk multilingual false abstention.
Contradictory/incomplete context can be useful for correction or abstention,
so selection is not final-answer support. The independent final responsiveness
defect remains OPEN. Report:
`docs/release/TASK-035.3E-bounded-context-admission-investigation-20261014.md`.
Accepted V2 and frozen failed candidate identities/evidence were checked
read-only; no production source, service, database, model or corpus was changed.
TASK-035 remains **IN PROGRESS**, RC **NO-GO**, candidate **FAIL/preserved**,
source-level fix **NOT READY**, new candidate build **NOT READY**.

## TASK-035.3D release safety decision -- 2026-10-14

**COMPLETED as a bounded documentation/decision checkpoint; RC NO-GO.** The
known 035.3B permission-aware unsupported-answer defect is an open mandatory
safety blocker, despite historically valid H5.2 V2 and candidate broad 98/98
supported-case results. Direct RBAC denial passed, but unrelated accessible
evidence was admitted and its grounded yet nonresponsive answer returned
ANSWERED instead of NO_ANSWER with zero citations. Context admission and final
responsiveness show verified problems; exact generation/repair origin remains
UNKNOWN. The 80-criterion matrix has a dated current-status addendum for
B19/B21 and other affected rows; no unrelated historical PASS was erased.
Both 2E and 2F selected **NO SAFE MECHANISM**. Current release strategy is
explicit NO-GO; a bounded context-admission investigation is recommended only
under separate authorization. Narrowed scope is **UNPROVEN**, not approved.
See `docs/release/TASK-035.3D-release-safety-decision-20261014.md` and its
linked affected-criteria, blocker, owner-decision and next-action documents.
No production code, active V2 runtime, failed candidate, database, Redis,
model, corpus or release policy changed. TASK-035 **IN PROGRESS**, approved
deferrals **0**, RC sign-off **NOT GRANTED**.

## TASK-035.3C.2F obligation analysis -- 2026-10-14

**COMPLETED for bounded synthetic/offline research; NO SAFE MECHANISM
SELECTED.** A new independent 12-development/24-final-test manifest was frozen
before one-shot evaluation. Existing validation falsely accepted 11/14
non-ACCEPT final cases and rejected 3/10 valid answers. Automatic
question/evidence-only obligation extraction plus per-obligation E5 coverage
reduced unsafe accepts to 2/14 but rejected all 10 valid answers; the
intersection retained one unsafe accept and also rejected all 10. The
extractor missed all three genuine development/final authority conflicts.
The oracle-obligation cosine diagnostic also rejected all 10 final positives.
No final-test tuning occurred. Synthetic authorization scoping is not a
production RBAC or release-gate proof. Experimental artifacts and decision:
`docs/release/TASK-035.3C.2F-feasibility-decision-20261014.md` and
`artifacts/task-035-3c2f-20261014/`. Production source hashes and accepted
V2 container identities stayed unchanged in read-only checks; broad V2 and
database integrity were not rerun. TASK-035.3C.2 source correction remains
**PARTIAL / BLOCKED**, TASK-035 **IN PROGRESS**, frozen candidate
**FAIL/preserved**, and RC sign-off **NOT GRANTED**.

## TASK-035.3C.2E isolated multilingual entailment evaluation -- 2026-10-14

**COMPLETED for bounded synthetic/offline research; NO SAFE MECHANISM
SELECTED.** A new 36-case English/Vietnamese/mixed manifest (12 development,
24 held-out pilot) compared the existing claim validator, locally cached E5
similarity, and a constrained localhost Qwen judge. The existing validator
had 7/14 unsafe held-out acceptances and 5/10 false abstentions; E5 had 2/14
and 10/10; the initial judge had 0 and 10/10, with 2/36 malformed outputs.
A revised schema judge recovered development positives but falsely accepted
an omitted condition, negation reversal, and unresolved authority conflict;
its 12/12 repeated decisions repeated those errors. No new production source,
model dependency, image or deployment changed. Active V2 remained healthy;
the frozen failed candidate remains preserved and stopped. See
`docs/release/TASK-035.3C.2E-evaluation-design-20261014.md` and
`docs/release/TASK-035.3C.2E-decision-20261014.md`. TASK-035.3C.2 stays
**PARTIAL / BLOCKED**, TASK-035 **IN PROGRESS**, and RC sign-off **NOT GRANTED**.

## TASK-035.3C.2 multilingual responsiveness correction -- 2026-10-14

**PARTIAL / BLOCKED at the authorized design gate; no production correction.**
The synthetic A-O claim-validation contract completed 7 PASS / 8 FAIL: five
grounded-but-nonresponsive or incomplete claims falsely pass, while three
valid Vietnamese/mixed-language/conditional controls falsely abstain. Existing
035.3C.1 tests remain 4 PASS / 3 expected failures. No evidence-backed
generic deterministic or model-based decision rule yet preserves both sides;
a lexical gate or relative reranker cutoff would be unsafe. The approved
instruction to stop if no defensible correction is established was applied.
Only test and documentation files changed. V2 and the frozen failed candidate
retain their recorded container/image identities; neither was restarted or
rebuilt. See
`docs/release/TASK-035.3C.2-multilingual-responsiveness-design-stop-20261014.md`.
TASK-035 is **IN PROGRESS**, candidate qualification **FAIL**, and RC sign-off
**NOT GRANTED**.

## TASK-035.3C.1 runtime rebaseline and root-cause verification -- 2026-10-14

**COMPLETED for the authorized diagnostic scope; no production correction.**
Read-only accepted V2 verification passed for the documented 9 READY documents,
143 chunk identities/content hashes, 3 users, migration `20260822_0011`,
grants, source PDFs and H5.2 artifact hashes after the host restart. The
stopped 035.3B candidate, images and four volumes remain preserved; its
database integrity is **NOT VERIFIED** without separately authorized startup.
A host reboot is verified, but the precise exit-255 mechanism is unknown.
Synthetic controls reproduced the generic answer-responsiveness gap and a
Vietnamese false-abstention risk (4 passed, 3 expected failures); no code or
image was changed. The older 035.3C status below is historical and its V2
rebaseline uncertainty is superseded by this checkpoint. See
`docs/release/TASK-035.3C.1-runtime-integrity-root-cause-20261014.md`.
The failed candidate remains **FAIL**, TASK-035 **IN PROGRESS**, and RC sign-off
**NOT GRANTED**.

## TASK-035.3C permission-aware answer-relevance diagnostic -- 2026-10-14

**PARTIAL / BLOCKED; no generic correction implemented.** The failed 035.3B
capture and a synthetic probe establish that a verbatim cited clause can pass
claim validation while not answering the user's question. Reranker score zero
is not a calibrated irrelevance flag, and the complete generation/retrieval
causal chain is not preserved. During read-only inspection, all four isolated
035.3B containers were found exited with code 255; their images and volumes
remain. The accepted V2 containers were up/healthy but had recently restarted.
No services, databases, volumes or application source were modified in this
checkpoint. Current candidate DB integrity and post-restart V2 data baseline
are unverified, so remediation stopped under the integrity hard-stop rule.
See `docs/release/TASK-035.3C-permission-answer-relevance-diagnostic-20261014.md`
for boundary analysis and synthetic A-J regression design. The old candidate
remains **FAIL**; TASK-035 is **IN PROGRESS** and RC sign-off is **NOT GRANTED**.

## TASK-035.3B isolated candidate broad V2 requalification -- 2026-10-13

TASK-035.3B's authorized restore, frozen broad run, source/citation review,
safety/repeatability gates and post-run integrity assessment are **COMPLETED**.
The isolated candidate restored 9 READY documents/143 chunks/3 users with
verified grants and a successful second-database pre-run restore. Original
Q001-Q100 completed with 98/98 supported semantic/material answers, 101/101
persisted citation identities, and safe Q018/Q100 abstentions. The documented
nine-case repeat was 9/9 and existing six-case safety smoke was 6/6. However,
an independent STAFF private-policy question received an unrelated, cited
organization-document answer instead of NO_ANSWER. Direct private-document and
cross-user access were denied; no private-content leak was observed, but the
unsupported-answer safety gate **FAILED**. Overall candidate qualification is
**FAIL**, despite broad PASS. Active V2 and 035.3A synthetic resources stayed
intact. See
`docs/release/TASK-035.3B-isolated-candidate-qualification-20261013.md`.
TASK-035 remains **IN PROGRESS**; active API/worker skew remains, next release
verification is not ready, and RC sign-off is **NOT GRANTED**. No code change,
image rebuild or candidate promotion is authorized by this result.

## TASK-035.3A isolated candidate qualification -- 2026-10-13

TASK-035.3A is **COMPLETED for its authorized isolated build/compatibility scope**.
Two uniquely tagged candidate images share the same 217 application-file hashes,
92 exact installed package versions, and Python 3.12.15 runtime. Focused checks
passed (506 unit, 70 isolated-DB integration, static/security, Celery ping,
synthetic READY ingestion, materially supported citation, private-document RBAC
and safe NO_ANSWER). The accepted H5.2 V2 API/worker containers, images, Redis
mapping, and 9 READY/143 chunks/3 users/migration baseline stayed intact. The
active API/worker skew **still exists**; only the isolated candidate pair is
aligned. Candidate reproducibility is partial, and broad V2 acceptance on the
candidate has **NOT RUN**. See
`docs/release/TASK-035.3A-isolated-candidate-qualification-20261013.md`.
TASK-035 remains **IN PROGRESS**; TASK-035.3 overall and subsequent phases are
not complete. RC sign-off is **NOT GRANTED** and no deployment is authorized.

## TASK-035.2A RC candidate readiness planning -- 2026-10-13

TASK-035.2A is **COMPLETED as a planning-only checkpoint**. Read-only source,
corpus, evidence, image-identity and database checks found no material H5.2 V2
baseline drift. The eight-file API/worker source difference and 22 installed
package-version differences persist; no direct document-task source-path
regression was demonstrated, but single-candidate identity remains an RC
blocker. The conditional recommendation is to prepare one reviewed,
dependency-frozen API/worker candidate in isolation under separate approval
and then requalify it. See
`docs/release/TASK-035.2A-rc-candidate-readiness-20261013.md`. TASK-035 is
**IN PROGRESS**; TASK-035.3 has not started; RC sign-off is **NOT GRANTED**.

## TASK-035.2 acceptance traceability and deferral review -- 2026-10-13

TASK-035.2 is **COMPLETED as a read-only documentation checkpoint**. The
80-criterion acceptance matrix has 9 scoped PASS, 1 FAIL (API/worker candidate
identity skew), 17 NOT_RUN, 43 EVIDENCE_GAP, 7 CONFLICT, and 3
DEFERRAL_PROPOSED. The seven reviewed deferral proposals remain
`PENDING_REVIEW`; **zero are approved**. The original TASK-034.1 real-LLM
report remains IN_PROGRESS with empty case results and is not automatically
superseded by the passing H5.2 V2 qualification. Evidence:
`docs/release/TASK-035.2-acceptance-traceability-matrix-20261013.md`,
`docs/release/TASK-035.2-release-deferral-register-20261013.md`, and
`docs/release/TASK-035.2-verification-coverage-summary-20261013.md`.
TASK-035 remains **IN PROGRESS**; TASK-035.3 onward have not started. No current
frontend, production/security, isolated integration, or DR gate was executed
by this checkpoint. No RC sign-off is granted.

## TASK-035.1 baseline protection and contract reconciliation -- 2026-10-13

TASK-035 is **IN PROGRESS**, limited so far to the authorized 035.1 evidence
checkpoint. The accepted H5.2 V2 API image matches all 216 current application
Python files, while the older worker differs in eight RAG/chat/citation files
and 22 installed package versions. No direct Celery task/pipeline source
contract difference was found, but the version skew blocks an unqualified RC
candidate identity. Current source, image, corpus, evidence and Redis recovery
identities, along with unresolved release-authority decisions, are documented
in `docs/release/TASK-035.1-baseline-manifest-20261013.md` and
`docs/release/TASK-035.1-release-contract-reconciliation-20261013.md`.
TASK-035.2 onward are not started. **No RC sign-off**, commit, tag, external
backup, runtime rebuild, database write, or corpus change occurred.

## RAG-H5.2 V2 final qualification -- 2026-10-13

**RAG-H5.2 COMPLETED for isolated UAT Corpus v2; TASK-035 ELIGIBLE / NOT STARTED.**
The frozen final API image `sha256:1f057785bd8cacb68aa8573e3aa12e29a23c37692e0ad045997770d4adf2648e`
passed the broad Q001-Q100 run: 100/100 transport, 98/98 supported answers
manually checked against material source evidence, 101/101 valid persisted
citation identities, Q018 safe conflict abstention, Q100 safe unsupported
abstention, and zero infrastructure errors. Final-image safety/permission smoke
passed 6/6; high-risk repeatability passed 9/9. The previously independent
restored corpus passed corrected current-image smoke 6/6 and retained 9 READY
documents, 143 chunks, 3 users and migration `20260822_0011`. Active V2
services remain healthy with zero restarts/OOM. The 13-file backup package and
all nine source PDFs match SHA-256. Performance was measured (broad p95
23.75 s) without a repository-defined p95 ceiling.

This qualifies RAG-H5.2, **not** TASK-035 release-candidate sign-off. No
verified off-host backup is claimed; historical Celery accounting remains
UNKNOWN; Q018 policy precedence remains unresolved. The independent
restore-check API had a Docker stop anomaly after its passing smoke but is now
exited, and the active V2 stack was unaffected. Full evidence and limits:
`artifacts/uat-corpus-v2/h5-2-qualification-20261013.md` and the superseding
supported-failure ledger of the same date. Earlier checkpoints below are
historical and are superseded for current RAG-H5.2 status.

## RAG-H5.2 V2 qualification checkpoint -- 2026-10-12

**RAG-H5.2 remains IN PROGRESS; TASK-035 remains BLOCKED / NOT STARTED.**
Redis infrastructure recovery remains completed. The isolated V2 broad frozen
Q001-Q100 run completed 100/100 requests with zero transport errors, but this is
not a semantic pass. The applicability denominator remains 98 supported cases;
Q018 is an unresolved authority conflict and Q100 is unsupported safe NO_ANSWER.
Targeted generic RAG fixes closed Q042/Q043/Q045/Q047/Q048/Q050 and preserved
the current CEO/CTO, Q096, Q097, representative, and six-case smoke gates.
Supported Q055/Q080/Q084/Q088/Q089/Q091 remain confirmed failures; Q090 is
cross-run inconsistent, and several truncated/partial answers need adjudication.
The broad run predates the targeted fixes and has not been repeated on the final
image, so its current 98-case pass rate is not certified. Citation registry
identity is 95/95 in that broad capture, but material support has failures.
See `artifacts/uat-corpus-v2/h5-2-qualification-20261012.md` for case-level
evidence, performance, reproducibility limits, and the next checkpoint.

## Isolated UAT Corpus v2 Redis recovery -- 2026-10-12

**REDIS RECOVERY COMPLETED** after the approved Redis-only cutover and a further
read-only post-cutover verification. The active V2 Redis service is healthy on
`enterprise-ai-uat-v2_redis_recovered_cutover_20261010`; API live/ready are HTTP
200, worker and PostgreSQL are healthy, and Redis has zero restarts/OOM. The
monitored PostgreSQL baseline remains 9 READY documents, 143 chunks, 3 users,
and Alembic `20260822_0011`; backend source hash is unchanged. No Celery task
execution was observed, but historical Celery accounting is **UNKNOWN**. The
initial Redis autosave dirty-counter origin is unresolved although the saves
match configured thresholds and completed successfully.

The evidence and limitations are recorded in
`artifacts/uat-corpus-v2/redis-recovery-20261010/postreboot-cutover-integrity-20261011.md`.
This isolated V2 recovery does not resolve the separate historical September
corpus provenance gaps documented below. RAG-H5.2 remains **IN PROGRESS**;
TASK-035 remains **BLOCKED / NOT STARTED**. Resume RAG release work separately;
no broad benchmark was executed in this infrastructure finalization.

## RAG-H5.2 September corpus source recovery -- 2026-09-29

Authoritative-source forensics recovered and preserved nine verified source binaries
without changing any runtime or persistent volume:

- Six Nova Digital PDFs were found in the locally synchronized OneDrive folder
  `Máy tính/Chính sách ct`. Their filenames, exact byte sizes, document IDs,
  READY states, organization scope, page layout, and policy content agree with the
  retained UAT document-library screenshot and September RAG artifacts. The
  organization binary also matches the SHA-256 stored in the August database and the
  September artifact facts (`2021`, approximately `180` staff), excluding the later
  editable variant that contains different values.
- The exact generic leave-policy binary was recovered from the August upload archive.
  Its SHA-256 is
  `24178db420422e474326986672b6c15cc67373ee6adbe1489ba5e8addf95f4f4`, matching the
  September restoration ledger.
- The exact deterministic UAT grounding and shared-policy PDFs were recovered from the
  same archive. Their hashes match the stale database, while the seed path, screenshot,
  and September artifacts establish their logical metadata and access behavior.

The diagnostic manifest is
`artifacts/rag-h5-2-september-corpus-recovery/manifest.json`; recovered binaries are
copied under its `sources/` directory. Current classification is `9 VERIFIED_SOURCE`,
`1 PROBABLE_SOURCE`, `1 PARTIAL_SOURCE`, and `1 MISSING`. The probable entry is the private
`UAT Live Upload 1786697622220`: its ID, logical content, permission behavior, and
deterministic generator survive, but its original generated PDF/checksum do not. The
partial entry is retained successful-run binary `uat-live-1786698102732.pdf`; its
title, content, READY contract, and access behavior are recoverable, but its historical
database ID is not. One additional active READY record implied by the verified
12-document aggregate remains wholly unidentified.

Git history contains no tracked/deleted corpus files, and unreachable Git objects are
source/test/documentation snapshots rather than policy binaries. Targeted host,
OneDrive, Documents, Desktop, Downloads, and `E:` searches found no other September
source or database backup. Manual OneDrive recycle-bin/version-history recovery is now
required for the original `1786697622220` live-upload binary, the historical row for
`1786698102732`, and the final unidentified record.

Automatic isolated reconstruction is **NOT SAFE** because authoritative documents,
complete document metadata, and the permission manifest remain incomplete. No users,
documents, chunks, or embeddings were created; no H5.2 cluster or Exact-100 case was
run. RAG-H5.2 remains **IN PROGRESS** and TASK-035 remains **BLOCKED / NOT STARTED**.

## RAG-H5.2 runtime recovery forensic hard stop -- 2026-09-28

RAG-H5.2 remains **IN PROGRESS** and TASK-035 remains **BLOCKED / NOT STARTED**.
Compensation and cross-document synthesis retain their latest verified closed status.
No semantic cluster or Exact-100 case was executed in this checkpoint.

Read-only Docker and host forensics found no recoverable September runtime:

- Both visible Docker contexts target the same current Docker Desktop engine. The only
  Compose project is `enterprise-ai-knowledge-assistant`, and the only named volumes
  are its four fresh volumes created at `2026-09-28T14:24:15Z` or one second later.
- Docker Desktop logs show the former data disk could not be found by its disk ID and
  then report `detected no file system. Formatting` at `2026-09-28T14:05:15.514Z`.
  Older UI logs had shown 14 volumes before that restart. The current VHDX contains
  only the four new volume directories, so this is storage reinitialization rather
  than a CLI context or Compose-prefix mismatch.
- Read-only database counts remain `users=0`, `documents=0`, and `chunks=0`. API
  live/readiness are `200/200`, migration current/head is `20260822_0011`, restart
  count is `0`, and OOM killed is `false`; infrastructure health does not establish
  semantic-runtime readiness.
- The only database/upload backups are two 2026-08-09 PostgreSQL 17 custom dumps and
  their upload archives. They contain the expected tables, including users,
  documents, chunks, citations, and vector extension, but predate the September
  corpus. One upload archive contains only four synthetic UAT fixtures; the other
  contains older July/August uploads with different storage IDs. They are classified
  `STALE_PRE_SEPTEMBER_BACKUP`, not recovery candidates.
- The repository and Codex attachment directories contain no authoritative PDF/DOCX
  copies of the September policy corpus. Runtime artifacts preserve partial evidence
  and seven cited document IDs/titles, but not all 12 source binaries or complete
  document metadata. The documentation ZIP is documentation-only.

Expected September provenance remains: three UAT roles/accounts, 12 active READY
documents, 153 active chunks, 384-dimensional embeddings, and the recorded acceptance
document IDs. The restored leave document provenance is still documented below, but
its source PDF is not presently available. Exact recovery is therefore unavailable,
and deterministic reconstruction is only partial from current repository artifacts.

No seed, restore, document ingestion, user creation, embedding rebuild, volume
deletion, or persistent-state overwrite was performed. Resuming requires explicit
authorization plus authoritative copies/manifests for all September documents. The
recommended procedure is to preserve the current empty volumes, create an isolated
reconstruction project and new volumes, restore/recreate the three UAT accounts,
ingest checksum-verified authoritative documents through the normal pipeline, verify
12 READY documents / 153 chunks / 384-dimensional embeddings and representative IDs,
then switch acceptance execution only after provenance is demonstrated.

Hard stop: **no verified old state exists; reconstruction/reingestion and persistent
writes require user authorization and missing authoritative corpus assets**. The
active application queue remains benefits, person/organization, schedule/attendance
excluding Q018, and annual-leave allocation. Q018 remains a separate corpus-authority
conflict.

## RAG-H5.2 remaining release-gate checkpoint -- 2026-09-28

RAG-H5.2 remains **IN PROGRESS**. TASK-035 remains **BLOCKED / NOT STARTED**.
Compensation hardening is closed (`12/12 PASS`) and was not reopened. Exact-100 was
not rerun in this checkpoint.

The current repository ledgers and the latest per-cluster artifacts supersede stale
failures in the 2026-09-10 Exact-100 transport capture. Newer authoritative closure
artifacts are:

- `artifacts/rag-h5-2-compensation-gate-post-q059.json`
- `artifacts/rag-h5-2-security-cluster-final-closure.json`
- `artifacts/rag-h5-2-attendance-work-schedule-final-closure.json`
- `artifacts/rag-h5-2-leave-condition-binding-final-closure.json`
- `artifacts/rag-h5-2-cross-document-synthesis-final.json`
- `artifacts/rag-h5-2-cross-document-final-closure.json`

### Remaining inventory

There are **23 unresolved cases**: **22 application defects**, **1 corpus conflict**,
and no current infra, expected-no-answer, or insufficient-metadata blockers. The 36
case records covered by newer compensation, security, targeted attendance,
leave-condition, and cross-document closure gates are stale/superseded rather than
open failures.

| Cluster | Cases | Classification | Newer generic fix may cover | Runtime rerun |
| --- | --- | --- | --- | --- |
| Person/organization fact binding | Q006, Q008, Q010, Q011, Q012, Q015 | APPLICATION_DEFECT | Yes | Required |
| Schedule/attendance value binding | Q016, Q017, Q020, Q021, Q022, Q024, Q032, Q038 | APPLICATION_DEFECT | Yes | Required |
| Working-hours policy authority | Q018 | CORPUS_CONFLICT | No | Human authority required before adjudication |
| Annual-leave allocation | Q039, Q040 | APPLICATION_DEFECT | Yes | Required |
| Benefit value/condition binding | Q075, Q079, Q083, Q085, Q086, Q087 | APPLICATION_DEFECT | Yes | Required |

Q018 is not classified as a retrieval defect. The indexed policies contain overlapping
morning-start windows, and current metadata does not establish which document
supersedes the other. No policy authority was invented.

### Selected cluster result: cross-document synthesis

Q096, Q097, and Q098 were selected because all three required multiple independently
supported claims and exposed a shared interpretation/evidence-composition boundary.
The first failure origin was query decomposition and retrieval intent formation, before
generation or validation. Generic changes now decompose paired/coordinated clauses,
normalize incident wording for retrieval, preserve the original user-facing question,
bind allowance descriptors and OT day types to values, and select the direct
leave-incident rights/time clauses.

Production `qwen2.5:3b` results: Q096 `PASS`, Q097 `PASS`, Q098 `PASS`; all returned
HTTP `201`, material registered citations, and no infra errors. The cluster is
**CLOSED**. Focused tests passed (`13` subclaim tests and a final `8`-test shared RAG
gate), Ruff check/format check passed, source compilation/import passed, and API
live/readiness is `200/200` with restart count `0` and OOM killed `false`.

No benchmark ID, expected answer, document ID, or source ordinal was added to
production logic. Persistent volumes were not changed. Compensation was not rerun;
focused shared-component safeguards for salary bands, conditional allowances, OT
day-type/rate binding, review timeline, and locale decimal ranges remained green.

Next checkpoint: run only the open benefit value/condition-binding cases
Q075/Q079/Q083/Q085/Q086/Q087. Exact-100 remains deferred until known semantic
clusters and safety gates are green.

## RAG-H5.2 Q059 / compensation closure checkpoint -- 2026-09-24

Q059 is closed. The current production failure originated before generation: the
query-matched salary-table row survived retrieval and structured rescue but ranked
third, while the production path retained only the top two hits for the prompt.
Generic compensation principles and an unrelated benefit amount therefore displaced
the answer-bearing row. Qwen cited the generic salary source, strict claim validation
returned `CONTRADICTED`, and the safe user-visible result was `NO_ANSWER`.

The generic fix prioritizes candidates that atomically bind the requested role to a
salary range before the per-query prompt cutoff. It also runs the narrowly gated
salary-band extractor before generic structured value extractors and preserves compound
currency units such as `triệu đồng`. No role, grade, amount, case ID, or source ordinal
is encoded in production logic. Citation inference and validator weakening were not
introduced.

Verification completed against production `qwen2.5:3b`, temperature `0`:

- Focused salary/structured/citation tests: `20 passed, 276 deselected`.
- Q059 post-fix: HTTP `201`, `ANSWERED`, authoritative salary-table chunk on page 4,
  same-row role/range binding, material citation, claim validation `SUPPORTED`.
- Salary-band gate Q056-Q060: `5/5 PASS`.
- Compensation gate Q056, Q057, Q058, Q059, Q060, Q063, Q064, Q067, Q068,
  Q071, Q072, Q073: `12/12 PASS`.
- Citation registry validity and material support: `100%`; hallucinations,
  permission leakage, and application timeouts: `0`.
- Ruff check and Ruff format check passed for all currently changed Python files;
  compileall passed.
- API was rebuilt/recreated without touching persistent volumes. Final live/readiness
  checks returned `200/200`, restart count `0`, OOM killed `false`, and the running
  service file hash matched the workspace source.

Artifacts: `artifacts/rag-h5-2-q059-production-contract-before-fix.json`,
`artifacts/rag-h5-2-q059-post-fix.json`,
`artifacts/rag-h5-2-salary-gate-post-q059.json`, and
`artifacts/rag-h5-2-compensation-gate-post-q059.json`.

RAG-H5.2 remains **IN PROGRESS** because broader release gates were not executed in
this checkpoint. Exact-100 was intentionally not run. TASK-035 remains blocked/not
started under the existing roadmap.

## CURRENT STATUS -- 2026-08-21

> This block supersedes older 2026-08-19 RAG handoffs. TASK-034.1.2 runtime RAG acceptance is complete for the agreed seven-case set. TASK-035 is still not started.

### Completed

- Restored the intended UAT leave-policy evidence through the normal ingestion/indexing pipeline instead of changing runtime RAG logic or inserting direct chunk answers.
- Verified active non-deleted indexed evidence for the 12 / 14 / 16 annual-leave distinctions before runtime UAT.
- Completed answer-bearing source-quality, subject/object-aware YES/NO validation, relation entailment, and citation repair work.
- Passed all seven runtime UAT cases in new chats against the local real LLM runtime.
- Re-ran focused RAG suites, full unit tests, Ruff lint, and Ruff format check with actual counts.

### Corpus action

Restored document `43cb2c93-52bc-44f6-8e03-1b1f075e1d89`, `Chính sách nghỉ của người lao động`, checksum `24178db420422e474326986672b6c15cc67373ee6adbe1489ba5e8addf95f4f4`, storage key `documents/2026/08/951776f4-88c3-4c98-8401-c8ce5edad268.pdf`, uploaded by `admin.uat@example.test`, `ORGANIZATION` scope.

The document was restored from soft delete by setting `is_deleted=false`, reset to `UPLOADED`, and processed by normal worker task `274fe326-9d28-421c-9c11-253ec7b74bc2`. Final ingestion result: `READY`, `page_count=6`, `chunk_count=12`, `total_tokens=6458`, embeddings `384` dimensions. Active corpus verification after processing: `12` active ready documents, `153` active chunks, and authoritative active leave clause chunk `4b341201-f0df-4102-b9f2-5ad7091781a6` on page `3`.

Provenance is clear enough for UAT restoration because the file was UAT-admin uploaded, organization scoped, HR-policy themed, and contained the exact authoritative annual-leave table. Remaining corpus limitation: it is generic/template-branded; no Nova-branded PDF with the 12 / 14 / 16 table was found, and the active Nova-branded leave policy only had the 12-day normal-work clause.

### Runtime UAT

| Case | Result |
| --- | --- |
| Own salary | PASS -- `Có`; salary policy pages 10-11; `SUPPORTED`. |
| EAP | PASS -- `Không`; benefits policy page 8; `SUPPORTED`. |
| NovaCare vs BHYT | PASS -- `Không`; benefits policy page 4; `SUPPORTED`. |
| Engineering Manager | PASS -- `N5`, `42 - 70 triệu đồng`; salary table page 4; `SUPPORTED`. |
| Head / Director | PASS -- `N6`, `65 - 110 triệu đồng`; salary table page 4; `SUPPORTED`. |
| Annual leave | PASS -- starts `Không`, distinguishes `12 / 14 / 16`, cites real active leave clause/table page 3, no sample-question citation, `SUPPORTED`. |
| CEO false premise | PASS -- starts `Không`, identifies `Nguyễn Anh Khoa`; organization source page 6; `SUPPORTED`. |

### Verification

```text
tests/unit/test_grounded_answer_service.py: 75 passed in 1.33s
focused RAG/citation suite: 132 passed in 1.56s
combined RAG/citation/validation/output suite: 157 passed in 1.71s
tests/unit: 1061 passed in 8.22s
ruff check on 21 touched Python files: All checks passed
ruff format --check on 21 touched Python files: 21 files already formatted
```

### Remaining technical debt

- Replace the restored generic/template leave policy with canonical Nova-branded content once available.
- Hydrate/cache the configured CrossEncoder reranker or formally accept alignment fallback for local UAT.
- Profile runtime UAT latency; observed wall-clock case times were about 94s-186s.
- Improve table evidence highlighting so annual leave captures the full 12 / 14 / 16 support span, not only a narrow value.
- Remove sample-question/test-question sections from production knowledge documents through corpus curation.
- Convert the manual seven-case runtime UAT runner into an automated acceptance artifact.

## CURRENT MANUAL STATUS — 2026-08-19

> This block is the latest project handoff and should be read before older status snapshots below.

### Current phase

Manual RAG Accuracy Hardening + UI-04B Exact Evidence / citation quality.

### Current task

Minimal Citation Selection is **IMPLEMENTED + UNIT VERIFIED; LIVE RUNTIME VERIFICATION PENDING** after Exact Evidence persistence/API work was verified.

Current checkpoint:

- Exact evidence extraction: implemented and focused tests passed (`15 passed` at completion checkpoint).
- `message_citations.evidence_text`: implemented and persisted.
- API/session history exposes optional `evidence_text`.
- Frontend exact-evidence rendering is visibly active in citation cards.
- Original source PDF/DOCX files remain unchanged.
- Minimal citation pruning: focused citation-mapping suite passed `17 passed in 0.19s`; one live new-message runtime check is still required before final completion.
- Document Viewer navigation to exact document/page/evidence is still pending.
- RAG answer-quality hardening is the next active work based on manual Vietnamese multi-document UAT.

### Mandatory runtime principle

Regression/UAT questions are not a runtime knowledge base. No hard-coded question-to-answer mappings are allowed. Answers must be generated from currently authorized retrieved document evidence.

### Accuracy findings requiring general fixes

Manual UAT showed recurring classes of errors:

- retrieval misses even when the source contains direct answers;
- wrong row selection in tables with neighboring percentages/conditions;
- contradictions such as `Có` vs `Không`;
- semantic intent confusion between related HR concepts;
- role/workflow confusion;
- redundant citations that support the same factual evidence.

The remediation path is capability-level:

```text
Query Understanding
-> Hybrid Retrieval
-> Reranking
-> Table/Row Discrimination
-> Minimal Evidence Selection
-> Claim/Evidence Validation
-> Grounded Answer
```

### Documentation policy during manual work

After each completed change, update:

- `TASKS.md`
- `PROJECT_STATUS.md`
- `CHANGELOG.md`

Also update the affected spec/design docs (`RAG_DESIGN.md`, `API_SPEC.md`, `DATABASE_DESIGN.md`, `TESTING_STRATEGY.md`, `FRONTEND_SPEC.md`) when their contracts/designs change.


## Current phase

UAT UX + LLM configuration fix

## Overall progress

```text
Documentation: Active for UAT fix only
Backend foundation: Completed
Database foundation: Completed
Authentication and RBAC: Completed
Administration APIs: Completed
Document management: Completed
Document processing pipeline: Completed
Semantic retrieval: Completed
Keyword retrieval: Completed
Hybrid retrieval: Completed
Chat data model: Completed
Chat session APIs: Completed
Grounded Chat: Completed
LLM provider: Completed
Grounded answer generation: Completed
Citation validation: Completed
Citation persistence: Completed
Permission revalidation: Completed
Feedback model/API: Completed
Feedback reporting: Completed
Audit log expansion: Completed
Web Search Integration: Completed
Backend Docker stack: Completed
CI pipeline: Completed
MVP hardening: Completed
Backend MVP: Completed
Frontend: Completed through TASK-028 live UI acceptance; UAT selector fix applied
Production deployment and observability: Completed in TASK-034
Final acceptance and release candidate: TASK-035 not started
```

## Completed

- TASK-001 through TASK-034 completed.
- TASK-023 completed the Docker full backend stack with PostgreSQL/pgvector, Redis, one-shot Alembic migration, FastAPI API, Celery worker, shared upload volume, shared model-cache volume, non-root application containers, and Python 3.12 runtime.
- TASK-024 completed a GitHub Actions CI pipeline for the backend with Python 3.12, pip caching, `pyproject.toml` dependency installation, PostgreSQL/pgvector and Redis service containers, Alembic verification, Ruff checks, pytest coverage across unit/API/integration/marker suites, security scanning, Docker build verification, Compose config validation, and artifact upload.
- TASK-025 completed Docker recovery, Docker runtime verification, database-backed verification, marker suites, end-to-end release smoke, persistence, failure/recovery, and final quality gates.
- TASK-026 completed Multi-LLM Provider Support and Docker runtime verification.
- TASK-027 completed backend SSE streaming chat with buffer-after-validation grounding, citation, persistence, cancellation, and safe-error tests.
- TASK-028 frontend implementation adds a React/TypeScript/Vite console in `frontend/` with authentication, role-aware shell, typed API integration, POST SSE chat, document workflows, admin screens, feedback, audit, system status, frontend tests, UI docs, and optional Docker frontend profile.
- TASK-028 live acceptance recovery verified the real Docker stack with PostgreSQL, Redis, API, worker, frontend, Alembic current/head `20260722_0009`, UAT seed idempotency, live Admin/Manager/Staff login, upload-to-READY, permissions grant/revoke, live SSE chat, citations, feedback, audit, responsive/accessibility smoke, mock E2E, live E2E, frontend quality gates, and backend regression suites.
- TASK-029 completed bounded same-session Conversation Memory with `ConversationContextBuilder`, message and token limits, retrieval-query augmentation, prompt-history formatting, non-streaming and streaming parity, no migration, and no prompt persistence.
- TASK-030 completed OCR and Image Understanding with OCR routing, Tesseract runtime support, extraction quality checks, image upload validation, and retrieval/citation compatibility.
- TASK-031 completed Web Search Integration with backend-only internal-only, hybrid, and web-only modes, provider registry/manager, mock/Bing/DuckDuckGo/Google Custom Search providers, web citation persistence, admin provider endpoints, security normalization, Docker runtime, migration, API, streaming, integration, regression, quality, and security verification.
- TASK-032 completed backend-only Admin Dashboard & System Monitoring with safe Admin-only health, provider, worker, queue, statistics, version, and system endpoints.
- TASK-033 completed backend-only Analytics & Reporting with Admin-only overview, chat, user, search, OCR, LLM, feedback, audit, and CSV/JSON export endpoints.
- TASK-034 completed backend-only Production Deployment & Observability with production Compose, reverse proxy, Prometheus/Grafana provisioning, safe metrics/logging, runtime validation, backup/restore helpers, and Docker runtime verification.
- UAT UX + LLM configuration fix completed the upload Department selector, permission User/Department selectors, safe validation errors, deterministic local UAT LLM coverage, Docker UAT config verification, live chat verification, streaming verification, and focused regressions.

## Current task

UAT FIX -- UX Selectors + LLM_NOT_CONFIGURED remediation is completed and verified locally.

This is not TASK-035. TASK-035 -- Final Acceptance Test & Release Candidate is not started. No backend Release Candidate version is marked.

Roadmap status: TASK-001 through TASK-034 completed for the backend roadmap. TASK-028.1 Localization is deferred. Frontend UI Foundation exists. TASK-035 is pending and not started.

## Phase 2 roadmap initialized

- TASK-026 -- Multi-LLM Provider Support: Completed.
- TASK-027 -- Streaming Chat with Server-Sent Events: Completed.
- TASK-028 -- Frontend UI Foundation & Test Console: Completed.
- TASK-029 -- Conversation Memory: Completed.
- TASK-030 -- OCR and Image Understanding: Completed.
- TASK-031 -- Web Search Integration: Completed.
- TASK-032 -- Admin Dashboard & System Monitoring: Completed.
- TASK-033 -- Analytics & Reporting: Completed.
- TASK-034 -- Production Deployment & Observability: Completed.
- TASK-035 -- Final Acceptance Test & Release Candidate: Not started.
- TASK-036 -- Enterprise Release v2.0: Pending.

## Current blockers

- None for the scoped UAT UX + LLM configuration fix.

## Files changed in latest task

UAT fix relevant files:

- `frontend/src/features/documents/DocumentUploadPage.tsx`
- `frontend/src/features/documents/DocumentUploadPage.test.tsx`
- `frontend/src/features/documents/DocumentPermissionsPage.tsx`
- `frontend/src/features/documents/DocumentPermissionsPage.test.tsx`
- `frontend/tests/e2e-live/fake-openai-provider.mjs`
- `tests/integration/test_docker_stack_config.py`
- `README.md`
- `SETUP.md`
- `ENVIRONMENT_VARIABLES.md`
- `TESTING_STRATEGY.md`
- `PROJECT_STATUS.md`
- `TASKS.md`
- `CHANGELOG.md`

## UAT UX + LLM configuration snapshot

- Document upload no longer exposes a raw Department ID input. `DEPARTMENT` scope loads `GET /api/v1/departments`, displays department names/codes, validates a required selection, and sends the selected `department.id`.
- Document permission grants no longer expose a raw Grantee ID input. `USER` loads `GET /api/v1/users`; `DEPARTMENT` loads `GET /api/v1/departments`; changing grantee type clears stale selections.
- Default `compose.yaml` keeps `LLM_ENABLED=false` and does not start a local LLM container.
- UAT mode uses `docker compose -f compose.yaml -f compose.uat.yaml up -d` and enables the local deterministic OpenAI-compatible provider at `http://uat-llm:18080/v1` with `LLM_MODEL=uat-deterministic-model`.
- UAT chat verification uses the local deterministic provider only; no real provider API key or external LLM call is required.
- UAT account lifecycle fix: `compose.uat.yaml` runs one-shot `uat-seed` before API/worker startup. The seed updates known UAT users in place, including password hash, full name, role, department, active flag, and lowercase email normalization, while preserving unrelated users.

## Known limitations

- TASK-035 is not started and the backend is not marked Release Candidate in this UAT fix.
- The default Docker stack is for local development and binds API, PostgreSQL, and Redis to `127.0.0.1` host ports.
- LLM is disabled by default. UAT LLM behavior requires `compose.uat.yaml`; host or production LLM providers require explicit operator configuration.
- Web search is disabled by default; external provider calls require explicit configuration and `WEB_SEARCH_ALLOW_EXTERNAL=true`.
- Feedback reason, Chat content, citation excerpts, chunk text, and selected fields are still stored plaintext in PostgreSQL.
- Frontend `npm audit --audit-level=high` reports a React Router RSC/action advisory for `react-router-dom@7.18.2`; TASK-028 uses SPA-only routing and does not enable RSC/actions. Reassess when a clean upstream release is available.
- No malware scanning, PII masking, automatic chat retention, audit retention, or feedback deletion workflow is implemented.
- Broker enqueue is not backed by a transactional outbox; broker failure can leave a committed Document in `UPLOADED` until manually enqueued.
- Worker crash can leave a Document in `PROCESSING` until recovery logic is added.
- Current local UAT data may include documents from earlier verification runs. The UAT fix did not delete documents, reset the database, or remove Docker volumes.
## TASK-031 verification snapshot

Final verification passed:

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
- Docker runtime verified PostgreSQL, Redis, API, worker, and migration service; migration exited 0.
- API `/health/live` and `/health/ready` passed.
- `alembic current`, `alembic heads`, and `alembic upgrade head` passed in the API container; current/head is `20260803_0010`.
- Runtime smoke verified default disabled/internal-only provider status, no-answer chat, SSE streaming, UAT internal citation, mock-provider `internal_only`, `web_only`, `hybrid`, no-internal-hit intent, and web citation source typing.

## TASK-032 verification snapshot

TASK-032 completed backend-only Admin Dashboard & System Monitoring:

- Added Admin-only `/api/v1/admin/system`, `/api/v1/admin/health`, `/api/v1/admin/providers`, `/api/v1/admin/workers`, `/api/v1/admin/statistics`, `/api/v1/admin/queues`, and `/api/v1/admin/version`.
- Added `AdminMonitoringService` with safe read-only health/status aggregation for API uptime, PostgreSQL, Redis, Celery worker, OCR, embedding configuration, LLM provider configuration, Web Search provider configuration, streaming registration, conversation memory configuration, queues, statistics, and version.
- Added safe schemas for admin health, providers, workers, queues, statistics, version, and system dashboard responses.
- Added unit and API integration tests for Admin RBAC, health subsystem coverage, provider safety, queue reporting, worker status, aggregate statistics, version, and secret/content non-disclosure.
- No frontend, React, Stitch, Localization, Chat API, Streaming behavior, Conversation Memory behavior, Citation behavior, OCR processing behavior, Web Search behavior, Celery architecture, or database schema migration was changed.
- Alembic source/current/head remained `20260803_0010`; no migration was created.

Verification completed:

- `python -m pytest tests/unit/test_admin_monitoring_service.py -v`: 4 passed.
- `python -m pytest tests/api/test_admin_monitoring.py -m integration -v`: 4 passed.
- `python -m pytest tests/api/test_admin_monitoring.py tests/api/test_web_search_admin.py tests/api/test_rbac_dependencies.py -m integration -v`: 10 passed, 11 deselected.
- `python -m pytest -q`: 1001 passed, 654 deselected.
- Docker test profile TASK-032 unit/API suites passed on Python 3.12.13.
- `python -m ruff check .`, `python -m ruff format --check .`, `python -m compileall app tests`, and `python .github/scripts/security_scan.py` passed.
- `alembic heads`, `alembic current`, and `alembic upgrade head` passed with `20260803_0010`.
- `docker version`, `docker info`, `docker compose config`, `docker compose build`, `docker compose up -d`, and `docker compose ps` passed.
- Docker runtime verified API health, worker health, PostgreSQL health, Redis health, migration service exited 0, pgvector extension, Tesseract OCR binary, Celery worker ping, and live Admin monitoring endpoints.

Note: broad all-file `tests/api -m integration` commands were attempted but timed out and are not counted; focused TASK-032/RBAC/provider integration and default backend regression passed.
## TASK-033 verification snapshot

TASK-033 completed backend-only Analytics & Reporting:

- Added Admin-only `/api/v1/admin/analytics/overview`, `/api/v1/admin/analytics/chat`, `/api/v1/admin/analytics/users`, `/api/v1/admin/analytics/search`, `/api/v1/admin/analytics/ocr`, `/api/v1/admin/analytics/llm`, `/api/v1/admin/analytics/feedback`, `/api/v1/admin/analytics/audit`, and `/api/v1/admin/reports/export`.
- Added `AdminAnalyticsService` with read-only PostgreSQL aggregates for chat, users, citation-inferred search, image-document OCR status, LLM token/latency/failure metrics, feedback ratings, audit categories, and overview summaries.
- Added safe analytics schemas and CSV/JSON export helpers. PDF export returns `422 VALIDATION_ERROR` because no backend PDF export infrastructure exists.
- Added unit and API integration tests for filters, RBAC, aggregate correctness, security non-disclosure, export behavior, regression coverage, and performance smoke.
- No frontend, React, charts, Localization, Chat API, Streaming behavior, Conversation Memory behavior, Citation behavior, OCR processing behavior, Web Search behavior, Celery architecture, or database schema migration was changed.
- Alembic source/current/head remained `20260803_0010`; no migration was created.

Verification completed:

- `python -m pytest tests/unit/test_admin_analytics_service.py -q`: 5 passed.
- `python -m pytest tests/api/test_admin_analytics.py -m integration -q`: 6 passed.
- `python -m pytest tests/api/test_admin_analytics.py tests/api/test_admin_monitoring.py tests/api/test_web_search_admin.py tests/api/test_rbac_dependencies.py -m integration -q`: 16 passed, 11 deselected.
- `python -m pytest -q`: 1006 passed, 660 deselected.
- `python -m ruff check .`, `python -m ruff format --check .`, `python -m compileall app tests`, and `python .github/scripts/security_scan.py` passed.
- `python -m alembic heads`, `python -m alembic current`, and `python -m alembic upgrade head` passed with `20260803_0010`.
- `docker compose config`, `docker compose build`, `docker compose up -d`, and `docker compose ps` passed.
- Docker runtime verified API health, PostgreSQL health, Redis health, migration service exit 0, Celery worker ping, container Alembic heads/current/upgrade, and live Admin analytics route RBAC (`401 ACCESS_TOKEN_INVALID` without bearer token).

Known data limitations: retrieval duration, per-message streaming usage, OCR duration, exact scanned-PDF OCR page attribution, and historical per-message LLM provider/model attribution are not persisted and are reported as unavailable or partially inferred.
## TASK-034 verification snapshot

TASK-034 completed backend-only Production Deployment & Observability:

- Added standalone production Compose with PostgreSQL, Redis, one-shot migration, API, worker, reverse proxy, volume initialization, restart policies, healthchecks, CPU/RAM/PID limits, log-size limits, and Docker secret-file compatibility.
- Added Nginx reverse proxy config for forward headers, request/upload limits, SSE compatibility, security headers, HTTPS readiness without committed certificates, and external `/metrics` blocking.
- Added request ID context, traceparent capture hooks, structured content-free request logging, in-process HTTP metrics, and Prometheus runtime metrics for API, worker, Redis, PostgreSQL, OCR, embedding, LLM, Web Search, Streaming, Conversation, queues, version, and uptime.
- Added Prometheus scrape config and Grafana provisioning/dashboard files.
- Added PostgreSQL and uploads backup/restore helpers with verification and guarded restore behavior.
- No frontend/UI/React/Stitch/Localization/Chat/RAG/Citation/Conversation/Streaming/OCR/Web Search behavior was changed.
- No database migration was created; Alembic source/current/head remains `20260803_0010`.

Verification completed:

- `python -m pytest tests/unit/test_admin_monitoring_service.py tests/unit/test_observability_metrics.py tests/unit/test_runtime_validation.py tests/api/test_observability.py tests/integration/test_production_deployment_config.py -q`: 21 passed, 2 deselected.
- `python -m pytest tests/unit -k "ocr or image or document_processing or extractor" -q`: 91 passed, 843 deselected.
- `python -m pytest -q`: 1023 passed, 662 deselected.
- `python -m pytest -m "integration or not integration" tests/api/test_observability.py tests/api/test_admin_monitoring.py tests/api/test_admin_analytics.py tests/api/test_rbac_dependencies.py tests/api/test_chat_streaming.py tests/integration/test_production_deployment_config.py tests/integration/test_docker_stack_config.py -q`: 55 passed.
- `python -m ruff check .`, `python -m ruff format --check .`, `python -m compileall app tests .github\scripts`, `python .github\scripts\security_scan.py`, `python -m pip check`, and `python -m pip_audit` passed.
- `python -m alembic heads`, `python -m alembic current`, and `python -m alembic upgrade head` passed with `20260803_0010`.
- `docker compose config`, `docker compose build`, `docker compose up -d`, and `docker compose ps` passed for the development stack.
- `docker compose --env-file <production env> -f compose.prod.yaml config`, `build`, `up -d`, and `ps` passed for the production stack.
- Production runtime verified API, worker, Redis, PostgreSQL, migration, and reverse proxy health; API `/health/ready` returned ready through Nginx; worker Celery ping returned `pong`; API container Alembic current remained `20260803_0010`; final image contains `Pillow 12.3.0`.
- Internal `/metrics` returned safe Prometheus text and did not contain the sensitive `context` marker; production reverse proxy returned `404` for external `/metrics`.
- Backup/restore verification created and validated a PostgreSQL dump, restored it into an isolated check database, created and validated an uploads archive, restored it into an isolated check volume, and confirmed restore guardrails refuse production overwrite without explicit switches.
- Failure recovery verified API restart, worker restart, Redis unavailable/readiness degradation/recovery, PostgreSQL unavailable/readiness degradation/recovery, and safe degraded responses without secrets.

Known TASK-034 limitations: real TLS certificates, cloud secret manager integration, SIEM/log shipping, alert rules, distributed tracing backend, Kubernetes, Terraform, cloud resources, CD automation, WAF, malware scanning, automatic retention deletion, and cloud backup are not included. In-process HTTP metrics reset on API restart.

## TASK-034.1 status snapshot

TASK-034.1 -- Real / Local LLM Strict Grounded Runtime Acceptance is current and in progress. TASK-034.2 is not started. TASK-035 is not started.

Completed in the repository for TASK-034.1:

- Audited LLM provider architecture, grounded answer service, citation validation, retrieval, web search, streaming, frontend chat integration, Compose, and environment documentation.
- Strengthened the grounded system prompt for strict evidence-only behavior, preservation of numbers/dates/names/conditions/exceptions, conflict handling, and no unsupported inference.
- Added a runtime invariant that `ANSWERED` results must include validated citations.
- Added focused unit coverage for strict prompt text and answered-without-citations rejection.
- Added disabled-by-default `real_llm_acceptance` report validator.
- Created local ignored synthetic acceptance PDFs and a report template under `artifacts/task-034-1/`.
- TASK-034.1 local Ollama streaming timeout fix verified `qwen3:4b` through buffer-after-validation SSE for Nova Digital CEO, CTO, and NovaAssist questions twice each with no `STREAM_TIMEOUT`.

Current remaining completion requirements:

- Full strict real-LLM matrix must be rerun and recorded in the manual acceptance report.
- Manual claim-level support remains required for every factual claim; automated claim-level entailment is deferred.
- Permission, failure, no-answer, and cross-document acceptance cases must remain green after the local streaming timeout fix.

TASK-034.1 cannot be marked completed until real/local or explicitly configured external provider acceptance passes against the new unseen document set with manual claim verification.


### RAG-H2.1 checkpoint — 2026-08-19

- Post-reranker ordering bug fixed: reranked hits are now preserved before prompt-ranked supplemental hits.
- Regression coverage added.
- Focused verification passed: `61`, `27`, and combined `147` tests.
- Runtime cross-encoder is currently unavailable and falls back to `HeuristicRetrievalReranker`.
- `RAG_DIAGNOSTICS_ENABLED` is not present in the API container; `Settings().rag_diagnostics_enabled` remains `False`.
- Runtime H2 acceptance is pending after diagnostics injection and real query verification.


### Runtime recovery checkpoint — 2026-08-19

- `LLM_GENERATION_FAILED` incident resolved.
- Ollama/provider path verified healthy; 8K model alias runs with context 8192.
- Actual backend root cause was `NameError` from a partially applied `question=grounding_question` claim-validation call inside `_draft_from_generation()`.
- Restored current claim-validator call contract.
- Tests passed: `61` focused grounded-answer tests and `147` combined RAG/retrieval tests.
- Live `Head` salary query now fails as NO_ANSWER rather than generation failure; accuracy investigation continues.
- `RAG_DIAGNOSTICS_ENABLED=True`, but INFO diagnostic events are not appearing in `docker compose logs`; logging visibility investigation is next.

### RAG accuracy checkpoint — salary amount PASS

Salary-band runtime probes are now passing:
- Head / Director: 65 - 110 triệu đồng.
- Engineering Manager / N5: 42 - 70 triệu đồng/tháng.

Regression verification:
- grounded-answer unit suite: 63 passed.
- combined focused RAG/retrieval suite: 149 passed.

Current open issue:
`Nhân viên có được nói về mức lương của chính mình không?` still returns NO_ANSWER. Diagnostics show correct YES_NO retrieval and three `SUPPORTED` claim validations, followed each time by `reason=yes_no_missing_leading_polarity`. This is a presentation/quality-gate failure, not a retrieval miss.

Citation UX decision pending implementation: evidence highlighting should represent the source passage(s) that materially support the answer/inference.
