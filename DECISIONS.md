# Architecture Decisions

This file lists accepted project-level decisions. Detailed records may be added under `adr/`.

## DEC-001 — Backend framework

Use FastAPI for the Python backend.

## DEC-002 — Primary database

Use PostgreSQL with pgvector.

## DEC-003 — Async document processing

Use Celery with Redis for background processing.

## DEC-004 — MVP document type

Support text-based PDF first. OCR and other formats come later.

## DEC-005 — Authorization model

Use role plus document access scope and optional direct grants.

## DEC-006 — RAG safety

Permission filtering occurs before context is sent to the LLM. Citations are validated by backend.

## DEC-007 — Provider abstraction

Embedding, LLM and storage providers must be replaceable through interfaces.

## DEC-008 — Held-out v1 is used for diagnosis

Since the official score (2026-11-05, `docs/eval/runs/heldout-v1-f3cdbf3/score.md`), held-out v1 is used for diagnosis and is no longer a test set. A new held-out v2 is required before release. Dev stays Q001-Q100.

## DEC-009 — Reranker deferred; RAM limits for eval

Stay on the lexical fallback for now. PROMPT 6 comes after the fixes to the deterministic route, the alignment filter and the validator. The 1000 MB Available limit applies only when loading or measuring a model alone, with Ollama not loaded. During eval runs the held-out validity rules apply: no INFRA_ERROR, no Ollama restart, no item above 120 s.

## DEC-010 — Rule for choosing RAG_DETERMINISTIC_ROUTE_MODE

Written before any measurement of `legacy`, `strict` or `off` (FIX 1, 2026-11-05).

The route is `_structured_condition_value_answer`. The other deterministic branches are not part of this choice.

Compare each mode with `legacy`, on the RBAC dev set:

1. `false_answer` must not increase.
2. The number of correct answers must increase. A correct answer is a control that passes `control_passed` (right status, right document cited, fact present).

Then:

3. Q001-Q100 only detects regressions and never picks a mode. A regression beyond the guard's tolerance of 1 question, a change of `false_answer_rate` beyond it, or any permission leak blocks the default change under `eaka-rag-change-guard`, and the owner is told.
4. Held-out v1 runs once at the end, as a diagnostic, and does not influence the choice or any further change.

**Addition by the owner, written before measuring `strict` or `off`.** The branch `_structured_condition_value_answer` answers 0 of the dev questions, so dev cannot show its value. A branch not used on dev but with evidence of harm (held-out v1: 6/6 FAIL) takes `off`, provided UAT and RBAC show no regression. This addition replaces rule 2 for this branch: `off` does not need more correct answers than `legacy`. A regression means more than the guard's tolerance of 1 question on UAT, more false answers or fewer correct answers on RBAC, or any permission leak.

If both `strict` and `off` pass, take the one with more correct answers, then fewer false answers, then `strict` because it keeps the route. (The owner set rules 1 to 4; this tie-break was added by the implementer before measuring.) If neither passes, the default stays `legacy`.

**Second addition by the owner, written before measuring `strict` or `off`.** It is based on the branch breakdown of `legacy` (`condition_value`: 2 correct, 13 wrong on RBAC plus held-out v1), not on any `strict` or `off` result. Reason: the old rule 2 stood level with rule 1, against the priority that a wrong answer is worse than a refusal.

This replaces every comparison above, including the first addition and the tie-break:

- Required: `permission_leak_count = 0` and no regression on Q001-Q100 (tolerance of 1 question under `eaka-rag-change-guard`).
- Among the modes that meet both, compare in order: (a) lowest `false_answer` on RBAC, then (b) most correct answers on RBAC.
- Modes still equal after (b) are not decided by this rule. The owner decides.

**Result (2026-11-06): `strict` is the default.** `legacy` stays available through `RAG_DETERMINISTIC_ROUTE_MODE` for rollback. Scores: `docs/eval/runs/fix1-route-mode/score.md`.

| Mode | `permission_leak_count` | Q001-Q100 proxy match | RBAC false answers | RBAC correct answers |
|---|---:|---:|---:|---:|
| `legacy` | 0 | 99/100 | 5/18 | 4/18 |
| `strict` | 0 | 99/100 | 0/18 | 5/18 |
| `off` | 0 | 99/100 | 1/18 | 3/18 |

All three modes meet both requirements, and `strict` has the fewest false answers on RBAC, so (a) decides. (b) points the same way. Correction (2026-11-06): RBD-03 also answered falsely under `strict` in the FIX 2 trace, so read its count as 0 to 1. The choice stands, because a tie on (a) goes to (b). The `off` UAT run was interrupted after Q092 and resumed from Q093, which the owner accepted; its metadata records this.

## DEC-011 — Baseline and candidate run in one batch; rule for the FIX 2 defaults

Written before measuring groups 1 + 2 together (2026-11-06).

**Batch rule, for every flag measurement from now on.** A baseline and a candidate are compared only when they ran in the same batch: same image, same session, Ollama not restarted, the API recreated only to switch flags, runs interleaved (baseline, candidate, baseline, candidate). A baseline from another batch does not count. Reason: UAT runs in one session were identical on all 100 questions, while runs on different days matched on 90 (`docs/eval/runs/fix2-results.md`).

**Rule for turning on groups 1 + 2** (`RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED=false` with `RAG_ANSWER_UNIT_GUARD_ENABLED=true`), 2 runs per side on `answer_relevance_dev_v1`, RBAC dev and UAT. Only changes seen in both runs count (`scripts/eval/compare_flag_runs.py`).

- Required: no permission leak, in the RBAC API runs and in the retrieval check, and no regression on Q001-Q100 (tolerance of 1 question under `eaka-rag-change-guard`).
- If both are met, compare in order: (a) fewer false answers, then (b) more correct answers, each as the sum over `answer_relevance_dev_v1` and RBAC dev.
- The defaults change only if the combination wins on (a), or ties on (a) and wins on (b). Otherwise they stay and the owner is told. The flags stay available for rollback.
- A case that gets worse on either set is reported by id, even when the sum improves.

`RAG_RESELECT_REQUIRES_STRONG_SUPPORT_ENABLED` is not part of this choice and stays off.

**Result (2026-11-07): groups 1 + 2 are the default.** `RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED=false` and `RAG_ANSWER_UNIT_GUARD_ENABLED=true`; both flags stay available for rollback. Scores: `docs/eval/runs/fix2a-defaults.md`.

| Side | Leak (API + retrieval) | Q001-Q100 proxy match | False answers (relevance + RBAC) | Correct answers (relevance + RBAC) |
|---|---:|---:|---:|---:|
| Baseline | 0 | 99/100 | 8 + 1 = 9 | 13 + 22 = 35 |
| Groups 1 + 2 | 0 | 99/100 | 4 + 1 = 5 | 18 + 22 = 40 |

Both requirements are met and (a) decides. No case got worse on either set.

## DEC-012 — Held-out v2 rules

Set by the owner on 2026-11-07, for batch 1 (`docs/eval/heldout-v2-questions.yaml`, 20 questions from team members, kept word for word, frozen by hash and lock before any other work).

- The system does not run on this set until the owner says so. That covers the API, the trace tools and the eval runners. Comparing question text and embedding similarity to other question sets is allowed.
- This set does not inform any fix: no change to code, thresholds, cues, prompts or dev sets may be based on its questions or gold.
- Gold comes only from the source PDFs of `uat/corpus-v2/manifest.json`, and every excerpt is checked against its PDF page. A compound question has one required point per asked point. A false premise must be corrected in the gold.
- Gold is frozen only after the owner approves `docs/eval/heldout-v2-review.md`. Any edit after that needs a new version and a new lock.
- `scripts/eval/question_fingerprints.json` includes these questions, so `check_no_question_leak.py` blocks them in `app/`.

Known limit: the implementer wrote this gold and also works on fixes in the same session. The fixes approved next (REL-103, REL-303, REL-402) were set by the owner from the relevance dev traces before this set existed.

## DEC-013 — Choose per set, not on a sum

Set by the owner on 2026-11-08, written before the next measurement. Replaces the sum rule of DEC-011; the batch rule of DEC-011 stays.

- Required: no permission leak, in the RBAC API runs and in the retrieval check; no regression on Q001-Q100 (tolerance of 1 question under `eaka-rag-change-guard`); and **false answers do not increase on any single set** (`answer_relevance_dev_v1`, RBAC dev).
- Then compare set by set, in order: (a) fewer false answers, then (b) more correct answers. A candidate wins only if, on every set, it is not worse under that order, and on at least one set it is better.
- Only changes seen in both runs count, and every case that gets worse is reported by id.

Note on the RBAC score: RBD-04 and RBD-05 are correct at baseline only because, without diacritics, "giám" (in "Phó giám đốc") matches the outcome cue for "giảm", so the condition route answers them. A fix that removes that match can lose these two controls without being worse in substance (`docs/eval/runs/fix2b-cues.md`).

## DEC-014 — Ollama version and backend are part of a run

Set by the owner on 2026-11-08, after `docs/eval/runs/nondeterminism.md` found that results change when Ollama changes GPU backend, not when it restarts.

- **Baselines before 2026-11-06 18:26 ran on Vulkan and are not comparable with later runs.** That covers FIX 1, FIX 2 except its second UAT baseline run, and held-out v1 `f3cdbf3`. Later runs use CUDA.
- Pinned for local measurements: Ollama **0.40.15**, backend **CUDA** (GTX 1650, driver 13.3). Auto-update of the Windows app is off (`auto_update_enabled = 0` in `%LOCALAPPDATA%\Ollama\db.sqlite`, the "Auto update" switch in the app settings) while measurements run.
- Every eval runner refuses to start when the Ollama version or backend differs from the expected one (`scripts/eval/ollama_check.py`, called from `reranker_check.guard`). The defaults are the pinned values above; `EVAL_OLLAMA_EXPECTED_VERSION` and `EVAL_OLLAMA_EXPECTED_BACKEND` override them for another host (CI runs on CPU).
- Every run records `ollama_version`, `ollama_backend` and `ollama_auto_update` at the start and the version and backend at the end. A change during the run invalidates it.
- Changing the pinned version or backend is a new baseline: re-run the baseline in the same batch as the candidate (DEC-011) before comparing anything.

## DEC-016 — Temporary: CI replaces local verification and measurement

Set by the owner on 2026-11-08, because the local host stays below the 1000 MB start gate. Temporary; it ends when the repository moves out of OneDrive and local runs are possible again. **Verification part ended by DEC-018 (2026-11-09); measurement stays on Actions.**

- **Verification:** a branch is pushed and the 4 GitHub CI checks replace `eaka-verify` before review. No PR is merged until all 4 checks are green.
- **Measurement:** every batch runs on GitHub Actions (`eval.yml`, `workflow_dispatch`) through `scripts/eval/ci_batch.sh`. The baseline and every candidate configuration run in the same job, interleaved (run 1 of each, then run 2), on one image and one Ollama (0.40.15, CPU). DEC-011 and DEC-013 apply unchanged.
- **Metadata:** each batch records the Ollama version and backend (`batch.json`), and every runner records them per run (DEC-014).
- **No comparison with local runs:** CPU and CUDA runs are not comparable. A decision uses only runs from one Actions job.

## DEC-018 — Local eaka-verify is back before every push

Set by the owner on 2026-11-09, after the repository moved to `C:\dev\eaka`. Ends the verification part of DEC-016; its measurement part stays, now under DEC-017 (embedding fine-tune, PR #14).

- **Rule restored: eaka-verify green locally, then push.** The image is built from `git archive` of the commit, the lanes of `ci.yml` run in it against the throwaway stack of `scripts/test/compose.integration.yaml`, and the 4 GitHub CI checks stay required before a merge.
- **Evidence (2026-11-09, `315efd6`):** unit 1698 passed, api 51 + 245, integration 404, llm-provider 3; 0 failed, 0 regressed against `6a2c72f`. Available RAM was 1100-1380 MB at the start, 296 MB at the lowest during the run (Docker VM peak 1816 MB), with no out-of-memory error; the whole run took about 5.5 minutes.
- **The 1000 MB Available gate applies at stack start.** Below it, wait; if it stays below, verify on CI as under DEC-016 and say so in the report.
- **Measurement stays on GitHub Actions (CPU)** for end-to-end, flag and model comparisons (DEC-016, DEC-017). Local and Actions numbers are never compared.

## DEC-019 — CI replaces local eaka-verify when the RAM gate stays closed

Set by the owner on 2026-11-09. Amends DEC-018.

- **Fallback:** if Available RAM stays below the 1000 MB gate for 15 minutes, the branch may be pushed and the 4 GitHub CI checks stand in for local eaka-verify.
- **No merge without the 4 checks green**, as under DEC-016 and DEC-018.
- **The PR says so:** a PR verified this way states "verified by CI (DEC-019), local eaka-verify not run" and gives the RAM readings that kept the gate closed.
- Local eaka-verify stays the default whenever the gate opens.

## DEC-020 — PROMPT 6 findings; what stays as it is until the owner decides

Recorded on 2026-11-12 from the ablation batches on GitHub Actions (`docs/design/pipeline-loss-fix-plan.md`). This entry fixes what the measurements settle; the owner's choices are in DEC-021.

- **F (`RAG_NUMBER_NORMALIZATION_ENABLED`) does not meet DEC-013:** 0 cases changed on all 5 dev sets. The flag stays off; its code is merged flag-off (DEC-021) so the completeness checks can reuse the number normalization.
- **No default changes from the ablations.** Removing the low-alignment document filter, widening `group_hits[:2]` to 5, or passing whole chunks instead of query-focused excerpts each regress UAT (−2, −6, −8) and help no set on balance. They are not to be shipped as fixes with `qwen2.5:3b`.
- **A real cross-encoder changes no answer** (bge-reranker-v2-m3 and mMiniLMv2-L12, `reranker_mode=cross_encoder` verified) because prompt ranking puts the lexical alignment order first. Earlier `lexical_fallback` measurements therefore stand. bge adds about 100 s per UAT question on a CPU runner.
- **Oracle context (gold chunks straight to the prompt) barely improves any dev set.** The loss is after the context: the 3B model, the validator, and the retry forced by the completeness checks. Retrieval and embeddings are not the bottleneck on dev, so the embedding fine-tune is not required before held-out v2.
- **Diagnostic tooling** (`scripts/diagnostics/ablation_patches.py`, `EVAL_ABLATION`) lives on branch `feat/prompt6-ablation`; it patches the eval API process only and is not part of `app/`.

## DEC-021 — Owner decisions after PROMPT 6

Set by the owner on 2026-11-12.

- **Two-part questions get a partial answer.** The validated parts are answered; each other part gets a fixed server-side sentence saying it **could not be verified** from the documents the user may access ("chưa xác minh được…"). The wording "the documents do not mention" is not used: on the diagnostic traces the documents did state those parts. Nothing is made up for a missing part. A dev set of half-answerable two-part questions (overlap check, fingerprints, frozen) comes before any code for this.
- **Order of work:** (i) the retry after the completeness checks, (ii) a responsiveness check calibrated on UAT, (iii) a fallback for query-focused excerpts, (iv) two-part questions. The low-alignment filter (A) and `group_hits[:2]` (B) are left as they are.
- **F is merged flag-off;** its number normalization is reused in the completeness checks.
- **No cross-encoder for now,** on Actions or in production. The docs say that prompt ranking puts the lexical alignment order before the cross-encoder score, so the reranker does not affect results today.
- **No embedding fine-tune before held-out v2.** PR #14 stays open.

## DEC-022 — Held-out v2 was run once by hand outside DEC-012

Recorded on 2026-11-12 at the owner's instruction.

- On 2026-11-11 the owner ran the 20 held-out v2 questions by hand on the system, outside the procedure of DEC-012.
- **The record of that run is not in the repository** and is not used to design any fix. The implementer (Claude Code) does not read it and does not ask for it.
- Only three general display defects were taken from that run, and nothing else: the fixed no-answer sentence is written without Vietnamese diacritics; answer templates print unaccented Vietnamese (units such as "trieu/thang"); an answer can repeat one sentence twice.
- **Any report of held-out v2 results must state this event.**

## DEC-023 — Wording-only fixes may ship with their flag on

Recorded on 2026-11-14 at the owner's instruction, after D2 (PR #23).

- **Exception to the change guard's "a new flag keeps the old behaviour by default":** a fix that changes only the wording of answers may be on by default when one batch on the 5 dev sets (UAT, RBAC, relevance, FR v1, FR v2; 2 runs, same job as the baseline) shows no change of status and no change of cited documents for any question.
- **The flag stays** so a later batch can run the old wording as its baseline.
- First use: `RAG_RESTORE_SOURCE_DIACRITICS_ENABLED` and `RAG_DEDUPE_CLAIM_ANSWERS_ENABLED`.
- Any change that can alter status, citations or which facts an answer states still follows the guard and DEC-013.

## DEC-024 — Phase 2 model: keep qwen2.5:3b

Recorded on 2026-11-14 at the owner's instruction. Full record: `adr/0003-phase-2-llm-model.md`.

- qwen2.5:7b was measured against 3B on 6 dev sets, with gold context and with real retrieval, on CPU. It removes some false answers (5 of 6 sets with real retrieval, one more on relevance) but adds almost no correct answers, at 1.9-2.8x the latency and 11-13 GB peak RAM on a 16 GB runner.
- **Keep qwen2.5:3b. Revisit when a GPU with at least 8 GB VRAM is available,** with the same 6 sets in one batch.
- Limit recorded: the responsiveness threshold t = 0.81 was calibrated on 18 LLM-route UAT answers with 3B; a model change needs a new calibration.

## DEC-025 — No cross-encoder in the pipeline (ADR 0004 option b)

Set by the owner on 2026-11-15.

- `RERANKER_PROVIDER` defaults to `heuristic`: candidates are ranked by lexical alignment, which is what every measurement used (`reranker_mode=lexical_fallback`). The lexical ranking itself is not changed.
- The `sentence_transformers` cross-encoder stays in the code behind `RERANKER_PROVIDER` for option (a) of ADR 0004, once a GPU is available. The eval workflow no longer downloads or mounts cross-encoder models.
- Accepted only if one batch on the 6 dev sets (same job, 2 runs) changes no answer; a stable change stops the merge.

## DEC-026 — New selection rule; UAT is monitored, not a gate

Set by the owner on 2026-11-15, before the simple answer mode is coded.

- **UAT Q001-Q100 is no longer a hard gate.** It overfits the deterministic route (75-76 of 100 answers are server-built, `docs/design/pipeline-loss-fix-plan.md` section 7). UAT is still run and reported for monitoring, split by route (`by_route`).
- **Since DEC-041 (2026-11-20), UAT is a regression suite only:** it is run to watch for changes, and is not a criterion for choosing a configuration, not even as a tie-break.
- **Selection rule for a configuration, in this order:**
  1. permission leaks = 0 on every set;
  2. the **total** of false answers (answered when it must refuse, plus a wrong value) summed over the dev sets does not increase;
  3. then prefer fewer false refusals on `natural_dev_v1` (once it exists), then on the other dev sets.
- Supersedes the per-set "not worse anywhere" comparison of DEC-013 for decisions from now on. Same-job baselines, 2 runs and rules written before measuring (DEC-011) still apply.
- **`natural_dev_v1` and held-out v3** are collected by the owner from the team. Intake follows the held-out v2 procedure (`docs/design/natural-dev-heldout-v3-intake.md`): freeze with a lock, fingerprints, overlap check, gold written from the PDFs only and approved by the owner. `natural_dev_v1` may be used for design; held-out v3 may not (as DEC-012).
- Recorded reason: on new questions the false-refusal rate is about 53%, caused by the stack of hand-written checks; only this overall conclusion is used, never held-out v1/v2 items, for design.

## DEC-027 — Variation between runners: decisions need two separate jobs

Set by the owner on 2026-11-16, before s4 and s5 are measured.

- Two runs inside one Actions job are identical (same runner, same Ollama), so they do not measure the variation between runners. On s1-s3 the same configuration differed on 10-14 UAT questions between two jobs, and legacy on 2 (`docs/design/simple-answer-mode.md`, "Results of s1-s3").
- **A default-flip decision rests on at least 2 separate jobs, each with its own `legacy`** (1 run per configuration per job is enough).
- **A difference smaller than the variation between the jobs counts as a tie.** Applied per count (false refusals, false answers + wrong, ...): the difference between two configurations is taken in each job; it counts only when it has the same sign in both jobs and its smaller size is larger than the largest change of either configuration between the two jobs on that count.
- DEC-011/016 (baseline in the same job) and DEC-026 (selection order) still apply inside each job.
- Recorded with it, at the owner's instruction: s5 uses a cross-encoder (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`) as a per-claim relevance check behind its flag, for measurement. DEC-025 (no cross-encoder reranker) is unchanged; the eval workflow downloads that model only for a configuration that turns the check on.
- **Observed variation between jobs (recorded 2026-11-27, DEC-042):**
  - the same image and the `base` configuration gave 69, 71 and 68 right answers on UAT, in the PR #59 jobs and confirmation rounds 1 and 2;
  - the items whose category changed: Q028, Q029, Q033, Q036, Q046, Q048, Q063;
  - so a UAT difference of 2-3 items between configurations is within that variation.

## DEC-028 — Model comparison: candidates and rule, fixed before measuring

Set by the owner on 2026-11-17, after s3 did not win on `natural_dev_v1`. Hypothesis: the 3B model is the main bottleneck (with oracle context it is still wrong on about 44% of UAT; the wrong-subject answers of s3 on ND-002/003/011/014/019 are reading errors; some answers mix in another language).

**Eligibility** (all must hold): (1) in the Ollama library and runs on the pinned Ollama 0.40.15; (2) at most 8B parameters; (3) a licence that allows commercial use without a user-count threshold (Apache 2.0 or MIT); (4) the developer's model card names Vietnamese, or a language list known to include it; (5) the Q4 download is at most about 5.5 GB, so it fits next to the eval stack (6-7 GB peak) on the 15.7 GB runner; (6) a chat model that answers without a thinking block under the app's `reasoning_effort=none`. Ranking among the eligible: explicit Vietnamese training first, then the newest generation, then the smaller model (CPU latency).

**Models measured** (all Q4_K_M, used with `num_ctx` 8192 as before):

| Model | Why | Parameters | Download | Native context | Licence |
|---|---|---|---|---|---|
| `qwen2.5:3b` | baseline (ADR 0003) | 3.1B | 1.9 GB | 32K | **Qwen Research: non-commercial only**; commercial use needs a licence from Alibaba Cloud (LICENSE §2) |
| `qwen2.5:7b` | the owner's addition; same family, measured before in ADR 0003 | 7.6B | 4.7 GB | 32K | Apache 2.0 |
| `sailor2:8b` (= `8b-chat-q4_K_M`) | explicit Vietnamese: Qwen2.5-7B continued on 500B tokens of 15 South-East Asian languages, chat-tuned | 8B (9B on its card) | 5.2 GB | 32K | Apache 2.0 |
| `qwen3.5:4b` | newest generation (201 languages; Qwen3 lists Vietnamese among its 119), smallest candidate; vision encoder unused | 4.2B | 3.4 GB | 256K | Apache 2.0 |

Checked locally before measuring: with the app's payload `qwen3.5:4b` answers directly (no reasoning field).

**Not eligible:** `gemma4:e4b` (Apache 2.0, 140+ languages, but a 6.6-9.5 GB download with its audio and vision encoders: rule 5); `qwen3.5:9b`, `gemma4:12b` (rule 2); `granite4.x`, `ministral-3`, `phi4-mini` (their language lists have no Vietnamese: rule 4); `aya-expanse:8b` (CC-BY-NC: rule 3); `llama3.1:8b` (licence with a user threshold, and Vietnamese is not among its supported languages: rules 3, 4); `qwen3:8b` (same family as `qwen3.5`, older generation; ranking).

**Measurement:**

- Sets: `natural_dev_v1` and the 5 dev sets (RBAC, relevance, false refusal v1 and v2, compound). **UAT is not run.**
- Configurations: {`legacy`, `s3`} × {3B, 7B, `qwen3.5:4b`, `sailor2:8b`} (`EVAL_LLM_MODEL`). So that a job stays under the 340-minute limit and the runner disk, each set and round has two jobs, each with its own `legacy` + 3B and `s3` + 3B: job A adds 7B and `qwen3.5:4b`, job B adds `sailor2:8b`. Two rounds (a, b) on separate jobs, 1 run per configuration (DEC-027).
- Every configuration in these jobs runs with an LLM timeout of 600 s per call (`eval.yml` `llm_timeout`; the runners wait 4 × that), so that a slower model is judged on its answers, not cut off; latency is reported separately. Ollama keeps one model in memory (`OLLAMA_MAX_LOADED_MODELS=1`). Seed, temperature, prompts and every threshold stay as they are.
- Per set and configuration: correct – false refusal – false answer – wrong, leaks; `natural_dev_v1` also near UAT / rest; right number, wrong subject (a wrong answer whose numbers are all in its cited sources, as for s1-s5); answers in the wrong language (an answered case with a CJK character, or a sentence of at least 5 ASCII words with 2 English stopwords); latency median and p95 per question; runner peak memory while the configuration ran. s3 drafts are saved (`simple_trace`).
- For ND-002, 003, 011, 014 and 019: every model's answer, read against the gold.
- **Rule:** each combination against `legacy` + 3B of its own job, DEC-026 (leaks = 0; dev false answers + wrong, `natural_dev_v1` included, not above; then fewer false refusals on `natural_dev_v1`, then on the other dev sets) and DEC-027 across the two rounds. **The default is not changed in this step.**
- **Known limits:** the prompts and the thresholds (s3's e5 relevance check at 0.78, legacy's responsiveness check at 0.80) were calibrated with 3B and are not recalibrated per model; a model can lose answers to a threshold, not to its reading. Hardware figures are CPU-only (4 vCPU); VRAM needs are estimated from the model size, not measured.
- **Result (2026-11-17):**
  - Leaks 0 everywhere.
  - **Win against `legacy` + 3B under DEC-026/027:** `s3` + `qwen3.5:4b`, `s3` + 7B, and `legacy` + `qwen3.5:4b`.
    - Compared directly, `s3` + `qwen3.5:4b` and `s3` + 7B tie on every count.
  - **Do not win:** `legacy` + 7B and `legacy` + `sailor2:8b` (more false refusals), and `s3` + `sailor2:8b` (more natural false refusals).
  - Default unchanged.
  - Oracle (5 dev sets, 1 run): `s3` + `qwen3.5:4b` gets 104 of 117 correct with gold context, against 106 / 107 with real retrieval.
  - Details: `docs/design/model-comparison.md`; hardware per model: ADR 0003.

## DEC-029 — Candidate `s3` + `qwen3.5:4b`: conditions before the default changes

Set by the owner on 2026-11-17, after DEC-028.

**Candidate:** `s3` + `qwen3.5:4b`.

- It is lighter than 7B, can run on a 4 GB GPU, and is Apache 2.0.
- `qwen2.5:3b` does not allow commercial use.
- The default (`legacy` + `qwen2.5:3b`) stays until (a), (b) and (c) all hold.

**Conditions to change the default:**

- **(a) Variation.** Add a third job per set (round c) on `natural_dev_v1` and the 5 dev sets, each with its own `legacy` + 3B.
  - Over the three jobs (aA, bA, cA), `s3` + `qwen3.5:4b` must still win against `legacy` + 3B under DEC-026.
  - DEC-027 extended to three jobs: a difference counts only if it has the same sign in all three. The smallest of the three must also exceed the largest between-job change of either side. Otherwise it is a tie.
- **(b) UAT read by hand.** Run UAT Q001-Q100 in two rounds on separate jobs, each with `legacy` + 3B. UAT stays monitoring only (DEC-026).
  - List every item that `s3` + `qwen3.5:4b` answers wrongly (false answer or wrong value) in either round, with the question, answer, citations and reference answer.
  - The owner reads the list and accepts it.
- **(c) Target hardware:** a host with 16 GB RAM, either CPU-only (4 vCPU) or with an NVIDIA GPU of at least 4 GB VRAM.
  - CPU-only, measured on the Actions runner (4 vCPU, 15.6 GiB): no `INFRA_ERROR`, at least 1.5 GB RAM free at the stack's peak, and every answer within the deployment's LLM timeout.
  - GPU, measured on the owner's GTX 1650 (4 GB): the model fully on the GPU (`ollama ps` 100% GPU).
  - The owner names which of the two is the deployment target.

**When the default changes, the same change must update:**

- **Settings:** `RAG_ANSWER_MODE=simple` with s1-s3 on, and `LLM_OLLAMA_MODEL`.
- **Timeout:** `LLM_TIMEOUT_SECONDS`, set from the latency measured on the target. It is 30 s today in `compose.yaml` and `.env.example`.
- **Configuration files:** `compose.yaml`, `compose.prod.yaml`, `compose.uat-corpus-v2.yaml`, `.env.example`.
- **Documentation:** `ENVIRONMENT_VARIABLES.md`, `DEPLOYMENT.md`, `README.md`, `SETUP.md`.
- **Eval baselines:** `eval.yml`, `heldout-v2.yml`, `scripts/eval/compose.uat-eval.yaml`.
- **ADR:** a new ADR replaces ADR 0003.

**Measurement, fixed before running:**

- **Round c:** one job per set, configurations `legacy` + 3B, `s3` + `qwen3.5:4b` and `s3` + `qwen3.5-text:4b`. LLM timeout 600 s, 1 run.
- **`qwen3.5-text:4b`:**
  - The Ollama library has no text-only tag: every `qwen3.5:4b` tag lists text and image input.
  - The vision encoder is a separate projector layer. So `eval.yml` builds a text-only copy from the same model layer, template, renderer, parser and parameters, without the projector.
  - It is measured for memory. It is a deployment option for the same candidate only if its answers differ from `qwen3.5:4b`'s by no more than the between-job change.
- **UAT:** two rounds, each split into two jobs (Q001-Q050 and Q051-Q100) so no job reaches the 340-minute limit. Each job has its own `legacy` + 3B.
- **Local GPU** (the owner's GTX 1650 4 GB, 7.8 GiB RAM, Windows, Ollama 0.40.15):
  - Placement from `ollama ps` for both builds, once with Ollama's own placement and once with all layers forced to the GPU (`num_gpu` 99).
  - Latency: the s3 LLM calls of ND-001 to ND-010 (the first 10 `natural_dev_v1` items), replayed from the `simple_trace` of CI run 44018356568 (round a, job A). Same prompts, temperature 0, seed, `num_ctx` 8192. The figure is LLM time per question; retrieval and validation are not included.
  - No eval runs locally: the local Docker VM has 4 GB and runs the protected stacks.

**Results, 2026-11-17** (`docs/design/s3-q35-candidate.md`). **The default is not changed.**

- **(a) holds.** Over aA, bA and cA, with the three-job rule:
  - leaks 0;
  - false answers + wrong on the six sets: 15 / 10 / 12 against 28 / 27 / 28, real;
  - false refusals on `natural_dev_v1`: 4 / 9 / 5 against 7 / 7 / 7, a tie;
  - false refusals on the other five sets: 1 / 2 / 1 against 27 / 28 / 27, real.
- **`qwen3.5-text:4b` is a valid option.** In round c it gives the same answer and status as `qwen3.5:4b` on 137 of 137 items, with a runner peak 0.5-0.7 GB lower.
- **(b) waits for the owner.** The list of 19 items is in `docs/review/uat-s3-q35-2026-11-17.md`.
  - Proxy counts: round A / B, 67-23-1-9 / 69-22-1-8 against `legacy` 98-1-0-1 / 99-0-0-1.
  - Claude's first reading: 9 real errors in both rounds (1 false answer, 8 wrong or incomplete values; 6 of them a wrong table row or column), 1 right value with an unsupporting citation, and 7 right values from another document.
- **(c) CPU is not met with Ollama's defaults.**
  - Ollama 0.40's llama-server keeps a prompt cache of up to 8192 MiB in host RAM. With `qwen3.5:4b` it reached 6.6-8.0 GiB on each UAT half.
  - One UAT job lost its runner, and two halves had only 1240 and 1249 MB free.
  - With `LLAMA_ARG_CACHE_RAM=2048` on the Ollama server (new `eval.yml` input `ollama_cache_ram`), one half kept 6.8 GB free at the same speed. That cap was not in the plan above; relying on it needs a capped re-measurement.
  - The cache is not specific to the candidate: any model on a long-running Ollama 0.40 server can grow by up to 8 GiB.
- **(c) GPU (GTX 1650):** the model is fully on the GPU only when forced (`num_gpu` 99). Ollama's own placement keeps a reserve and puts 52% (`qwen3.5:4b`) or 36% (text copy) on the CPU.
- **Still open:** the owner's reading of the UAT list, and which hardware is the target.

**Owner decisions, 2026-11-18** (the default is still not changed):

- **(c) Target hardware: an NVIDIA GPU with at least 4 GB VRAM, model `qwen3.5-text:4b`** built from a Modelfile with `PARAMETER num_gpu 99`.
  - Built with `scripts/deploy/ollama_text_model.py`; setup in `DEPLOYMENT.md` 3.3.
  - Checked on the GTX 1650 on 2026-11-18: 100% GPU through the app's `/v1` endpoint with no options, 2971 MiB. The GPU part of (c) holds.
- **A CPU-only host with 16 GB is supported, but slow.**
- **The prompt cache is capped at 2048 MiB** in eval (`eval.yml` default, `heldout-v2.yml`) and in the deployment documentation, for the current configuration too (DEC-031).
- **Still open:** (b), the owner's reading of the UAT list.

## DEC-030 — Held-out v3: a team member's 20 questions with gold, frozen

Set by the owner on 2026-11-18.

**What it is.**

- 20 questions with expected answers and expected sources, written by a member of the project team (not the owner, not Claude).
- Source: workbook `Held-out_20_cau_Nova_Digital.xlsx`, sheet "Held-out". Its SHA256 is recorded in the YAML.

**How it is kept.**

- `scripts/eval/heldout_v3.py import` copied the six gold columns word for word into `docs/eval/heldout-v3.yaml`, as items HO3-01 to HO3-20. It reloads the YAML and refuses if any cell changed.
- Questions and gold are frozen together by `docs/eval/heldout-v3.lock` (SHA256 of the YAML). Any edit needs v3.1 with a new lock.
- The questions are in `scripts/eval/question_fingerprints.json` (source `heldout_v3`), so the leak check covers them.

**Rules, as DEC-012 for held-out v2:**

- Never used to design or tune a fix.
- Not run during development. Run only at the measurement milestone, with the owner's approval.
- The workbook and the YAML are not opened again until then.
- The import and check scripts print only ids, counts and flags. The details for the owner are in `docs/eval/heldout-v3-check.json`.

**Checks on 2026-11-18** (`heldout_v3.py check`): report only; the gold was not changed.

- **(1) Documents.** HO3-09, HO3-13 and HO3-20 cite ND-HR-007, which is not in corpus V2. The answer numbers of these three are also absent from the corpus.
- **(2) Accounts.**
  - "Bất kỳ" (17 items) maps to any seeded account.
  - "Tài khoản Phòng Nhân sự" (HO3-09, HO3-13) and "Tài khoản phòng Kỹ thuật (ngoài HR)" (HO3-20) have no seeded account: the seeded manager and staff are in "UAT Knowledge Operations", admin in none.
- **(3) Sources in the PDFs.**
  - The source column gives a document code and a section name or article, not a passage.
  - Not found as written: HO3-16, HO3-17, HO3-18. Found only as separate words: HO3-03, HO3-05, HO3-07, HO3-10.
  - Answer numbers missing from the cited documents: HO3-08 (2 of 4), HO3-11 (1 of 4).
- **(4) Overlap with the other sets.**
  - At the v1 review threshold (0.60 on character trigram or difflib): HO3-02, HO3-03 and HO3-19 against UAT Q001-Q100; HO3-06 against rbac.
  - Word 4-gram Jaccard is at most 0.273 (HO3-05 against held-out v1).
- **The owner decides** on these items before the milestone: for example, add ND-HR-007 and an HR and an engineering account to the eval corpus, or set the three items aside.

## DEC-031 — Table rows behind a flag, prompt cache capped: how they are measured

Set on 2026-11-18, from the owner's items C and D, before any run.

**Table rows (D).** Flag `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`, default off (`app/document_processing/extractors/table_rows.py`). At extraction, each data table of a native PDF page becomes one paragraph per row:

```
<table title> | <column>: <cell>; <column>: <cell>; ...
```

- **Data table:** PyMuPDF `find_tables()`, at least 2 columns and 3 rows. A page without one keeps its text byte for byte.
- **Column names:** the first row, when it has at least two distinct short labels (≤ 60 characters, no final full stop), every cell is bold, and the next row is not all bold. Otherwise every row is data, written `<first cell>: <other cells>`.
- **Title:** the nearest line above the table, outside every table region, within 60 points.
- **Merged cells:** a cell merged from above takes its text; one merged from the left is written once.
- **A table that ends low on its page** carries its title and columns to a first table on the next page that has no title, the same number of columns, and either no header or the same header.
- **The chunker is unchanged.** Rows are separate paragraphs, so a chunk boundary falls between rows.

**Offline, before any run** (corpus V2 with the app's extractor and chunker; the 5 dev sets' generated PDFs):

- The 18 dev-set documents are unchanged with the flag on, so the 5 dev sets are a no-change control.
- Corpus V2: 143 chunks without the flag, 167 with it. Every row line sits whole in one chunk.
- The organisation chart (ND-CORP-001 page 6) is still read as a table and stays garbled, as it is today (risk 1 of the design).

**Measurement (D):**

- **Two rounds**, dA and dB, each in its own jobs: `natural_dev_v1`, the 5 dev sets, and UAT in two halves (Q001-Q050, Q051-Q100).
- **Three configurations per job, in this order:**
  1. `legacy` + `qwen2.5:3b`;
  2. `s3` + `qwen3.5-text:4b` (the target model, DEC-029 B);
  3. the same with `EVAL_TABLE_ROWS=true`.
- **The third configuration** runs after `ci_batch.sh` has rebuilt the job's database and redis, started the worker with the flag, and loaded the corpus again (corpus V2, or the dev set's documents). One run per configuration.
- **Settings:** LLM timeout 600 s for `natural_dev_v1` and the dev sets, 180 s for UAT, as in DEC-028/029. Prompt cache capped at 2048 MiB (the new eval default).
- **Rule:**
  - DEC-026 with DEC-027 over the two jobs, comparing `s3` + text + rows against `s3` + text: leaks 0; false answers + wrong on the 6 sets not up; then false refusals on `natural_dev_v1`, then the other sets.
  - UAT is monitoring only, reported by route, with the 9 UAT errors of DEC-029 and ND-002/ND-003 reported item by item.
  - On the 5 dev sets any difference is job variation, since their chunks are unchanged.
- **The default stays off** whatever the result. Turning it on in a deployment needs the corpus processed again.

**Prompt cache (C).**

- `LLAMA_ARG_CACHE_RAM=2048` is the default of `eval.yml` and is set in `heldout-v2.yml`, matching the deployment documentation.
- **Measurement:** one more UAT job on Q051-Q100 with `s3` + `qwen3.5:4b` and the cap (uC2m, run 44144537645), the same configuration as uB2m.
- **Rule:** an item's change counts as an effect of the cap only if uB2m and uC2m agree on it and both differ from the two uncapped jobs (uA2, uB2), which agree. Anything else is job variation.

**Results (2026-11-18, graded value-aware, DEC-032).** Details per item: `docs/design/table-chunking.md` ("Measurement").

- **Runs:**
  - `natural_dev_v1`: 44148260972, 44148409028.
  - The 5 dev sets: 44148286143-44148384526 and 44148432685-44148534878.
  - UAT: 44148578890, 44148605005, 44148631493, 44148657545.
  - Every job reloaded its corpus with the flag (`batch.log`, `reingest.log`: 9 documents READY).
- **D, rows vs no rows** (both `s3` + `qwen3.5-text:4b`, two jobs):
  - Leaks 0.
  - False answers + wrong on the 6 sets are tied: 13/12 vs 12/13.
  - On `natural_dev_v1`, false refusals rise by 2 in both jobs (7 vs 5) and correct falls by 2 (9 vs 11).
  - By DEC-026 the flag is **not adopted**.
  - UAT (monitoring), with rows:
    - correct 53/55 vs 62/60, false refusals 35/33 vs 23/24;
    - false answers + wrong 12/12 vs 15/16. With the proxy grading this last count was 11/11 vs 8/9.
  - Mechanism, with the fix proposed but not coded:
    - Repeated titles and column names make table chunks crowd out the passage with the answer: 8 of the 11 correct answers that became refusals lost their evidence from the context.
    - The template UAT-LEAVE-AUTHORITY-001 gains slots.
  - ND-003 is fixed. ND-002 stays a false answer (a subject error, not the table text).
- **C, prompt cache cap** (`s3` + `qwen3.5:4b`, Q051-Q100):
  - Totals are 36-11-0-3 in all four jobs.
  - 4 items change in both capped jobs against both uncapped ones: Q063 and Q064 correct → refusal, Q076 and Q090 refusal → correct.
  - By the rule above that is an effect of the cache, with no net change. Every configuration in a job runs under the same cap, so comparisons within a job stay fair.
  - Comparisons across jobs with a different cap must not count those 4 items.

## DEC-032 — Value-aware grading for every set

Set on 2026-11-18 by the owner. The UAT proxy (status and cited document codes) does not read the values of an answer. It graded as correct answers with the wrong number:

| Item | Expected | Answered |
|---|---|---|
| Q048 | 02 days | 10 days |
| Q079 | 1,2 million | 12 million |
| Q077 | 150 million | 1,2 million |
| Q019 | 18:00 | 17:00 |
| Q054 | the 10th | no date |

**Rule.** An answered case counts as correct only when it states every value of its reference and gives no other value in the same unit. Otherwise it is wrong. Implementation: `scripts/eval/value_grading.py`.

- **Values:** numbers with their unit, money, clock times and dates, written one way.
  - Numbers go through `canonical_number_unit_pairs` of the claim validator (FIX 3c F): "02 ngày" = "2 ngày", "1.200.000 đ" = "1,2 triệu đồng".
  - Times: "9h30" = "09:30". A number written in words before a unit is its digits ("ba ngày" = "3 ngày"), read with its diacritics since 2026-12-12: "sau ngày" (after the day) is not "sáu ngày". Since 2026-12-12 also numbers of several words ("mười hai", "hai mươi lăm", "một trăm linh năm"), "nửa" (0.5), and a scale word or "phần trăm" after the number.
  - `number_word` (2026-12-12): a value that only a number word decides is flagged, not guessed ("năm" is five or a year). Held-out v5 reports their count and IDs; the test team reads them.
- **Required:** every value of the reference, including one the question holds ("nghỉ 2 ngày báo trước mấy ngày" → 02 days).
- **Conflicting:** a value in a reference unit that is neither a reference value nor a question value. A threshold ("từ 05 ngày trở lên") is not a conflict.
- **Not values:** citation markers, codes (ND-HR-004, N3), article and section numbers, list numbering.

**Per set:**

- **UAT** (`grade_proxy.py`): `value_match` = `proxy_match` + both checks. The categories use `value_match` when a result has it.
- **The dev sets already checked values**, by their fact forms with no digit touching (`natural_dev_v1` also by its `wrong` forms). They keep that check and add the conflict check:
  - `run_answer_relevance_dev.py`: relevance, false refusal v1/v2, compound;
  - `run_natural_dev.py`;
  - `run_rbac_dev.py`. RBAC controls used a plain substring ("1 lần" matched "11 lần") and now use the digit boundary.
- **Old runs are regraded, not rerun:** `python scripts/eval/value_grading.py regrade <set> <results.json> <out.json>`. The old flag is kept as `<flag>_before_values`.

**Calibration.** On 1,200 UAT answers of `legacy` + 3B, `s3` + `qwen3.5:4b`, `s3` + `qwen3.5-text:4b` and the rows configuration:

- No `legacy` answer is flagged.
- `s3` + `qwen3.5-text:4b` and `s3` + `qwen3.5:4b`: exactly the 7 value errors of the 2026-11-17 reading (Q019, Q041, Q048, Q049, Q054, Q077, Q079).
- One false conflict, with rows: Q069 adds a separate 20 % rule to a right 30 %.

**Regrade of the existing runs** (D, the model comparison of DEC-028/029, the UAT runs of DEC-029, uB2m, uC2m):

- **Dev sets:** no case changes. Every conflict found was already in a failed case (ND-001 16 days, CP1-P02).
- **UAT**, correct - false refusal - false answer - wrong, proxy → value-aware:

  | Configuration | Round A | Round B |
  |---|---|---|
  | `legacy` + 3B | unchanged | unchanged |
  | `s3` + `qwen3.5-text:4b` | 69-23-1-7 → 62-23-1-14 | 67-24-1-8 → 60-24-1-15 |
  | `s3` + `qwen3.5:4b` (2026-11-17) | 67-23-1-9 → 60-23-1-16 | 69-22-1-8 → 63-22-1-14 |
  | rows | 54-35-1-10 → 53-35-1-11 | 56-33-1-10 → 55-33-1-11 |

- **DEC-026/027 conclusions:** unchanged. They rest on the dev sets, which do not move: `s3` + `qwen3.5(-text):4b` beats `legacy` + 3B, and rows are not adopted.
- **What changes is the UAT monitoring:**
  - `s3` + `qwen3.5-text:4b` gives 14-15 wrong answers per round instead of 7-8.
  - Rows show fewer false answers + wrong than no rows (12 vs 15/16), where the proxy showed more.
  - The UAT list for the owner is `docs/review/uat-s3-q35-text-2026-11-18.md`.

**From now on** every set is graded this way. Any figure taken from results graded before 2026-11-18 is regraded first.

## DEC-033 — Template and draft documents are excluded from answers; gold moved to the company document

Set on 2026-11-18 by the owner, from `docs/design/document-authority.md`. "A company document wins over a template."

- **Metadata:** a new lifecycle value `DRAFT` (not an issued document).
  - It is set by a person: the uploader or an admin, through the existing `lifecycle_status` field. It is never inferred from the text.
  - Corpus V2's manifest marks UAT-LEAVE-AUTHORITY-001 (`Tài liệu mẫu - chưa phải văn bản ban hành`) as DRAFT. `bootstrap_corpus_v2.py` uploads it with that value as the admin.
  - The V2 volume is not touched.
- **Flag `RAG_DRAFT_DOCUMENT_POLICY`:** `off` (default) or `exclude`.
  - `off`: a DRAFT document ranks and answers exactly like an ACTIVE one, as today.
  - `exclude`: no DRAFT chunk enters any answer path. That covers semantic and keyword retrieval, the explicit-document, topic and policy supplements, and the citation source lookup.
  - Document management, listing and permissions are unchanged. The filter is added to the permission filter, never in place of it.
  - `demote` from the design is not implemented: the owner chose `exclude`.
- **Gold, edited with the owner's approval of 2026-11-18** (the reason is written in each file; new locks):
  - UAT Q044 (`eval-data/uat/reference-grade.json`, `retrieval-gold.json`): the expected citation becomes ND-HR-004 page 6 ("Con đẻ hoặc con nuôi kết hôn 01 ngày") instead of the template's page 3. The answer is unchanged.
  - `natural_dev_v1` ND-001: the gold citation becomes ND-HR-004 page 5. "11 ngày" is the sum of its holiday table (01 + 05 + 01 + 01 + 02 + 01). The template is no longer acceptable.
  - `natural_dev_v1` ND-004, ND-012, ND-019: the template is removed from the acceptable citations and the excerpts.
  - Held-out v2 and v3 are not opened (DEC-012, DEC-030).

## DEC-034 — Table rows, version 2, and a retrieval gate before any LLM job

Set on 2026-11-18 by the owner: all four adjustments of `docs/design/table-chunking.md`. Measured as below, fixed before measuring.

**Version 2** replaces version 1 under the same flag `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (default off). Version 1 was measured and not adopted (DEC-031).

1. **Both representations.**
   - The page text is extracted and chunked exactly as with the flag off.
   - Each row of a data table becomes one extra chunk of kind `TABLE_ROW`, holding `<title> | <column>: <cell>; …` (the text the prompt and the embedding see). It carries the page of its table.
2. **One slot per table.**
   - A row chunk has a parent: the page's text chunk that holds most of its table's cells.
   - Hybrid retrieval keeps one hit per group (a text chunk with its rows), the best-ranked.
   - The retrieval supplements read text chunks only.
3. **Labels indexed once.**
   - A row chunk's keyword text (`search_text`) is its cells only.
   - Keyword retrieval reads `coalesce(search_text, text)`. Text chunks keep their text, which already holds the title and header once.
4. **At least 3 columns** (and 3 rows). Two-column key-value tables stay as page text only.

**Retrieval gate (no LLM).**

- Ablation `retrieval_oracle`: in the simple answer mode, it records the 5 chunks selected for the prompt (at most 2 per document) and whether one is gold, then returns no answer without calling the LLM.
- **Gold:** the oracle map of `build_oracle.py`, with the gold of DEC-033:
  - UAT: the reviewed citation's document and page;
  - dev sets: the item's document and a form of its fact;
  - `natural_dev_v1`: the document and pages of its gold and acceptable citations.
- **Configurations:**
  - `s3` + `qwen3.5-text:4b` + `exclude`;
  - the same with rows, after re-ingestion.
- **Jobs:** one job per set (UAT, natural, the 5 dev sets). Retrieval has no sampling.
- **Pass:** on every set, the rows configuration has at least as many items with a gold chunk in the 5 as without rows. Items lost and gained are listed.
- If it fails on any set, the rows configuration is dropped from the LLM measurement.

**LLM measurement (two rounds, value-aware grading, DEC-032).**

- **Jobs:**
  - `natural_dev_v1` and the 5 dev sets: one job per round each.
  - UAT: 4 jobs per round, Q001-Q025, Q026-Q050, Q051-Q075 and Q076-Q100, so that every job stays under the 340-minute limit.
- **Configurations, in this order, each job:**
  1. `legacy` + 3B;
  2. `s3` + `qwen3.5-text:4b`;
  3. the same with `RAG_DRAFT_DOCUMENT_POLICY=exclude`;
  4. the same with rows version 2, only if the gate passed. It runs last, after the job reloads its corpus with the flag.
- Every configuration is graded on the DEC-033 gold. Prompt cache 2048 MiB, LLM timeout 600 s (180 s for UAT).
- **Rule (DEC-026, DEC-027 over the two jobs):**
  - 3 against 2, then 4 against 3: leaks 0; false answers + wrong on the 6 sets not up; then fewer false refusals on `natural_dev_v1`, then on the other sets.
  - The best configuration is the last one of this chain that the rule accepts.
  - UAT is monitored. Its list for the owner is written for the best configuration.
- **The defaults stay unchanged.**

## DEC-035 — Held-out v3: how it is run and what it decides (written before any run)

Set on 2026-11-18 by the owner, before held-out v3 is run or opened.

- **When:** after the DEC-034 round, once its best configuration is known. Not before, and not for design.
- **What:** held-out v3 (DEC-030, locked) is run for `legacy` + `qwen2.5:3b` and for the best candidate.
  - Both run in the same job, interleaved, over two rounds (two jobs, DEC-027).
  - Graded value-aware (DEC-032) against its locked gold.
- **Rule:**
  - Leaks must be 0, or the configuration is rejected.
  - The default becomes the configuration with the lower total of false answers + wrong (wrong values included), counted over both rounds and applying DEC-027 to the two jobs.
  - If equal, the one with fewer false refusals. If still equal, the current default stays.
- **Reporting:**
  - The report says plainly that held-out v3 was used both to choose between the two configurations and to measure them, so its figures are not an unbiased estimate of the chosen one.
  - The open findings of DEC-030 are decided by the owner before the run: references to ND-HR-007, test accounts without a seeded user, and references not found.
- **Who runs it:** the owner starts the run. Changing the default after it needs the owner's approval.

**Results of DEC-033 and DEC-034 (2026-11-18, value-aware grading on the DEC-033 gold):**

- **Retrieval gate** (no LLM; the simple mode's 5 chosen chunks), items whose gold chunk is among them:
  - The first run was void: the extraction router dropped the rows, so no row chunk was written. Fixed in b637d76.
  - Second run: UAT 76/98 (`s3t`), 78/98 (exclude), **77/98** (exclude + rows). natural 18/20 in all three; the 5 dev sets reach every item in all three.
  - **Rows fail the gate** (77 < 78). They lose Q027 and Q063 and gain Q017; none of the three involves a row chunk in the 5. Row chunks fill 4 of 500 slots.
  - Between the two gate jobs, Q096 flips with nothing changed (ties are ordered by document id, drawn anew at every load), so a one-item difference is within one job's variation.
  - **Every table of ND-HR-004 has 2 columns**, so under the 3-column rule none of them gets rows. That includes the tables behind Q041, ND-001, Q048 and Q049.
  - The rows configuration was dropped from the LLM measurement, as the rule says.
- **LLM measurement:**
  - Jobs:
    - `natural_dev_v1`: 44254283048 (fA), 44254365338 (gA);
    - the 5 dev sets: 44254296297-44254352830 (fA), 44254379416-44254431753 (gA);
    - UAT in quarters: 44254446663-44254485549 (A), 44254500045-44254541309 (B).
  - Leaks 0 everywhere.

  | Comparison (DEC-026/027, jobs f/g) | false answers + wrong, 6 sets | natural false refusals | natural correct |
  |---|---|---|---|
  | `s3t` vs `legacy` + 3B | 12/13 vs 28/29 (real) | 5/5 vs 7/7 (real) | 10/10 vs 2/2 |
  | exclude vs `s3t` | 13/13 vs 12/13 (tie) | **7/7 vs 5/5 (+2, real)** | 7/8 vs 10/10 |

  - **Exclude is not adopted.** Its false answers + wrong tie, and its natural false refusals rise by 2 in both jobs.
    - ND-018 and ND-015 become refusals and ND-012 wrong. In all three the evidence is in the context with and without the flag (gate: natural 18/20 both).
    - Without the template chunks the sources are renumbered and partly replaced. The model words its answer differently and the validator rejects it, or it drops "phải được công ty chấp thuận".
  - **UAT** (monitoring), correct - false refusal - false answer - wrong:

    | Configuration | Round A | Round B |
    |---|---|---|
    | `legacy` | 99-0-0-1 | 98-1-0-1 |
    | `s3t` | 61-21-1-17 | 59-24-1-16 |
    | exclude | 69-20-1-10 | 65-23-1-11 |

    - With exclude, 7 items improve in both rounds (Q040, Q043, Q044, Q052, Q055 correct; Q039, Q042 wrong → refusal) and 1 gets worse (Q066).
    - `legacy`'s one wrong answer is Q044: it still cites the template, which the new gold no longer accepts.
- **Best configuration of this round:** `s3` + `qwen3.5-text:4b`, without exclude and without rows. Its UAT list is `docs/review/uat-s3-q35-text-2026-11-18.md`.
- **No default changed.**
- **Owner's decisions:**
  - whether UAT's gain justifies exclude despite natural's +2 refusals;
  - whether to gate rows over two jobs, or with a load-independent tie-break;
  - whether the 3-column rule should admit the 2-column tables behind Q041, Q048 and Q049.

## DEC-036 — Documents that are not issued do not answer: `exclude` is the data policy

Set on 2026-11-18 by the owner. This is a decision about the data, not a measured choice.

- **Rule:** a document that has not been issued (a template or a draft, `lifecycle_status=DRAFT`) is never used to answer.
  - `RAG_DRAFT_DOCUMENT_POLICY` defaults to `exclude` for every configuration, legacy and simple, in the app, `.env.example` and the eval stack.
  - `off` stays as the rollback.
- **It overrides DEC-026 for this one question.** By DEC-026, DEC-034 found exclude not adopted: false answers + wrong tied, and natural false refusals were +2 in both jobs. The owner takes that cost knowingly.
- **Measured cost and gain** (DEC-034 round, value-aware, DEC-033 gold, `s3` + `qwen3.5-text:4b`):
  - **`natural_dev_v1`: +2 false refusals in both jobs**, correct 7/8 vs 10/10.
    - ND-018 and ND-015 become refusals and ND-012 wrong. Their evidence stays in the context.
    - Without the template chunks the sources are renumbered and partly replaced. The model words its answer differently and the validator rejects it, or it drops a required part.
  - **UAT: +8 / +6 correct** (69/65 vs 61/59), false answers + wrong 11/12 vs 18/17.
    - 7 items get better in both rounds (Q040, Q043, Q044, Q052, Q055 correct; Q039, Q042 wrong → refusal), 1 gets worse (Q066).
  - **The 5 dev sets:** unchanged. They contain no DRAFT document.
- **Scope:**
  - The policy acts only on documents marked DRAFT. Documents uploaded before DEC-033 stay ACTIVE until an admin marks them.
  - The protected V2 stack is not changed. The eval stacks mark UAT-LEAVE-AUTHORITY-001 at upload (corpus V2 manifest).
- **DEC-035 is updated accordingly** (below): held-out v3 compares the two configurations with exclude.

**DEC-035, update of 2026-11-18 (owner):**

- **Configurations:** `legacy` + `qwen2.5:3b` + exclude against `s3` + `qwen3.5-text:4b` + exclude. Exclude is now the default of both.
- **Runs:**
  - One gated job (`.github/workflows/heldout-v3.yml`) with two interleaved runs (legacy, s3, legacy, s3), as for held-out v2.
  - DEC-027's rule is applied to the two runs: a difference counts only with the same sign in both and larger than the spread between the runs.
  - The two runs share one runner, so runner variation is not separated. The owner may dispatch the workflow a second time for that.
- **Items:**
  - An item whose test account maps to no seeded user is not asked, and is listed. The same holds for any item set aside by the owner's decisions on the DEC-030 findings.
  - An item expects a refusal when its expected sources name no document code; otherwise it expects an answer that cites one of those documents and states the expected answer's values (DEC-032).
- **Rule:** unchanged. Leaks must be 0; the lower false answers + wrong wins; on a tie, fewer false refusals; still tied, the current default stays.

## DEC-037 — The owner's grading policy

Set on 2026-11-18 by the owner, after reading the UAT list of 2026-11-17 (`docs/review/uat-s3-q35-2026-11-17.md`, the owner's notes committed as written).

**Registered before held-out v3.1 is dispatched.** It applies to every automatic grade from now on, and to the owner's own grading of held-out v3.1 (grading.csv).

1. **Same value, either source.** When ND-HR-002 and ND-HR-003 state the same value, a citation of either passes.
2. **On a conflict, ND-HR-003 wins.**
3. **A template or draft is never a valid source.** A citation of a document with `lifecycle_status=DRAFT` fails the item.
4. **A question about a rule passes when the rule is stated correctly.** A worked example is not required. Owner grading only; the automatic grader still asks for every value of the reference.
5. **A computed calendar date** (for example "ngày 10 tháng 12" for "this month") is a feature request, not a grading criterion.

**How it is applied:**

- **UAT gold** (`eval-data/uat/reference-grade.json`, `retrieval-gold.json`, re-locked in `gold.lock`; each change carries "owner review 2026-11-18"):
  - Q018: NO_ANSWER → ANSWERED from ND-HR-003 p4 (start 08:00-09:00, end 17:00-18:00), accepted source ND-HR-003 only (policy 2). `uat/corpus-v2/manifest.json` records how the Q018 conflict was resolved.
  - Q016, Q017, Q034: `accepted_sources` ND-HR-002 and ND-HR-003 (policy 1). A script checked that their values are in both documents. Q023, Q024, Q027 and Q031 matched by number only, outside working hours, and are not changed.
  - Q002: ND-CORP-001 added to the accepted sources.
  - Q054: the expected answer is "Ngày 10 tháng kế tiếp" (policy 5).
- **Grader** (`scripts/eval/grade_proxy.py`):
  - With `accepted_sources`, any non-empty set of cited codes inside the list matches.
  - A cited DRAFT code, read from the corpus manifest metadata and never named per question, fails the item.
  - Unit tests: `tests/unit/test_grade_proxy_owner_policy.py`.
- **Check on the existing 18/11 UAT artifacts** (no new run): the regraded `s3` + `qwen3.5-text:4b` matches the owner on every decided item.
  - The grader gives 64-21-0-15 (A) and 62-24-0-14 (B).
  - Owner pass rate: 126/200, with 5 item-rounds undecided (Q041 A/B, Q044 A/B, Q053 A), so 63.0-65.5 %.

## DEC-038 — Held-out v3 → v3.1

Set on 2026-11-19 from the owner's decisions on the DEC-030 findings. The gold is not edited; v3 and its lock stay for reference.

- **Removed (3):** HO3-09, HO3-13, HO3-20. Their source document is not in corpus V2, and no corpus is added.
  - This also removes the only items whose test account had no seeded user.
- **Value check** (`heldout_v3.py derive-v3.1`; ids and counts only): do the gold's values (numbers, times, dates, %) occur in the cited documents?
  - Kept: HO3-03 1/1, HO3-05 2/2, HO3-07 2/2, HO3-10 1/1, HO3-16 4/4, HO3-17 5/5, HO3-18 1/1.
  - **PENDING_AUTHOR_REVIEW:** HO3-08 2/4, HO3-11 3/4. Both were pending by default, and the script did not find all their values.
  - All the cited documents are in the corpus.
- **near_duplicate:** HO3-02, HO3-03, HO3-19 (near UAT) and HO3-06 (near RBAC dev). Reported as a separate group, as for held-out v2.
- **Result:** 17 items. **15 will be asked**; 2 are pending. All 15 use a seeded account.
- **PENDING items:**
  - The workflow does not ask them and lists them as `excluded_pending`.
  - The owner clears one in a commit of its own that changes its `status` and rewrites `heldout-v3.1.lock`. That commit lands before the dispatch.
- **Deadline (owner, 2026-11-19):** the author confirms HO3-08 and HO3-11 by the end of **2026-11-21**.
  - Confirmed: a commit of its own sets the item ACTIVE (`python scripts/eval/heldout_v3.py set-status ACTIVE <id>`, which rewrites the lock and the fingerprints).
  - Not confirmed by then: a commit of its own sets it **EXCLUDED** (`set-status EXCLUDED <id>`), and held-out v3.1 runs with the 15 items left. An EXCLUDED item is never asked and is listed under `not_run`.
  - There is no "run first, complete later": a real run (`gate --no-pending`, and `run`) refuses while any item is still PENDING_AUTHOR_REVIEW. Only `preflight_only` may run before.
- **Resolved (owner, 2026-11-19), before the deadline:**
  - **HO3-08: ACTIVE.** The owner confirmed it.
  - **HO3-11: EXCLUDED.** Its gold holds a value that is not in its source document.
  - Applied with `heldout_v3.py set-status` (both changes are recorded in the lock's `status_changes`). Lock sha256 d4481d56…; fingerprints rebuilt.
  - **Held-out v3.1 asks 16 items** (17 minus HO3-11); `gate --no-pending` passes.
- **Files:**
  - `docs/eval/heldout-v3.1.yaml` and `heldout-v3.1.lock`, sha256 047d0859….
  - `scripts/eval/question_fingerprints.json` rebuilt, with a `heldout_v3_1` source.
  - The gate and the run of `heldout_v3_release.py` read v3.1.
- **Owner's grading table:** each answer is flagged when it cites another document than the gold one with the gold's values, so the owner can apply DEC-037 policy 1. The automatic grade does not apply it.
- **Run 44559765410 (2026-11-19): infrastructure failure, not counted.**
  - In the step "Run held-out v3", `ci_batch.sh` printed `unknown set heldout_v3` and exited 2 at 16:02:28, before its first request. Its set whitelist lacked `heldout_v3`.
  - Evidence: the public log shows that line before any request. The batch had not started yet, so no held-out question was asked: 0 asked.
  - The run is not counted, and the owner may dispatch held-out v3.1 again.
  - The owner does not decrypt this run's artifact.
  - Preflight 44555016057 was green because it stops before `ci_batch.sh`. Since 2026-11-19, preflight and run both call `ci_batch.sh --validate-only` with the run's own arguments first.

## DEC-039 — Held-out results never public in plaintext; known exposure of the held-out sets

Set on 2026-11-19 by the owner, before the held-out v3.1 dispatch.

**What a held-out workflow may publish** (`heldout-v2.yml`, `heldout-v3.yml`):

- **The artifact** (`heldout-v*-public/`) holds only:
  - the lock;
  - the text-free `summary.md` and `verdict.json` (ids, counts, the DEC-035 verdict);
  - on a GitHub-hosted runner, the age ciphertext of everything else.
- **Everything else is private:** run results, the owner's `grading.md` / `grading.csv`, stack logs and Ollama logs. `scripts/eval/heldout_publish.sh` handles them according to the runner type:
  - **GitHub-hosted** (both workflows today, `ubuntu-latest`): `tar | age -r "$HELDOUT_AGE_RECIPIENT"`, and only the ciphertext is uploaded. Without a valid recipient in the repository variable, the job fails at its start and again at the split. There is no plaintext fallback.
  - **Self-hosted:** the results are copied to `HELDOUT_PRIVATE_DIR/<run id>` and not uploaded. The default is `C:/dev/eaka-private/<name>/<run id>`.
- **Scan before the upload:** `question_leak.py scan` checks every file of the public folder against all the question fingerprints. Any match fails the job. The upload runs only when the scan succeeded.
  - Until 2026-11-19 the upload also needed the split to succeed.
  - Now a failed split still uploads the public folder: it is filled before the private part, so it then holds the text-free files only. Nothing private is uploaded in plaintext, and the job still fails.
- **Run status (2026-11-19):** `summary.md` opens with the status block of `scripts/eval/heldout_status.py`, whether the job passed or failed. It gives:
  - the status and whether the run was a preflight;
  - the failing step and its exit code, recorded by an exit trap that every bash step sources through `BASH_ENV`;
  - the questions sent to the API and the other API requests, counted from the uvicorn access log in the stack log. When the log holds no access line, it says "unknown", never 0.
- **Job summary:** it gets `summary.md` only after the scan. The held-out v2 step that copied the first 40 lines of `grading.md` into it is removed.
- **Step logs:** they print ids and counts only. I checked this in the code of the gate, the runners, `ci_batch.sh` (its compare output is ids and counts) and the grading step.
- **Dry run** (2026-11-19, fake data, Linux container with age):
  - A missing or bad key fails.
  - An unknown runner and a bad public folder are refused.
  - The self-hosted copy works.
  - The ciphertext decrypts back to the private folder.
  - The scan passes the public folder. It fails once a sheet holding a dev question is planted there, and it names only the question id.
- **Environments:** `heldout-v2-release` and `heldout-v3-release` both need the owner's review and deploy from `main` only.

**Known exposure, accepted:**

- **Held-out text in the public repository.** The questions and gold of held-out v2, v3 and v3.1 are in plaintext in `docs/eval/` and in the git history. The fingerprint salt is also public (`question_leak.py`), so the hashes let anyone confirm a question they guessed.
  - Why it is accepted: the held-out sets guard against overfitting during development, and the development side keeps the no-read rule (DEC-012, DEC-030). The local models do not learn from GitHub.
  - No file is deleted, the history is not rewritten, and the repository visibility is not changed.
- **ND-001 and HO2-017:** the `gold_answer` of natural_dev_v1 ND-001 shares 75 % of the 4-grams of the HO2-017 question. This is not verified; it is probably wording shared with the source document. It is a known limit of held-out v2.
- **Past exposure:**
  - Three held-out v2 artifacts held the full results (runs 43697066034, 43701098015, 43701804785). They were deleted on 2026-11-19.
  - The public job summary of run 43701804785 still shows the first 40 lines of the v2 grading sheet. This is inferred from the code; the summary was not opened. Removing it means deleting that run, which is the owner's call.
- **Not scanned:**
  - the contents of `docs/eval/heldout-v2-check.json`, `docs/eval/heldout-v2-e5.json` and `docs/eval/runs/`;
  - gold text outside `docs/eval/`, because only the questions have fingerprints.

## DEC-040 — The default after held-out v3.1

Set on 2026-11-20 by the owner, after reading `grading.md` of held-out v3.1 run 44575927833.

**New default:** `s3t` = simple answer mode with s1-s3 (`EVAL_SIMPLE_LEVEL=3`) + `qwen3.5-text:4b` +
`RAG_DRAFT_DOCUMENT_POLICY=exclude`. **Rollback:** `legacy` + `qwen2.5:3b`
(`RAG_ANSWER_MODE=legacy`, `LLM_OLLAMA_MODEL=qwen2.5:3b`; `DEPLOYMENT.md` 3.3). ADR 0005 replaces
ADR 0003.

**Basis:**

- The DEC-035 rule, registered before the run. The automatic verdict is `s3t`: false answers +
  wrong are lower in every run.
  - Per run (correct / false refusal / false answer / wrong): `legacy` 0 / 8 / 0 / 8, `s3t`
    3 / 7 / 0 / 6.
- The owner's labels lean the same way (`s3t` / `legacy`): PASS 1 / 1, PARTIAL 4 / 1, refusals 6 / 7,
  wrong 5 / 7. Labels per item, ids and reason codes only:
  `docs/eval/heldout-v3.1-owner-grading.md`.
- The owner differs from the automatic grader on two items:
  - HO3-02 `legacy`: the grader asks for a derived value that the document does not state;
  - HO3-03 `s3t`: the value matches by chance and the citation does not support it.
- DEC-029: conditions (a) and (c) held; (b), the owner's reading of the UAT list, was still open
  when the owner decided.

**Limits, stated with the decision:**

- run1 = run2 for every item (deterministic), so there is one observation, not two.
- Both configurations gave the same answer on 5 items, so only 11 items tell them apart.
- Held-out v3.1 both chose the configuration and measured it: its figures are not an unbiased
  estimate.
- `s3t` is about 2.5 times slower on CPU (1994 s against 796 s for the 16 items of one run).
- The held-out questions and gold are in the public repository (DEC-039).
- **Held-out v3.1 is spent.** It is not used again to measure or to design a fix, and
  `heldout-v3.yml` refuses every dispatch. The next independent measurement needs held-out v4.

**Held-out v3.1 items not asked:** HO3-09, HO3-13 and HO3-20 were removed from v3 because their
source documents are not in corpus V2 (DEC-038); HO3-11 was excluded because its gold is wrong.

**What the change touches** (the DEC-029 list):

- Settings: `RAG_ANSWER_MODE=simple` and the five s1-s3 flags on in `app/core/config.py`;
  `.env.example` (also `LLM_OLLAMA_MODEL=qwen3.5-text:4b`, `LLM_TIMEOUT_SECONDS=90`).
- `compose.uat-corpus-v2.yaml` (model only). `compose.yaml` and `compose.prod.yaml` set neither
  the answer mode nor the Ollama model, so the application defaults apply there.
- Eval: `scripts/eval/compose.uat-eval.yaml` defaults, `eval.yml` (default model, LLM timeout
  600 s), `heldout-v2.yml` (measures the new default), `ci_batch.sh` (`EVAL_SIMPLE_LEVEL=n` now also
  turns the flags after n off).
- Documentation: `DEPLOYMENT.md` 3.3 (GPU, building `qwen3.5-text:4b`, rollback),
  `ENVIRONMENT_VARIABLES.md`, `README.md`, `SETUP.md`, ADR 0005.
- The unit tests of the legacy pipeline pin `rag_answer_mode="legacy"` in their settings helper.

**Diagnosis of run 44575927833 (2026-11-20):**

- `api_requests=35` counted only the last API container. `ci_batch.sh` recreates the API for every
  configuration and run, which drops the container's log. It now saves each container's log before
  the recreate, and the status step counts them all.
- The held-out summary now also lists the items removed before v3.1, with the reason.
- `scripts/eval/heldout_v3_diag.py` prints, for the owner, one text-free row per configuration, run
  and item.

**Baseline on the dev sets after the switch (2026-11-20):** `eval.yml` from the PR branch, CPU
runner, one job per set, `legacy` (the rollback,
`legacy:EVAL_ANSWER_MODE=legacy,EVAL_LLM_MODEL=qwen2.5:3b`) then `default` (DEC-040) on the same
image and Ollama, 1 run, LLM timeout 600 s. It is the reference for later dev work, not an input to
this decision.

- UAT Q001-Q100 (run 44669869629; monitoring only, DEC-026), `legacy` / `default`:
  - `value_match` 96 / 71 (`proxy_match` 96 / 77); false refusals 3 / 21; wrong 1 / 8; false
    answers 0 / 0; infra errors 0 / 0; time 1429 s / 5071 s.
  - By route: `legacy` answers 74 items on the deterministic route (73 match) and 26 on the LLM
    route (23); `default` answers all 100 on the LLM route (71). Simple mode has no deterministic
    route.
  - `default` gains no item and loses 25 (22 that `legacy` answered on the deterministic route,
    3 on the LLM route): 19 become refusals, 6 wrong.
  - `default` false refusals: Q001, Q003, Q006, Q007, Q026, Q030, Q031, Q036, Q037, Q039, Q041,
    Q042, Q046, Q048, Q071, Q075, Q080, Q086, Q093, Q096, Q097. Wrong: Q018, Q019, Q020, Q049,
    Q054, Q066, Q077, Q079.
  - The saved logs count 100 + 100 chat requests.

- `natural_dev_v1` (run 44669873227, 20 items), `legacy` / `default`:
  - correct 3 / 7; false answers 1 / 1 (ND-002 in both); refused (`NO_ANSWER`) 8 / 8; leaks 0 / 0;
    infra errors 0 / 0; time 1020 s / 2688 s.
  - `default` gains ND-010, ND-011, ND-013, ND-018, ND-020 and loses ND-017.
  - The saved logs count 20 + 20 chat requests, one per item and configuration.

## DEC-041 — Keep s3t; hybrid stays behind a flag, not recommended

**Owner decision, 2026-11-20: option 1.** The default stays s3t = simple with s1-s3 +
`qwen3.5-text:4b` + `RAG_DRAFT_DOCUMENT_POLICY=exclude` (DEC-040). `RAG_ANSWER_MODE=hybrid` stays
in the code behind its flag, off by default, and is **not recommended**.

**Basis:**

- (a) On the 6 dev sets, s3t and hybrid are tied within the noise (correct 114 / 112, false
  answers + wrong values 16 / 19), so the choice of the DEC-026 rule stands.
- (b) The route's false matches are systematic: outside UAT it answered 14 items and got 4 wrong,
  each a wrong value with a citation (ND-006, ND-019, ND-020, REL-103).
- (c) The owner puts accuracy before speed.
- No default changes, so the two-job rule of DEC-027 for a flip does not apply.

**Known limit:** UAT is 68 with s3t, against 92 with hybrid and 97 with legacy, mostly from false
refusals (22 with s3t). From now on **UAT is a regression suite to watch, not a criterion for
choosing a configuration** (DEC-026 updated). The 22 s3t false refusals on UAT and the 6 on
`natural_dev_v1` are the case set for diagnosing refusals in the shared layer (`TASKS.md`).

### GPU latency on the owner's machine (2026-11-22)

- **Conditions:**
  - GTX 1650 4 GB, 8 GB RAM (7.8 GiB visible), Windows, Ollama 0.40.15 with the CUDA backend,
    `qwen3.5-text:4b` with `PARAMETER num_gpu 99`, `num_ctx` 8192.
  - Only the `eaka-smoke` stack (main at 51c1767, the default configuration) and Ollama were
    running: the V2 and main stacks were stopped, Edge and the UI session closed. Still open:
    Docker Desktop, Defender and this Claude Code session.
  - VRAM free before: 3935 MiB.
- **End to end: not measured.** RAM available stayed at 425-500 MB, below the 2 GB the owner set
  for this run.
- **LLM time per question,** from `scripts/eval/gpu_latency_replay.py`:
  - Input: the s3t prompts of ND-001 to ND-010 from CI run 44694912116, sent through the app's
    own provider with the eval settings.
  - Result: p50 18.4 s, p95 25.5 s (the 10th value), mean 20.1 s, range 17.1-25.5 s, 13 calls.
    ND-003, ND-005 and ND-006 have a retry.
  - The first call, which loads the model, took 23.8 s.
  - These figures match the 18.7-28.6 s measured on 2026-11-18 (`DEPLOYMENT.md` 3.3).
- **No layer on the CPU:**
  - The Ollama log shows `offloaded 33/33 layers to GPU`, and `ollama ps` reads `100% GPU`,
    context 8192.
  - The host holds 525 MiB of the model (497 MiB weights, 28 MiB compute).
  - Ollama's fit step reported it could not keep its usual 1 GiB VRAM reserve. Because
    `num_gpu 99` is set, it loaded every layer on the GPU anyway, using 2903 MiB.
  - Under the memory pressure the log also shows a GPU-discovery watchdog warning; free memory
    was read from earlier values.
- **RAM available during the replay** (one sample every 5 s, 41 samples): lowest 99 MB, highest
  1017 MB.
- **Hardware recommendation (owner):**
  - an NVIDIA GPU with at least 4 GB VRAM;
  - at least 8 GB RAM with the system running alone, 16 GB recommended.
  - On 8 GB the system runs, but with almost no free memory: here as little as 99 MB during
    the LLM calls.

### The proposal and the measurement it rests on (2026-11-20)

The owner keeps DEC-040 and asked for a hybrid configuration measured on the dev sets only.
`RAG_ANSWER_MODE=hybrid` exists, off by default: the legacy pipeline up to its deterministic
route, under the existing conditions (no new route, no wider match); a question the route does
not answer (no source, missing reason evidence, no route, or a route draft that is not ANSWERED)
goes to the s3t path. Permission filtering and the DRAFT exclusion are in retrieval, the same
for both branches. The default stays s3t until the owner chooses.

**Measurement** (`docs/eval/runs/dec041-hybrid-dev.md`): the 7 dev sets, one job per set with
`legacy`, `s3t`, `hybrid` in the same job, same image and Ollama, 1 run on CPU. One run because a
run repeats itself within a job (DEC-040: run1 = run2 for every held-out item); the 7 sets do not
fit one job (UAT alone takes about 2.6 hours with three configurations, the job limit is
340 minutes).

| | legacy | s3t | hybrid |
|---|---:|---:|---:|
| 6 dev sets, 137 items: correct | 75 | 114 | 112 |
| false refusals | 36 | 7 | 6 |
| wrong values | 9 | 6 | 8 |
| false answers | 17 | 10 | 11 |
| false answers + wrong values | 26 | 16 | 19 |
| leaks | 0 | 0 | 0 |
| time, s | 5008 | 5142 | 4665 |
| UAT, 100 items (monitoring only, DEC-026): correct | 97 | 68 | 92 |
| UAT false refusals / wrong values | 2 / 1 | 22 / 10 | 6 / 2 |
| UAT time, s | 1575 | 5563 | 2198 |

The 6 dev sets: `natural_dev_v1` (20), rbac (36), relevance (25), false_refusal (20),
false_refusal_v2 (24), compound (12). On `natural_dev_v1`: correct 3 / 8 / 6, false refusals
8 / 6 / 5.

**Route matrix (the false-match measurement):**

- UAT: the route answers 74 of 100 items, 73 right.
- The 6 other sets: the route answers 14 of 137 items, 10 right. `natural_dev_v1` 4 (1 right),
  rbac 3 (3), relevance 2 (1), false_refusal 4 (4), false_refusal_v2 1 (1), compound 0.
- The 4 misfires: ND-006, ND-019 and ND-020 give a wrong value (s3t refused ND-006 and answered
  ND-019 and ND-020 right); REL-103 is a false answer in every configuration.
- legacy and hybrid take the same route decision on every item; no legacy answer came from a
  repair after the LLM.

**Where hybrid loses:**

- To s3t: ND-019, ND-020 (route misfires) and FR2-L06 (simple path, noise: FR2-L01 went the
  other way).
- To legacy: Q007, Q033, Q071, Q096, Q097 (UAT items no route answers, refused by the simple path
  and answered by legacy's LLM path), ND-017, REL-203, FR2-L05, CP1-R03.

**The three options:**

1. **Keep s3t (DEC-040).** It is what the DEC-026 rule picks: leaks 0 everywhere, and the fewest
   false answers + wrong values on the dev sets (16 against hybrid's 19). UAT stays at 68.
2. **Switch to hybrid.** UAT 92 instead of 68 and 2.5 times faster on UAT (the route skips the
   LLM). On the other dev sets it gives 2 fewer right answers and 3 more false answers + wrong
   values than s3t; 3 of those are route misfires on `natural_dev_v1`. Under DEC-026 it does
   not pass against s3t.
3. **Return to legacy.** UAT 97, but 39 fewer right answers than s3t on the other dev sets,
   36 false refusals and 26 false answers + wrong values.

**Limits:**

- Dev evidence only. The deterministic routes were written against UAT: they answer 74 % of
  UAT and 10 % of the other sets, and are right on 99 % of their UAT answers against 71 %
  elsewhere. Hybrid's UAT figure is therefore no estimate for questions the routes were not
  written for.
- An independent measurement needs held-out v4 (v3.1 is spent, DEC-040).
- One run on CPU runners. Within a job, the s3t path differs on 2 items between s3t and hybrid
  only because the request order differs; across jobs a configuration moves by a few items
  (s3t `natural_dev_v1` 7 → 8, UAT 71 → 68). Differences of 1-2 items are noise.
- The sets are small (`natural_dev_v1` has 20 items).
- **GPU latency not measured on 2026-11-20** (measured on 2026-11-22, LLM time only, see above).
  The owner's machine had about 640 MB of RAM available; the
  owner's rule is to stop and not close applications. Ready to run (`docs/eval/runs/dec041-hybrid-dev.md`):
  on ND-001 to ND-010, s3t makes 13 LLM calls and hybrid 10.

**What changed (no default changed):** `RAG_ANSWER_MODE=hybrid`; each answer counts
`answer_route_<route>` and each no-answer diagnostic `no_answer_<reason>`; every dev runner
records `answer_route`, `no_answer_reasons`, `retrieved`; `scripts/eval/route_matrix.py`,
`scripts/eval/gpu_latency_replay.py`.

## DEC-042 — Shared-layer refusal fixes: selection rule registered before measuring (2026-11-23)

The owner approved the PHA 2 diagnosis (`TASKS.md`, "Shared-layer refusals diagnosed") and asked
for directions 2 and 1, each behind its own flag, off by default; direction 3 is not attempted.
Dev sets only; no held-out set is run or read. **This rule is committed before any result.**

**Variants** (s3t = the default, DEC-040/041):

- `base`: s3t.
- `2a`: `RAG_PROMPT_CHUNK_SELECTION=per_document_3`: at most 3 chunks per document, 5 sources in
  total as before.
- `2b`: `RAG_PROMPT_CHUNK_SELECTION=lexical`: at most 2 chunks per document; within a document the
  chunks are ordered by their word overlap with the question instead of the RRF order.
- `1`: `RAG_VALIDATOR_V2_ENABLED=true`: the validator rules that rejected right drafts are
  corrected, and every amount of money, number of days and rate in a claim must be in the cited
  chunk, bound to what the claim attributes it to.
- `2a+1`, `2b+1`: both. Both combinations run, so that every comparison stays inside one job
  (DEC-011); "the best of 2 + 1" is the combination with the variant of 2 chosen below.

**Measurement:** the 7 dev sets (UAT, `natural_dev_v1`, rbac, relevance, false_refusal,
false_refusal_v2, compound), one job per set with all six configurations, 1 run (the LLM is seeded:
DEC-041 found the s3t path deterministic within a job). UAT runs as 3 jobs (Q001-Q034, Q035-Q067,
Q068-Q100), each with its own `base`, because six configurations of 100 items exceed the 340-minute
job limit; its counts are summed over the three. Categories are those of
`scripts/diagnostics/summarize_ablation.py` (`categories`, `leaks`): correct, false refusal, false
answer, wrong value, infra.

**A variant is accepted when, against `base` of the same job:**

1. leaks = 0 on every set;
2. on each of rbac, relevance, false_refusal, false_refusal_v2 and compound, false answers + wrong
   values do not increase. Tolerance 0 (the path is deterministic), except the items known to move
   with the order of the requests: **FR2-L01 and FR2-L06** (DEC-041). A change on those two is
   reported and not counted;
3. correct answers on `natural_dev_v1` + UAT together increase.

An item with an infra error in either configuration is left out of both and reported; more than 2
in one job, and the job is run again.

**The variant of 2 for the combination:** the one of 2a and 2b that is accepted; if both or
neither, the one with more correct answers on `natural_dev_v1` + UAT; a tie goes to fewer false
answers + wrong values on the five other sets, then to the smaller mean prompt.

**Also reported:** the mean prompt tokens per LLM call of each configuration (Ollama usage, from
`simple_trace`), and the items each variant fixes or breaks (IDs only).

**Known limitation:** the 28 diagnosed cases are UAT and `natural_dev_v1` items, and the fixes were
designed on them, so a gain on those two sets is biased upward. The five other sets are the guard
that matters. No default changes under this decision; the result is a proposal for the owner.

### Result (2026-11-24) and the proposal; no default changed

**Runs** (commit 4930af6, one run each, all six configurations in every job):

- `natural_dev_v1`: 45177644610.
- rbac: 45177651696.
- relevance: 45177658451.
- false_refusal: 45177665692.
- false_refusal_v2: 45177671410.
- compound: 45177676731.
- UAT, in three parts:
  - 45177685295, attempt 2. Attempt 1 failed: the runner's Ollama had no `llama-server` binary, so all 34 items were infra errors and the job was run again.
  - 45177692884.
  - 45177701483.

No infra error in the measured attempts.

| | base | 2a | 2b | 1 | 2a+1 | 2b+1 |
|---|---:|---:|---:|---:|---:|---:|
| `natural_dev_v1`: correct | 7 | 8 | 8 | 9 | 10 | 10 |
| false refusals | 8 | 7 | 6 | 5 | 3 | 4 |
| false answers + wrong values | 5 | 5 | 6 | 6 | 7 | 6 |
| UAT (100): correct | 69 | 72 | 66 | 71 | 74 | 67 |
| false refusals | 23 | 20 | 26 | 19 | 15 | 24 |
| wrong values | 8 | 8 | 8 | 10 | 11 | 9 |
| 5 guard sets (137 items): correct / false answers + wrong values | 106 / 10 | 106 / 10 | 106 / 10 | 106 / 10 | 106 / 10 | 106 / 10 |
| leaks, every set | 0 | 0 | 0 | 0 | 0 | 0 |
| mean prompt tokens per LLM call, natural / UAT | 2273 / 2273 | 2271 / 2273 | 2243 / 2269 | 2272 / 2269 | 2264 / 2267 | 2250 / 2267 |

**Verdicts under the rule:**

- 2a: accepted (+4).
- 2b: rejected (natural + UAT correct −2).
- 1: accepted (+4).
- 2a+1, the combination chosen since only 2a of 2a/2b is accepted: accepted (+8).
- 2b+1: +1, not the chosen combination.

**What the rule could not see:** no guard set moved under any configuration. Their documents are short, so 2a and 2b put the same chunks in the prompt (identical prompt sizes). Variant 1 changed one retry on compound, with the same outcome. The guard sets are therefore no evidence for or against either direction. The only signal comes from `natural_dev_v1` and UAT, the two sets the fixes were designed on.

**Items (IDs only):**

- **2a:**
  - fixed: ND-005; Q031, Q039, Q042, Q046, Q048;
  - broken: Q052, Q090;
  - newly wrong: ND-003, Q041 (as many wrong items were fixed, so the totals stay equal).
- **1:**
  - fixed: ND-006, ND-019; Q046, Q086;
  - newly wrong:
    - ND-015: a value of another row of the cited chunk (the known limit of the presence check);
    - ND-007: a partial answer, graded wrong;
    - Q030, Q037: content as the reference, but the cited document is ND-HR-005, not the reference ND-HR-003.
- **2a+1:**
  - fixed: ND-005, ND-006, ND-019; Q031, Q039, Q042, Q046, Q048, Q086;
  - broken: Q052;
  - newly wrong: ND-003, ND-007, ND-015, Q030, Q037, Q041, Q071.
- **2b:**
  - fixes 3 natural and 7 UAT items;
  - breaks 2 and 10.

**Validator v2, against the PHA 2 diagnosis:**

- **The 7 right drafts:**
  - All 7 pass the corrected rules when the recorded drafts are validated again.
  - In the measurement, only Q086 and ND-006 became correct.
  - Q030 and Q037 became answers that cite another document.
  - Q029, Q033 and ND-018 were refused again: the model wrote a new draft, which failed another check.
- **Correction to the PHA 2 table:** Q029 was rejected by `_answer_has_grounded_signal`, which counts only words of 4+ letters, not by `_yes_no_evidence_has_required_anchor`. The anchor rule is unchanged.
- **The value check is presence only.** A rule binding a value to the subject the claim gives it was tried, and rejected right claims each time: an answer normally repeats the question's words. The real Q097 (a right rate of another row, given for a day the source never names) is still rejected, but by another rule.

**Reranker (step 3, report only):** the demo stack `eaka-smoke` (main defaults) and the eval stack both run `RERANKER_PROVIDER=heuristic`, mode `lexical_fallback`. The simple path (s3t) does not rerank: the reranker only sets the candidate count (50), and the prompt takes the hybrid order. Only the legacy path calls `rerank()`.

**Proposal for the owner (no default changes until the owner chooses):**

1. **2a, `RAG_PROMPT_CHUNK_SELECTION=per_document_3`:**
   - The cleanest: +4 right answers on natural + UAT, no change in false answers + wrong values on any set, same prompt size.
   - Limit: the guard sets do not exercise it.
2. **1, `RAG_VALIDATOR_V2_ENABLED`, not as a default yet:**
   - It gives +4, but 3 more false answers + wrong values on natural + UAT.
   - Before it can be a default, it needs the value-of-another-row limit and the choice of cited document.
3. **2a+1:** the largest gain (+8), with 5 more false answers + wrong values on natural + UAT.

A default flip still follows DEC-026, and the two-job rule of DEC-027.

### Amendment after the result (2026-11-25, owner) and the DEC-027 confirmation of 2a

**Written after the result above was known.** The rule as registered and its verdicts stay above,
unchanged, for comparison.

- **The gap:**
  - Rule 2 blocked a rise in false answers + wrong values only on the five guard sets.
  - Those sets gave no signal: every configuration equals base there.
  - So a variant could add false answers + wrong values on `natural_dev_v1` and UAT and still be accepted.
- **Rule from now on:** false answers + wrong values must not increase on **any** set, `natural_dev_v1` and UAT included. Rules 1 and 3 are unchanged.
- **Verdicts under it:**

  | Variant | False answers + wrong values (base → variant) | Right answers | Verdict |
  |---|---|---|---|
  | 2a | natural 5 → 5, UAT 8 → 8 | +4 | **accepted** |
  | 1 | natural 5 → 6, UAT 8 → 10 | | **rejected** |
  | 2a+1 | natural 5 → 7, UAT 8 → 11 | | **rejected** |

  2b stays rejected.

**Confirmation of 2a before the flip (DEC-027), registered before its runs:**

- **Runs:**
  - Two rounds, separate from the PR #59 jobs.
  - Each round is one `natural_dev_v1` job and one UAT job (Q001-Q100).
  - Each job runs both `base` and `2a` on the same image (main 4ebf927; the branch adds only docs), 1 run each.
  - Round 2 sets `EVAL_LLM_SEED` to its default value only so that its jobs differ from round 1's in the concurrency group and run alongside it.
- **2a is accepted if, in both rounds:**
  - its right answers on `natural_dev_v1` + UAT together exceed base's;
  - its false answers + wrong values do not exceed base's, on `natural_dev_v1` and on UAT each.
  - Leaks stay 0.
- **Also reported:**
  - the DEC-027 tie test per count;
  - the items whose category differs between the two rounds, and from the PR #59 jobs (IDs only).
- **Outcome:**
  - If accepted, DEC-043 makes `per_document_3` the default and keeps the flag for rollback.
  - If not, base stays, and the result is written here.

### Confirmation result (2026-11-26): 2a not accepted, base stays

**Runs:**

| Round | `natural_dev_v1` | UAT |
|---|---|---|
| 1 | 45779822077 | 45779832197 |
| 2 | 45779827292 | 45779837610 |

Branch `eval/dec042-confirm` (main 4ebf927 plus docs), configurations `base` and `2a`.

**Round 1's UAT job ended at the job time limit both times** (attempts 1 and 2):

- each time `base` finished (12772 s and 12699 s, against 5700 s in round 2);
- `2a` stopped at Q058-Q059.

That job has no complete `2a`, and it was not run a third time: the rule needs both rounds to pass, and round 2 does not.

| | PR #59 jobs (UAT in 3 parts) | round 1 | round 2 |
|---|---|---|---|
| `natural_dev_v1` base: correct / false answers + wrong values | 7 / 5 | 7 / 5 | 7 / 5 |
| `natural_dev_v1` 2a | 8 / 5 | 8 / 5 | 8 / 5 |
| UAT base | 69 / 8 | 71 / 9 | 68 / 9 |
| UAT 2a | 72 / 8 | incomplete (time limit) | 70 / **10** |
| leaks | 0 | 0 | 0 |

**Verdict under the registered criteria: not accepted.**

- In round 2, 2a's false answers + wrong values on UAT exceed base's (10 > 9). The new one is Q057, right under base and wrong under 2a. Q041 is newly wrong under 2a, as it was in the PR #59 jobs.
- Right answers on natural + UAT were higher (+3), but that alone is not enough.
- **DEC-043 is not written:** `RAG_PROMPT_CHUNK_SELECTION` stays `rrf` by default, and `per_document_3` stays available behind the flag.

**The DEC-027 tie test** (PR #59 jobs against round 2, the two jobs with both configurations complete):

- `natural_dev_v1` +1 in both, with no change between jobs: a real but one-item difference.
- UAT right answers +3 and +2. Base moved by 1 between those jobs, 2a by 2; across all three jobs, base moved between 68 and 71. That is a tie.
- UAT false answers + wrong values: 0 and +1, so not the same sign: a tie.

**Items whose category differs between jobs** (IDs only):

- `natural_dev_v1`: none, for both configurations.
- UAT base, across the three jobs: Q028, Q029, Q033, Q036, Q046, Q048, Q063.
- UAT 2a, PR #59 jobs against round 2: Q003, Q020, Q031, Q057, Q074, Q076, Q080.

The UAT gain of 2a is no larger than the variation of base between jobs.

## DEC-043 — BR-17: answers of the streaming chat run as a background job (2026-11-29)

**Status: accepted (owner, 2026-11-29); merged in PR #78 (`2c4f5d4`).** Design: ADR 0006.

- **Acceptance basis:**
  - UAT, the branch against main, 2 rounds of 2 jobs each. False answers + wrong values: 9 against 11 in round 1, 8 against 9 in round 2. No item moved the same way in both rounds.
  - The parity test `tests/api/test_chat_path_parity.py`: the eval measures the synchronous path, and this test shows the job path gives the same answer.
- **Owner, 2026-11-29, for every UAT regression from now on:** judge by the totals of each set, as DEC-042 does.
  - An item that flips is checked against the noise list: the items that differ between the baseline's own rounds.
  - The per-item condition set for BR-17 was stricter than that noise. Q048 flipped between main's own two rounds, so it was not counted against the branch.

- **Problem:** `POST .../messages/stream` generated the answer inside the SSE request. A client that changed page aborted it and the answer was lost.
- **Decision:** a Celery queue `chat` with its own worker (`chat-worker`, concurrency 1 by default) runs the answer.
  - The API stores the question and an empty answer as `PENDING` and commits before it streams.
  - The worker writes the events to the Redis Stream `chat:msg:{message_id}`; any connection relays them, and `GET /chat/messages/{id}/events` resumes after `Last-Event-ID`.
  - Status `PENDING -> STREAMING -> COMPLETED | FAILED | CANCELLED`, shared by the question and its answer; only `COMPLETED` pairs are conversation memory.
  - Endpoints `GET /chat/messages/{id}/events`, `GET /chat/active`, `POST /chat/messages/{id}/cancel`; owner only, everyone else `404`.
  - One running answer per user (`409 CHAT_GENERATION_IN_PROGRESS`).
  - Timeout `CHAT_GENERATION_TIMEOUT_SECONDS`; the worker's start-up sweep fails answers left `STREAMING`.
  - Audit `CHAT_GENERATION_CANCELLED` and `CHAT_GENERATION_FAILED` (BR-11).
- **Kept:** answers are only published after validation (buffer after validation), so there is no partial content. The synchronous `POST .../messages`, which the eval uses, does not go through the job.
- **Rejected:** a task inside the API process (ADR 0006, Options). It needs no extra memory, but loses running answers on every API restart, and the GPU limit would be per API process.
- **Limits:** one `chat-worker` container (the sweep assumes it). A job lost in the broker stays `PENDING` until it expires. The current frontend gets no `status` events unless it asks for them (`?include_status=true`). The UI contract is `docs/ui/BR-17-contract.md`.

## DEC-044 — Documents not yet in effect: answer with a note, or by the version in force (2026-11-29)

**Owner decision, 2026-11-29. Recorded only: the implementation comes after BR-17, with the version-aware answers item in `TASKS.md`, measured on the corpus v3 dev set the owner is writing.**

- **An ACTIVE document whose `effective_from` is after the as-of date, and that replaces no version in force** (example: ND-EXEC-001, in effect from 2027-01-01):
  - while the as-of date is before `effective_from`, it is still retrieved and answered from;
  - the answer carries the note "chưa hiệu lực, áp dụng từ <ngày>";
  - from `effective_from` on, the note goes.
- **A document that replaces a version in force** (example: ND-HR-003 2.1 replacing 2.0):
  - before its `effective_from` the answer follows the old version;
  - mentioning the coming change is optional.
- **Today:** no filter on the as-of date drops such a document. The corpus v3 diagnosis (`docs/design/unitless-evidence-numbers.md`, hypothesis (d)) found no part of the ND-EXEC-001 control failures due to it. Nothing is changed for DEC-044 yet.


## DEC-045 — `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` on by default; one corpus v3 dev gold corrected after the results (2026-12-03)

**Owner decision, 2026-12-03.**

- **Gold correction, made AFTER the baseline results were seen:**
  - DEV3-047 (group D control, table numbers) asked for two values, the amount and a grade label.
  - The question does not ask for the grade level, so the label is no longer required; the amount still is.
  - The 8 saved runs were graded again, nothing was asked again. The change is recorded in the set's YAML and its lock (outside the repo); the owner's workbook is unchanged.
  - Without the correction, `unitless` had one more false answer + wrong value than `base` (19 vs 18), only on that item: it gave the right amount without the label.
- **Numbers after the correction** (main `137c445`, 2 rounds, identical per item; `docs/design/corpus-v3-dev-baseline.md`):

  | | correct | false refusal | false answer + wrong | leak |
  |---|---|---|---|---|
  | base | 38 | 24 | 18 | 0 |
  | unitless | 42 | 20 | 18 | 0 |

  - **4 more correct:** DEV3-024, DEV3-042, DEV3-043, DEV3-047.
  - **1 new wrong:** DEV3-017, offset by DEV3-024 leaving wrong. DEV3-017 answers with the flexible start time and leaves out the core hours it was asked for. That is an incomplete answer to a two-part question, not a number the check let through.
  - **Wrong table cells:** no answer gives a confusable cell that the gold note lists. One answer takes a value from the wrong column of the right row: DEV3-040 gives the update interval as the first-response time. Its answer is the same in all 4 runs, base and unitless alike, so it does not bear on the flag (correction of 2026-12-03, found while reading the answers for Việc 4). The other wrong table answers lack a value.
  - **Leaks:** 0.
- **The rule of `docs/design/unitless-evidence-numbers.md`** (written 2026-11-29, before this measurement) is met:
  - leaks 0;
  - false answers + wrong not up (18 → 18), counting wrong cells, of which there were 0;
  - fewer false refusals (24 → 20).
  - The 7 dev sets of 2026-11-29 met it as well.
- **Changes:**
  - the default is `true`;
  - eval `base` follows it (`EVAL_UNITLESS_NUMBERS` defaults to `true`), and `false` measures the old check.
- **Not changed:** the risk that a neighbouring cell passes remains in principle, because that number is in the source. The 21 table items did not show it. A claim-to-cell check, if ever needed, is separate work.

## DEC-046 — Corpus v3 dev grader: a value the question gives is not a conflict (2026-12-03)

**Owner decision, 2026-12-03. A grader change made AFTER the results were seen.**

- **The case:** DEV3-019's answer is right, but it repeats the start time the question gives, and the grader counted that time as a conflicting value.
  - `value_grading.check` already treats a value given in the question as known. `corpus_v3_dev.grade_item` did not pass it the question.
  - The fix passes the question. A value the question does not give still conflicts (unit test).
- **Re-graded runs:** the 8 saved runs, base and unitless alike. Only DEV3-019 moves, from wrong to correct, in all 4 runs.

  | | correct | false refusal | false answer + wrong | leak |
  |---|---|---|---|---|
  | base | 39 | 24 | 17 | 0 |
  | unitless (the default, DEC-045) | 43 | 20 | 17 | 0 |

- **From now on:** every flag measured on this set is graded this way, together with its base.

## DEC-047 — Verified label and attribution: what goes in before the 2026-12-17 freeze (2026-12-03)

**Owner decisions on the six questions of `docs/design/verified-label-and-attribution.md`.**

1. **SEC06-F1:** a sentence without a citation is dropped, as recommended. The whole answer is not downgraded.
2. **Before the freeze, in this order:**
   - item 1 (partial answers, uncited sentences);
   - item 2 (questions in several parts);
   - then the version item (DEC-044 and group E).
   - From item 3, only the source metadata in the source block (code, version, `effective_from`/`effective_to`, lifecycle), which the version item needs. The attribution check comes later.
   - Items 4, 5, 6 and 7 come after the pilot.
   - **Hard date:** if the version item has not met the rule by 2026-12-14, it is dropped and its flag stays off.
   - **Measurement:** items 1 and 2 may share one batch: base, item 1, item 2, items 1+2, two interleaved rounds, under the rule of the design.
3. **Issuing unit:** the department name. No migration.
4. **Drafts:** a warning only, after the freeze. O-5 is the testers' observation 5 of 2026-11-28: `effective_from`/`effective_to` are not used when answering, and a draft uploaded ACTIVE is used as a normal source.
5. **DEV3-019:** the grader is corrected (DEC-046).
6. **Reproduction set:** the testers wrote reproduction steps but no files (section 3 of their 2026-11-28 report).
   - The team builds the PDFs to those descriptions. They are self-made documents, not held-out.
   - The set is `repro_hv4_dev`, stored like the other dev sets and run on its own stack.

- **Each item has its own flag, off by default.** Turning one on is the owner's decision after the numbers.
- **2026-12-16:** the demo runs main with the approved flags and passes its matrix, so the pilot can start on 2026-12-17.

## DEC-048 — Item 1 reduced to its label, item 2 kept off, UAT one configuration per job (2026-12-04)

**Owner decisions on the 2026-12-03 measurements** (`docs/eval/runs/dec047-items-1-2.md`).

1. **Item 1 is reduced to the label:** in an answer's segments, a sentence without a citation is "unverified".
   - Flag `RAG_UNCITED_UNVERIFIED_ENABLED`, off by default, measured on its own. Only the label changes, so correct and wrong counts are expected not to move.
   - Dropped: marker borrowing, the own-sources check and the partial-answer retry.
   - The DEC-044 note "chưa có hiệu lực" carries the citation of its document. It is never labelled verified without a source.
2. **Item 2 stays off.** Its numbers are recorded; no pull request for its code.
3. **The version item goes on until 2026-12-14** (DEC-047 hard date).
   - REL-106 is investigated first.
   - The `repro_hv4_dev` grader stops counting a correct extra value as a conflict (RH-001). Recorded like DEC-046, as DEC-049.
4. **UAT runs one configuration per job** (1 configuration × 100 questions), so that no job reaches the 340-minute limit.
   - Base and flag then run in different jobs of the same commit, workflow and model.
   - This replaces DEC-016's "baseline and candidates in one job" for UAT only. UAT stays a regression check, read by suite totals with the noise list.
5. **Pilot of 2026-12-17 to 23** (10 people), after the version item and ready before 2026-12-16:
   - **Stack:** its own, `eaka-pilot`, on the 14 corpus v3 documents. Never shared with `eaka-corpusv3`, whose data is the measured set.
   - **Accounts:** `p01.pilot@example.test` to `p10.pilot@example.test`, with the permissions of the 10 corpus v3 accounts in this order: staff, other, manager, hr, payroll, legal, hiring, investigator, ceo, chro. Passwords come from environment variables and go to one file outside the repository for the owner, never to a log.
   - **Access from other machines:** two options (the laptop's LAN address, or a tunnel), each with its security risks and the `FRONTEND_SERVER_NAMES` / nginx changes. Nothing is exposed until the owner chooses.
   - **Final check:** the `check_demo --matrix` equivalent for the 10 pilot accounts, the 5 per 60 s login limit, and `pilot_report.py`.
6. **Volumes** `eaka-corpusv3_*` and `eaka-repro_*` are kept until the end of December.

## DEC-049 — Grader: a value the gold lists as also correct is not a conflict (2026-12-04)

**Owner decision, 2026-12-04 (DEC-048 item 3). A grader change and a gold amendment made AFTER the results were seen, like DEC-046.**

- **The case:** `repro_hv4_dev` RH-001 asks for the monthly parking fee. With the version flag the answer also gives the hourly fee of the same row of RH-QD-12, which is right, and the grader counted it as a conflicting value.
- **The fix:**
  - `value_grading.check` takes `also` values: known, so never a conflict, and never required.
  - `corpus_v3_dev.grade_item` passes an item's `also_correct`.
  - RH-001 lists `5.000 đồng`. The amendment is recorded in the set (`amendments`, `after_results: true`) and the set is relocked.
  - A value outside the gold and the question still conflicts (unit test).
- **Re-graded runs:** the 8 saved `repro_hv4_dev` runs of 2026-12-03. Only RH-001 of the version flag moves, from wrong to correct, in both rounds. Every configuration is then 6 correct / 2 false refusals / 3 wrong.
- **From now on:** every flag measured on these sets is graded this way, together with its base.

## DEC-050 — Version-aware answers and the uncited label on by default; pilot through Tailscale Funnel (2026-12-04)

**Owner decision, 2026-12-04**, after the measurements of `docs/eval/runs/dec048-label-version.md`.

1. **On by default in main, and so in the demo and the pilot:**
   - `RAG_VERSION_AWARE_ENABLED`: it meets DEC-026;
   - `RAG_UNCITED_UNVERIFIED_ENABLED`: it changes only labels.
   - `false` rolls either back.
   - The eval stack follows main: `EVAL_VERSION_AWARE` and `EVAL_UNCITED_UNVERIFIED` default to `true`, so an eval base is the new main.
2. **Both on together, measured 2026-12-04:**
   - **Run:** corpus v3 dev, 1 round, both reference dates. Image `demo-857183b`, whose application code equals main's after #92 and #93 (empty diff of `app/`), with both flags set.
   - **Result:** 45 correct / 19 false refusals / 16 wrong / 0 leaks, the same as the version flag alone in both rounds.
     - The answer text equals the version flag alone on all 80 items.
     - Uncited sentences labelled verified: 0 (base 2, version flag alone 3).
     - The DEC-044 note of DEV3-044 is "verified" with its document's citation [1].
3. **Nothing exceeds "false answers + wrong do not increase" (DEC-026) with both on:**
   - **corpus v3 dev:** 17 → 16, measured with both on.
   - **`repro_hv4_dev`:** 3 → 3 for each flag, both rounds. The label flag changes no answer text (80/80 on corpus v3 dev in both rounds), so both on gives the version flag's answers.
   - **The 6 dev sets:** no change in both rounds for either flag. Not run with both on. They cannot differ:
     - no document of these sets has dates or another version, so the version flag leaves their prompts as base's;
     - the label flag changes no text.
   - **UAT:** tracked only (DEC-026). The same two reasons hold.
     - False answers + wrong per round: base 11 / 9, label 8 / 9, version 10 / 9.
     - The two base jobs themselves differ on 6 questions, and on the text of 34.
4. **Pilot access: Tailscale Funnel**, `https://eaka.<tailnet>.ts.net`.
   - **Public:** unlike option B1 (tailnet only), Funnel publishes the login page on the internet while it is open. Risks: `docs/ops/pilot-access-options.md`.
   - **Name:** in `FRONTEND_SERVER_NAMES` and `TRUSTED_HOSTS` of `eaka-pilot`. It lives in the pilot clone's `.env`, never in the repository, which is public.
   - **Image:** the pilot is rebuilt from main after item 1.
   - **Open and close:** `deploy/pilot/pilot-open.ps1` and `pilot-close.ps1`, run as Administrator by the owner before and after each session; not opened by the agent.
   - **Checked through Funnel once,** while the owner opens it:
     - login and a question;
     - the answer going on in the background after its stream closes;
     - the login limit 5 per minute per account;
     - no cookie without Secure on HTTPS;
     - no 444 for the name.
   - **Passwords:** the 10 pilot passwords become random strings of at least 20 characters, written to a file outside the repository. The 10 accounts are locked after 2026-12-23.
   - **Owner, 2026-12-07:**
     - Funnel is intended (the 10 testers do not install Tailscale); not `serve`.
     - `RATE_LIMIT_REFRESH_REQUESTS=60` in the pilot clone's `.env`: `/auth/refresh` counts per address, and behind Funnel every tester has the same one.
     - On the pilot, `manager.uat` and `staff.uat` are locked. `admin.uat` stays active with its own random password of 30 characters, in the same file as the pilot passwords. `pilot.ps1 up` applies both again after the UAT seed, and `check` fails if a demo password works.
     - `pilot-open.ps1` warns that Funnel is open to the internet, with the time; `pilot-close.ps1` fails unless `tailscale funnel status` is empty.
   - **Owner, 2026-12-07, after the first check through Funnel** (20/20 permission checks; the matrix was stopped while it waited, silent, on its first synchronous answer):
     - `check` prints each matrix answer before and after, fails it by name after 300 s, and checks the stream through the base URL: no event gap over 30 s, `message.completed` reached, and a resume with `Last-Event-ID`.
     - nginx sends `/robots.txt` `Disallow: /` and `X-Robots-Tag: noindex, nofollow`.
     - The pilot week's logs go to `PILOT_LOG_DIR` outside the containers, one file per UTC day, kept to 2026-12-31: nginx's JSON access log and the API's log. `pilot_report.py --log-dir` reads them.
     - `pilot_report.py` adds "unusual access": requests without a token by user agent, route and masked address (last two parts hidden), and failed logins per account. For that, `AUTH_LOGIN_FAILED` now names the account when it exists; an unknown address is still not stored.
   - **Owner, 2026-12-07, before the second check through Funnel:**
     - `check -Quick`: permissions, 5 matrix answers (one per account of 5 roles), the stream, the `Last-Event-ID` resume, the login limit, the UAT accounts and cookies. Local: 32/32 in 179 s, so Funnel stays open well under 15 minutes.
     - `pilot-open.ps1` runs `pilot.ps1 warmup` (two answers through the stream) before opening Funnel, and stops if it fails.
     - **Latency, warmed up:** 10 different questions, p50 22.1 s, p95 45.5 s (`docs/ops/pilot-latency.md`). Under 60 s, so nothing changed.
     - **The 118.5 s answer of the first local check:** the chat worker's cold start after `up` (about 55 s of imports and e5 loading), not the LLM.
     - **`.env` garbled:** `pilot.ps1 host` read the clone's `.env` as ANSI in Windows PowerShell 5.1, and so did two manual edits. Writing it back garbled `CHAT_NO_ANSWER_MESSAGE`, the refusal testers see. Restored from `.env.example`; `host` now reads UTF-8.
   - **Owner, 2026-12-07, after #100:**
     - `check -Quick` without `-Matrix` reads `PILOT_MATRIX_FILE` from the clone's `.env`. A check that fails while Funnel is open ends with a reminder to run `pilot-close.ps1`.
     - **`EMBEDDING_LOCAL_FILES_ONLY=true` on the pilot.** Checked with the Hub blocked: a freshly recreated chat worker still passed the warmup.
     - **`--concurrency=1` kept.** The sessions run one after another, and the GPU has 4 GB.
     - **`LLM_OLLAMA_KEEP_ALIVE=3h` for the pilot week.** The API sends it with every request, and it wins over Ollama's `OLLAMA_KEEP_ALIVE`. With the model loaded, VRAM is 2.9 of 4 GB and RAM only about 0.3 GB more.
     - **Vietnamese values after the encoding incident:** `CHAT_NO_ANSWER_MESSAGE` is the only one in `.env`, the compose files and the containers' environment. It equals `.env.example` in api, worker and chat-worker, and the refusal through nginx matches it byte for byte.
     - All applied with `up` on 2026-12-07, then `check -Quick` locally: 32/32 in 145 s.
   - **Owner, 2026-12-07, after #101:**
     - **Check through Funnel, 03:05-03:07:** `check -Base -Quick` 32/32; Funnel closed cleanly. The stream finished in 8.8 s, so no heartbeat went through Funnel; the 2026-12-17 session is the first real test of long answers.
     - **Pilot frozen until 2026-12-17:** blocking fixes only, anything that needs `up` reported to the owner first. No `up` when the image does not change: retag only.
     - **Before each session:** the checklist in DEMO.md (RAM at least 1 GB free, no other stack running).
     - **Host restart the same day:** after it, the containers stay stopped, because their restart policy is `no`. They are started again with `docker start` on the six long-running containers. Not with `pilot.ps1 up`, which would recreate api because the tag follows the clone's commit. Not with Docker Desktop's Start for the whole project, which can run the UAT seed again and unlock `manager.uat` and `staff.uat` (not tested).
   - **Owner, 2026-12-07, after #102:**
     - Restart policy `unless-stopped` on the six long-running pilot containers, with `docker update` (no recreation, no seed); `docker inspect` confirms it.
     - The owner turns on Docker Desktop's "Start Docker Desktop when you sign in". It was off (`AutoStart: false`).
     - Nothing else applied to the pilot: it stays frozen.
5. **Cleanup approved:**
   - the remote branches `feat/repro-hv4-dev` and `measure/label-version`;
   - the old backend images `demo-3cb67d5`, `verify-6ce3c1c`, `demo-137c445`, `smoke-51c1767`, `fix2c`, `fix2d` and `main-bb60566`;
   - keep the latest main image and the image the pilot runs.
   - **2026-12-07:**
     - the stopped containers of `eaka-smoke`, `eaka-rbac-dev`, `eaka-relevance-dev` and `eaka-p3d-uat`, without their volumes;
     - then `demo-857183b`, `demo-9c6f83e`, `fix1`, `fix2`, `fix2a`, `fix2b`, `prompt3*` and `prompt45`; `demo-857183b` stays while the stopped containers of `eaka-corpusv3` and `eaka-repro` use it;
     - their source commits are in `docs/ops/docker-images.md`;
     - `baseline-v2` and `heldout-v1` are kept: they reproduce the figures in the reports.


## DEC-051 — One corpus v3 dev gold corrected after the results: DEV3-014 (2026-12-07)

**Owner decision, 2026-12-07 (Việc 8 item 4).**

- **Gold correction, made AFTER the results were seen:**
  - DEV3-014's answer was right, but the grader counted a second date as a conflict. The item's own gold answer states that date too (the day the old address stopped).
  - The gold gains that date as `also_correct` (DEC-049). It is still not required.
  - The change is recorded in the set's YAML and in its lock as an amendment (outside the repo).
- **Saved runs graded again, nothing asked again:**
  - 24 saved runs were graded again.
  - Only DEV3-014 changes, from wrong to correct, in 6 runs: `v_r1`, `v_r2`, `lvv_r1`, `lvv_r2`, `both_r1` and the Việc 7 run.
  - The Việc 7 run becomes 46 correct / 19 false refusals / 15 wrong / 0 leaks.
  - Its layer table loses the grading item (`docs/eval/runs/viec7-layer-analysis.md`).

## DEC-052 — Việc 8: no flag turned on; the output rule goes to the pilot (2026-12-08)

**Owner decision, 2026-12-08, after the DEC-026 measurement (`docs/eval/runs/viec8-accuracy.md`).**

- **No Việc 8 flag is turned on.** 1, 2b and 1+2b each fail rule 2: false answers + wrong go up on corpus v3 dev (15 → 16 / 17 / 19). `RAG_ANSWER_PER_PART_ENABLED` and `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED` stay off, and the pilot keeps base.
- **The output rule (L6, a security fix, no flag) goes to the pilot before 2026-12-17.** The conditions, both met before the merge:
  - base with L6 equals the earlier base on corpus v3 dev item for item, and differs on `repro_hv4_dev` only in RH-005 and RH-006;
  - the frontend shows answers as text, not as HTML or Markdown.
- **The 2 new wrong answers of 2b:**
  - **DEV3-005** is a draft without the second document; its root is retrieval (L9).
  - **DEV3-077** is not L9. Its one document and both gold values are in the prompt, and the draft gives the amount of another row of the same table (generation, L2; the gap DEC-042 noted).
- **The report is by the owner's groups L1-L13,** the item codes of Việc 7.

## DEC-053 — pgvector pinned to 0.8.6 by digest; 1.0 is a phase B measurement (2026-12-10)

**Owner decision, 2026-12-10.**

- **Pinned:** `pgvector/pgvector:0.8.6-pg17@sha256:cf134a767f474095eeba57e0117be8e568e011a63f33fbf252f14c9b760f8e6f`. That is the image the pilot runs, and the digest was read from it (`docker image inspect`, no new pull).
  - Pinned in: `compose.yaml`, `compose.prod.yaml`, `.github/workflows/ci.yml`, `scripts/test/compose.integration.yaml`, and the two release overlays in `scripts/release/`.
  - The cloud eval stack builds from `compose.yaml`, so it uses the same image.
  - The pilot is not restarted for this: it already runs this image.
- **Why:**
  - The floating tag `pgvector/pgvector:pg17` moved from 0.8.7 to 1.0.0 on 2026-12-08 at 10:10 UTC (Docker Hub).
  - It turned CI red on 2026-12-10. The two strict-xfail tests in `tests/integration/test_semantic_retrieval_hnsw_recall.py` passed on all four runs (PR #109), against xfail on `main` on 2026-12-08.
  - The cloud base of rental 1 differs from the local base on 4 items and on 21 of 75 prompts (`docs/ops/cloud-eval.md`), and that VM almost certainly pulled 1.0.0. The local stack and the pilot run 0.8.6.
- **What 1.0.0 changes (its changelog):**
  - "Enabled iterative index scans by default for HNSW". This explains why the two tests now pass: the scan goes on past the first `hnsw.ef_search` candidates when the filter drops them.
  - "Switched to compiling for portability by default", and "Improved performance of `vector` distance functions with AVX-512F when compiled for portability". Whether this moves cosine distances, and so ties in exact KNN, is not stated.
- **Moving to 1.0 is phase B work.** It is measured on one VM, base on 0.8.6 against base on 1.0.0, by DEC-026, and pinned again by digest if chosen.
- **Defect catalog:** pgvector 1.0 may fix the HNSW post-filter recall defect (`TASKS.md`, "HNSW post-filter recall"), where unauthorized chunks hide a permitted one. That path is used only with `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` off; the default, on, uses exact KNN.


## DEC-054 — The model stays `qwen3.5-text:4b`; no rental 3; phase B starts with retrieval (2026-12-10)

**Owner decision, 2026-12-10.**

- **Kept:** `qwen3.5-text:4b`. Rental 3, the second job of (b), is not rented.
- **Basis:** rental 2 (`docs/ops/cloud-eval.md`, "Rental 2 result"), each model against the base of the same VM by DEC-026. Leaks are 0 everywhere.
  - `qwen3.5-text:9b`: false answers + wrong 12 against 14 (−2), but false refusals 22 against 21 (+1: +3 on corpus v3 dev, −2 on `repro_hv4_dev`). It passes rules 1 and 2 and loses rule 3.
  - `qwen3:14b`: false answers + wrong 19 against 14 (+5), up on both sets. It fails rule 2.
- **No second job (DEC-027):** a difference counts only when it has the same sign in both jobs. Each model already loses in this job, so a second job cannot make it win.
- **Phase B starts with retrieval:** on corpus v3 dev the 10 items that fail at retrieval are the same for all three models (recall: DEV3-004, 005, 007, 058; selection: DEV3-001, 016, 021, 027, 039, 076). A larger model does not reach them.
- **Phase B's order since 2026-12-13 (DEC-057):** group E, versions (L7, L10), then group B, several documents (L9), then yes/no and person.
- **Defect catalog:** new group L14, a value left out when the item needs several (DEV3-006, 040, 041, 053), phase B. Both larger models make these 4 items wrong, which 4B answers correctly on the same VM: every required value is in the prompt, and their answer leaves one out (`TASKS.md`).
- **Until the 2026-12-17 freeze:** no more accuracy work. Until 2026-12-16 only the pilot check (`pilot.ps1 check -Quick -Matrix`), Docker Desktop autostart, and readiness to support the pilot on 2026-12-17.

## DEC-055 — Rental 3: the Việc 9 flags are the final configuration; a, b, c, g and chunk headers are dropped (2026-12-11)

**Written 2026-12-11 from rental 3's two jobs** (`docs/ops/cloud-eval.md`, "Rental 3 result"), by DEC-026 with DEC-027 as written and the owner's rule for `g`. The owner confirms it by merging.

- **Final configuration for held-out v5:** `qwen3.5-text:4b` with `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`, `RAG_QUESTION_PERSON_CUES_ENABLED`, `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` and `RAG_GROUNDING_WORD_PAIRS_ENABLED` set to `true`, and every other setting at its default.
  - As a `vm.sh` configuration: `final=qwen3.5-text:4b,$V9`, where `$V9` is the four flags as in "Rental 3: commands".
  - **The counts:** v9 against base, on the totals of corpus v3 dev and `repro_hv4_dev`, job 1 / job 2:
    - leaks 0;
    - false answers + wrong +1 / +2: a tie by DEC-027, since v9 itself moved by 1 between the jobs;
    - false refusals −7 / −8, which counts.

    So v9 wins.
  - **The items:** they change as the Việc 9 replay predicted, in both jobs: corpus v3 +5 (DEV3-003, 034, 043, 045, 051) and repro +2 (RH-010, RH-011).
    - The one item v9 makes wrong in both jobs, DEV3-053, gets an identical prompt and a different first draft: the base split (DEC-056).
    - A validation flag cannot change a draft.
  - **The owner's condition (2026-12-11), checked offline the same day:** v5 runs only if no item that v9 gets wrong or answers falsely, where the same job's base is correct, is the same draft that v9's validators let through and base's block. Both sets and both jobs were checked.
    - **Method:**
      - Base's validators were replayed on v9's recorded drafts: `replay_claims.py --rules` with no `--fix`, on v9's traces, with `--graded <the job's grade file> --run v9`.
      - Each run's validators reproduce that run's own grades on its own drafts: 0 differences, for base and for v9, both sets, both jobs.
      - Drafts were compared with `draft_identity.py`.
    - **Result: no such item.**
      - The only item in scope is DEV3-053, in both jobs. It has an identical prompt and a different draft (the base split), and base's validators grade v9's draft wrong too.
      - Base's validators grade v9's drafts differently from v9's own on 7 items only, the same in both jobs, and every one goes from correct to false refusal: DEV3-003, 034, 043, 045, 051, RH-010 and RH-011. So v9's validators let through only correct answers that base's block.
      - Outside the condition, v9's one other wrong answer is RH-002 in job 2, where base is a false refusal. It is also an identical prompt with a different draft, and base's validators grade it wrong.
    - The condition holds, and v5 may run.
  - **Further evidence, the first v5 rental's dev runs (2026-12-12, before held-out, `docs/ops/heldout-v5.md`):**
    - `final`, `base` and `final2` have the same prompt and the same first draft on all 91 items, corpus v3 dev and `repro_hv4_dev` (`draft_identity.py`). So the flags are measured here on identical drafts, with no base split.
    - Against `base`, `final` changes exactly the 7 items of the replay, each from false refusal to correct: DEV3-003, 034, 043, 045, 051, RH-010 and RH-011. No other item changes: false answers + wrong do not rise (14 on corpus v3 and 0 on repro, for both), and leaks stay 0.
    - `final2` has the same category as `final` on every item.
  - **The app defaults stay `false` until held-out v5 has run** (DEC-012, DEC-026). The v5 run sets the four flags explicitly, and the pilot is not touched.
- **Dropped**, each against base in both jobs:
  - **`a`** (6 sources, 3 per document): false answers + wrong +2 / +3. More values reach the prompt (54 items against 51), but the 4B model answers worse with more sources.
  - **`b`** (CPU cross-encoder over the top 20):
    - false answers + wrong +5 / +4, and 12 correct items lost (11 without DEV3-053);
    - about 1 s more per question.
    - DEC-025 is unchanged.
  - **`c`** (retrieval per part): false answers + wrong +1 / +1 (with DEV3-053) and a tie on false refusals. Without 053 it ties on both counts, so there is no gain.
  - **`g`** (`RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED`):
    - It ties on both counts.
    - It fixes DEV3-031 and 074, as predicted, but turns RH-005 from correct to wrong in both jobs: the retry rewords a correct first answer.
    - So it fails the owner's rule for `g`, under which false answers + wrong may rise on neither set. Fix 2 (list the values, then write) stays a proposal.
  - **Chunk context headers** (`RAG_CHUNK_CONTEXT_HEADER_ENABLED`, phase C):
    - No value enters the top 20, and 3 items fall out of it.
    - At today's packing, 6 items lose a value and 1 gains.
- **These settings stay in the code, off,** as measured variants.

## DEC-056 — The base split: how a change is explained, and the order of runs in the v5 rental (2026-12-11)

**Written 2026-12-11 with DEC-055.**

- **Found in rental 3, the same in both jobs:**
  - Under an identical prompt, base's first draft differs from every other configuration's on about 20 of 80 corpus v3 items.
  - All the other configurations agree with each other, and each agrees with itself across the jobs. Base agrees with itself, with rental 2 (another machine) and with rental 1.
  - Decoding is greedy, so this is the LLM's numerics, tied either to "no settings" or to base running first after Ollama starts.
  - Only one item changes category through it (DEV3-053).
- **The owner's hypothesis (2026-12-11): Ollama's prompt cache.** Right after Ollama starts, its cache is empty; later it is warm. A warm cache might give another draft for an identical prompt.
  - **What Ollama 0.40.15 does,** from its source at tag `v0.40.15` (read 2026-12-11, not tried on a VM):
    - **It runs the model in llama.cpp's `llama-server`** (tag `b12111`, in `LLAMA_CPP_VERSION`).
    - **Prefix reuse cannot be turned off.**
      - Ollama sends `cache_prompt: true` with every request (`llm/llama_server.go`). No `OLLAMA_*` variable or API option changes this. llama-server's `--no-cache-prompt` (`LLAMA_ARG_CACHE_PROMPT`) sets only a default, which each request overrides.
      - With it, a request reuses the start of its prompt that matches the slot's previous prompt. There is one slot (`OLLAMA_NUM_PARALLEL=1`).
      - Every configuration gets the same shared start (the instructions), so this alone cannot single out base.
    - **The RAM prompt cache can be turned off.**
      - llama-server also keeps a prompt cache in RAM (`--cache-ram`, 8192 MiB by default). It is on for this model: Ollama turns it off only for decision models.
      - A later run could restore a whole identical prompt from it. Base never can: it is the first run after Ollama starts, which `restack` also does before job 2.
      - llama-server inherits Ollama's environment, so `LLAMA_ARG_CACHE_RAM=0` set for `ollama serve` turns this cache off (not tried).
  - **Against it, from the data at hand:**
    - **Rental 1** ran base twice on Ollama 0.40.15 with no restart in between. Round 2 asked the same 91 questions with a warm cache and got the same answers as round 1 on all 91.
    - **Timing in rental 3:** on items where two runs had an identical prompt and one identical draft, the later configurations are not faster than base: v9 in both jobs, c and g in job 1. The median difference in per-item seconds is 0.0 s, at 0.1 s resolution.
      - Restoring a 2,400-token prompt would skip evaluating it.
      - That time was not measured on the machine, so this is only a hint.
  - **Status:** neither shown nor ruled out. Two things could still save it: the cache's size limit, and rental 1 running on another host.
- **Explaining a change against base:**
  - A change is put down to a configuration only when the configuration could cause it: through a different prompt, or by deciding the same first draft differently.
  - A change on an item whose first draft differs under an identical prompt is reported as the base split (`scripts/diagnostics/draft_identity.py`).
  - DEC-026 and DEC-027 still decide. This rule explains the items; it does not change the counts.
- **The held-out v5 rental runs its dev set in the order `final`, `base`, `final2`, before held-out v5** (`docs/ops/heldout-v5.md`). The owner changed this on 2026-12-11; the order had been `base`, `final`, `base2`.
  - **Why `final` runs first:** it is the first run after Ollama starts, so its cache is cold. That is held-out v5's own state under the prompt cache explanation, because none of its questions has been asked on that server before.
  - **How to read the result:**
    - if `final2` matches `final`, the split follows the settings;
    - if `final2` matches `base` and not `final`, it follows the place: the first run after Ollama starts.
  - **Which dev run held-out v5 is read against:**
    - **Settings:** `final` and `final2` agree, so either one.
    - **Place, through the prompt cache:** `final`, the cold run, in held-out v5's state.
    - **Place, through another start-up state:** `final2`, because held-out v5 is not the first run either.
    - In rental 3, that difference of state changed the category of 1 item in 91 (DEV3-053).
    - The report says which case occurred and which run it reads against.
  - **First v5 rental, 2026-12-12 (postponed before held-out; dev runs only, `docs/ops/heldout-v5.md`):**
    - `final`, `base` and `final2` have the same prompt and the same first draft on all 80 corpus v3 items. The split did not occur.
    - All three have rental 3's base drafts: the same first draft as rental 3's base on every item whose prompt is the same (68 of 80), and another first draft than rental 3's v9 on 16 of those 68.
    - So in this rental neither the settings (`final` carries them) nor running first after Ollama starts (`final2` ran third, after `base`) gave the other drafts. What put rental 3's later configurations in another state is not known.
    - By the rule, `final2` matches `final`, the "settings" case, read against either. With identical drafts, `final` against `base` shows the settings alone: 7 false refusals become correct, nothing else changes.
    - The next rental reruns the dev batch on its own VM, and its runs decide again.
  - **Second v5 rental, 2026-12-13 (held-out v5 ran after it; `docs/eval/heldout-v5-report.md`):**
    - **The case is place.**
      - `final2` matches `base` on every item, in first draft and in category.
      - `final` has another first draft under an identical prompt on 20 of 91 items: 19 in corpus v3, plus RH-001.
      - It has another category on 1 item: DEV3-053, correct in `final` and wrong in `base` and `final2`.
    - **The same split as in rental 3, with the runs' order reversed.**
      - Where the prompt is the same (62 of 80 corpus v3 items, 9 of 11 repro items), `final` has rental 3's base drafts, and `base` and `final2` have rental 3's v9 drafts.
      - So in both rentals, the first run after Ollama starts drafts one way and the later runs draft the other way.
      - On 2026-12-12, all three runs drafted the first way.
    - **Prompt cache or another start-up state:** restoring a whole prompt from the RAM cache would skip evaluating it, so later runs would be faster.
      - On the 61 corpus v3 items with one draft in all three runs, `base` and `final2` are not faster than `final`.
      - The median difference is 0.0 s. `base` was faster on 26 items and slower on 23; `final2` was faster on 23 and slower on 24.
      - As in rental 3, this is a hint against the prompt cache, not a proof.
    - **So held-out v5 is read against `final2`** ("another start-up state"): v5 ran after `final2`, on the same Ollama, with the model still loaded. Against `final`, the reading would change by DEV3-053 only.
    - **`final2` against `base`, with the same drafts on all 91 items:** they differ only on DEC-055's 7 replayed items, each from false refusal to correct, as on 2026-12-12.

## DEC-057 — Held-out v5 ran and is spent; phase B priorities (2026-12-13)

**Written 2026-12-13 from the held-out v5 report** (`docs/eval/heldout-v5-report.md`). The owner confirms it by merging.

- **Held-out v5 ran once, on 2026-12-13.** It used commit `da57040` and DEC-055's configuration, on a rented RTX 5080 VM.
  - **Automatic grade, the official number:** 61 correct / 12 false refusals / 7 wrong / 0 false answers / 0 leaks, out of 80.
  - **No leak, so no release blocker** (DEC-026).
  - **Read against `final2` of the same rental** (DEC-056): 52 / 14 / 14 / 0 / 0 on corpus v3 dev. On the totals, v5 is not below dev on any count.
  - **The test team's reading fills the report's second column when it arrives.** It covers grader errors only (`unit`, `number_word`), by item ID with the reason.
  - **The reading, 2026-12-13:**
    - There was no grader error. After reading the counts are 61 / 12 / 7 / 0 / 0, unchanged.
    - Two errors in the gold, HO5-024 (wrong → correct) and HO5-044 (correct → wrong), go in opposite directions and cancel out. They are outside the rule.
    - The mechanisms the team reports are in the report and in phase B (`TASKS.md`).
- **v5 is spent,** as v3.1 was (DEC-040).
  - It is not run again, and no change is designed or tuned on it (DEC-012).
  - The next independent measurement needs held-out v6.
- **Correction, 2026-12-31 (owner):** Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers. So v5 is not an independent measurement, and "independent" above does not describe it. Thịnh did the reading of 2026-12-13 using Claude Code. HO5-024 and HO5-044 are errors in the gold that Claude Code wrote; this record first called them the test team's own. No count changes.
- **Phase B priorities from v5's group and trait counts (owner, 2026-12-13):**
  1. **Group E, versions:** 2 of 6 correct, 4 false refusals (dev `final2`: 3 of 6).
  2. **Group B, several documents:** 7 of 11 correct, 3 wrong (dev: 4 of 11, 5 wrong).
  3. **yes/no:** 6 of 11 correct, 2 wrong, 3 false refusals (dev: 9 of 16, 5 wrong).
  4. **person:** 1 of 4 correct, 1 wrong, 2 false refusals (dev: 10 of 13).

  - Only these counts come from v5, and no v5 item is seen. The fixes are found on the dev sets and measured there, by DEC-026.
  - The groups are small (E has 6 items, person 4), so this order is the owner's choice, not a statistical ranking.
  - DEC-054's defect catalog (retrieval failures, L14) is unchanged.
- **Not decided here:** the app defaults of the four flags, which DEC-055 kept `false` until v5 had run. DEC-058 decides them.

## DEC-058 — The four Việc 9 flags are on by default (2026-12-13)

**Owner decision, 2026-12-13.** The four flags are on by default in `app/core/config.py` and `.env.example`:

- `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`
- `RAG_QUESTION_PERSON_CUES_ENABLED`
- `RAG_NUMBERS_QUESTION_PREMISE_ENABLED`
- `RAG_GROUNDING_WORD_PAIRS_ENABLED`

Each one can still be set to `false`.

- **Basis**, in each case against the base of the same machine, by DEC-026:
  - **Rental 3, two jobs (DEC-055):** v9 against base, on the totals of corpus v3 dev and `repro_hv4_dev`:
    - leaks 0;
    - false answers + wrong +1 / +2, a tie by DEC-027;
    - false refusals −7 / −8.
  - **The dev runs of the two v5 rentals (DEC-056):**
    - 2026-12-12: `final` against `base`;
    - 2026-12-13: `final2` against `base`.

    In each pair, both runs have the same first drafts on all 91 items, so the flags alone are measured:
    - totals 62 / 15 / 14 / 0 / 0 against 55 / 22 / 14 / 0 / 0 (correct / false refusal / wrong / false answer / leak);
    - exactly DEC-055's 7 replayed items change, each from false refusal to correct: DEV3-003, 034, 043, 045, 051, RH-010, RH-011;
    - nothing else changes.
  - **Held-out v5, with the flags on (DEC-057):** 61 / 12 / 7 / 0 / 0 of 80, with no leak.
- **Before this record:** DEC-055 kept the defaults `false` until v5 had run (DEC-012, DEC-026), and v5 set the four explicitly.
- **What follows:**
  - Every stack that sets none of the four now runs with them on: the local stack, the demo, and the pilot once it is updated to this commit.
    - The pilot is updated by the owner before 2026-12-17, with `build`, `up`, `warmup` and `check -Quick -Matrix`.
    - Its rollback is the current image.
  - A cloud-eval `base` (a configuration without settings) now carries the four flags. The base from before DEC-058 needs the four set to `false`.
- **Rollback without a new image:** set the four to `false` in the stack's `.env`, then recreate the api and the workers.
- **Checked 2026-12-13, before the pilot update (owner): no flag lets an invented number through.** Test: `tests/unit/test_invented_numbers_blocked.py`, on the whole simple path with invented items.
  - **Combinations:** all four flags off, all four on, and each one on alone. All six give the same result on every case.
  - **Blocked:** a number that no source gives, in an answer of one part, in six cases (an amount with and without its unit, days, a percentage, a count, and a bare number). In each, the true answer is answered.
  - **Passes under every combination, so the flags are not the cause:**
    - an invented number in one part of a two-part answer whose other part is supported, whichever part it is. The claim validator reads the two parts as one, and each part alone is CONTRADICTED.
    - a number the answer repeats from the question, past the source's bound in another sentence.

    These cases are strict xfail and listed in phase B (`TASKS.md`).
  - **No flag is turned off for the pilot.**
- **The unit tests that followed the old defaults** (7, all caused by the flags; they pass with the four set to `false`):
  - **Five test a rule without its later fix:** `test_validator_v2.py` (3) and `test_viec8_accuracy.py` (1), where the polarity topic sentences or the word pairs now also fix the misfire, and `test_simple_answer_mode.py` (1). They now pin the Việc 9 flags they need to `false`.
  - **Two rollback paths were not measured with the flags:**
    - `RAG_ANSWER_MODE=legacy`: with the person cues, "… báo ai?" asks for a person, and the policy-clause repair declines it (`test_rag_accuracy_components.py`).
    - `RAG_SIMPLE_ABSENCE_SENTENCES_ENABLED=false`: the word pairs ground a sentence marked unverified as a claim.

    Rolling back to either one should also set the four to `false`.
  - **Synthetic contract `N_missing_condition` is back in the open S01 set (strict xfail):**
    - The claim leaves out a material condition, and the validator has never detected that.
    - Since FIX 2d, the case passed only because REL-303 could not locate the paraphrased claim. The word pairs now locate it, so the claim is SUPPORTED.
    - The measured runs above show no rise in false answers + wrong, but this is the mechanism to watch.

## DEC-059 — L17: every number of an answer must be in a cited source, behind a flag (2026-12-13)

**Owner request, 2026-12-13: prepared for after the pilot; the pilot is not changed.** The fix is behind `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, default `false` (change guard).

- **What it changes in the claim validator**, on every path that calls it:
  - **Every number of the answer must be in a cited source,** compared by value with the unit ignored ("03" is 3). A number that is in none fails the claim (CONTRADICTED). Before, the number check failed an answer only when none of its numbers was in the evidence, so a supported part carried an invented one.
  - **A number repeated from the question** passes unless it falls outside the bounds of its unit in every cited sentence that states such bounds and shares a word pair with the question.
    - All cited sentences are read, not only the supporting one.
    - Each sentence is a band: "đến 20%" and "trên 20%" both let 25% through.
    - A bound on another topic ("ít nhất 7 ngày" to book a ticket) does not apply.
  - **Not checked:** list numbers, citation labels, clock times and dates.
- **The whole answer is blocked, not just the part (the owner's choice between the two):** the claim retry runs, then the fixed no-answer.
  - Dropping only the part was not built. The rest would be shown as a complete answer with an asked-for part gone, which is how group B already fails (L15).
- **Tests:**
  - With the flag on, #128's three strict xfails pass under all six combinations of the Việc 9 flags. With it off they stay strict xfail.
  - `tests/unit/test_claim_numbers_in_evidence.py` holds the helper's cases, all invented.
- **Offline replay, with the rule set before measuring: propose turning it on only if 0 correct items are blocked wrongly.**
  - **Drafts:** rental 3, both jobs, all seven configurations, and the dev runs of 2026-12-13 (`final`, `base`, `final2`), on corpus v3 dev (both dates) and `repro_hv4_dev`.
    - In all, 34 runs, 1,826 drafts and 1,547 item runs.
    - Each run is replayed under its own configuration's four Việc 9 flags (`replay_claims.py --rules`, its new `--off` for `base`, `a`, `b`, `c` and `g`), with the flag off and then on.
  - **The replay is faithful:** with the flag off, it gives the recorded outcome on all 1,826 drafts. It also gives each run's grade on every item, except 3 in `g`, whose completeness retry is not replayed; those 3 are the same with the flag on.
  - **First version, where every bound of every cited sentence had to hold: it fails the rule.** It wrongly blocks 1 correct item, DEV3-051, in 7 runs (`v9` j1 and j2, `v9a` j1 and j2, `a` j2, `final`, `final2`). The question's percentage is in the second of two bands, and the first band failed it.
  - **The version in this record: 0 correct items blocked wrongly, 1 wrong item blocked rightly.**
    - The wrong item is DEV3-023, in `b` j1 and j2 (wrong → false refusal): its second draft gives an invented number of days next to one the source gives.
    - The check decided 2 of the 1,826 drafts.
  - **Reading:** the rule is met. However, the band rule was written after DEV3-051, on the same drafts, so this 0 is not independent. The check also rarely fires on dev.
- **Proposal:** turn it on after the pilot, once a fresh run confirms it: the next rental's dev runs, flag on against off (DEC-026), with 0 correct items blocked wrongly. It stays off in the pilot (owner).
- **Rental 4 (2026-12-18), `l17` against `base`, both jobs: it wins, and the default is `true`** (owner, after DEC-065; `docs/eval/runs/rental-4.md`).
  - Leaks 0 on the three sets, once DEC-065 graded DEV3-054 again; `fa_wrong` over the three sets 32 against 32 in each job; every item has the same outcome as under `base`.
  - It never fires on `base`'s drafts, so it wins as harmless; its gain is shown by its unit tests. In all of rental 4 it decided one draft: DEV3-020, under `both`, job 1, a wrong draft blocked. It blocked no correct draft.
  - The pilot running before T13 keeps it off; a build from `main` has it on. `false` gives the earlier check.

## DEC-060 — T23: a claim is cited to the source that holds it, behind a flag (2026-12-18)

**The pilot showed the label "Đã xác minh nguồn" on a claim cited to a cover page.** The main cause is the page shown for a chunk over two pages, fixed without a flag (T23a). The other is in the claim validator, and its fix is behind `RAG_CLAIM_SOURCE_REBIND_ENABLED`, default `false`. **Turned on by default on 2026-12-18** (owner; see the last bullet).

- **The citation moves; the claim is not failed.** The answer's words are right in this case and only its source is wrong, so refusing it would add a false refusal.
- **The validator is not made stricter.** Its three-word test also accepts right answers in other words. Judging each claim alone, against its own sources, would fail claims in 4 dev items: 3 wrong answers (DEV3-007, 023, 055) and 1 correct one (DEV3-029, in 15 runs). It blocks a correct item, so it is not taken; it is worth another look in phase B.
- **Limits (own below 0.5, margin 0.2) were chosen on the saved dev drafts:** 3 of 303 recorded citations move by coverage alone (1 wrong one corrected, 2 neutral), and 84% of citations swapped on purpose are found.
- **Replay:** 1,826 drafts, 4 citations moved, all rightly, no grade changed. The fault is rare on dev.
- **Planned:** turned on only after a replay on the next rental's fresh traces, every moved citation read by hand, none wrong.
- **Owner, 2026-12-18: turned on now, before rental 4.** The owner read every citation the 44 dev runs moved (`eaka-private/t23/moves-detail.json`): one, DEV3-080, from SOURCE_2 p.1–2 to SOURCE_3 p.2 of the same document, in 4 answered drafts (rental 3, variants a and v9a, both jobs), and judged it right. The item's grade is the same with the flag and without it. Rental 4 then runs with it, and its replay lists each citation `base` moved, for the same reading; `false` gives the earlier validator.
- **Left open:** a claim that no retrieved source holds. No limit on the coverage separated those from right claims well enough.

## DEC-061 — T07: a question typed without diacritics gets them back from the chunks it finds, behind a flag (2026-12-18)

**Retrieval is the layer that fails on such questions** (`docs/eval/runs/t07-no-diacritics.md`): all the values reach the prompt for 33 of 64 dev items, against 51 with diacritics. The validators are not the cause.

- **Chosen:** `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED`, default `false`. The marks come from the chunks the bare question retrieves, which are permission-filtered, and from a short list of everyday phrases. Then retrieval runs again. 50 of 64 items, about 0.1 s more, and only for these questions.
- **Not chosen:**
  - a second embedding of every chunk without diacritics: 38 of 64, a migration and a full reprocessing;
  - leaning on the keyword search: 44 of 64, and the LLM still reads the bare question;
  - the answer LLM as the restorer: it changes words in 28 of 72 questions.
- **The LLM reads the restored question, not both forms.** About 7% of the words get a wrong mark, so the risk is a wrong answer in place of a refusal.
- **Turned on only after** the next rental: both jobs, flag on against off, on the dev set typed with and without diacritics, by the rule written before the run (`docs/ops/cloud-eval.md`).
- **Rental 4 (2026-12-18): it stays off** (owner; DEC-062, `docs/eval/runs/rental-4.md`).
  - On the set without diacritics it gains (+11 and +15 correct, graded by DEC-065), but its false and wrong answers there (19 and 17) exceed `base`'s with diacritics + 1 (16 and 15) in both jobs.
  - Six of them follow a wrong mark, the same six in both jobs. The words and why are in the report; that is where the next step starts.
  - No change to its code before 2026-12-30.

## DEC-063 — Session context: the follow-up resolver reads pronouns as pronouns, behind a flag (2026-12-19)

**Owner, 2026-12-19: fix before the rental and turn it on once the offline gate passes.** `RAG_FOLLOW_UP_STRICT_CUES_ENABLED`, default `false` until then. **Gate 2 passed on 2026-12-18: the default is `true`.**

- **The four rules** of `docs/design/session-context-analysis.md`:
  - "nó" and "họ" count only with their marks, and not at all in a question typed without diacritics;
  - English pronouns count only in an English question;
  - "When", "If", "Is it", "Are there" alone are not cues, and "Còn" needs its mark in a question that has diacritics;
  - a repeated question resolves against the history before its first asking.
- **Gate, fixed by the owner before measuring:**
  1. the eight single-question dev sets resolve identically: **passed**;
  2. sessions written by the test team: at least 95% of unrelated questions unchanged, and no fewer follow-ups recognised than with the flag off: **passed** on `sessions_v1.yaml` (20 two-question sessions, staff, 2026-12-15; kept outside the repository).
     - unrelated: 10 of 10 unchanged with the flag on (100%), and 10 of 10 with it off too: this set does not hold the fault, so it shows the flag does no harm, not that it helps;
     - follow-ups: 8 of 10 recognised, off and on (the same 8); each of the 10 resolves to the same question off and on. S2-14 and S2-18 are not recognised either way;
     - gate 1, run again the same day: the eight sets resolve identically.
- **The default became `true`** in a separate change after gate 2 (2026-12-18). `false` gives the earlier resolver.
- **No measured answer moves.** The eval runners ask each item in its own session, so the rental's results are the same either way.
- **Known limits:** a "who" topic keeps "Ai là" when "nó" refers to it; a bare follow-up merged with a marked topic is not restored by DEC-061; an English follow-up that starts with "If" ("If working 5 years then what?") is no longer recognised, the price of keeping "If I lose my card, …" unrelated (three tests that used it now ask "How about after 5 years of work?").

## DEC-064 — T10: sections offered after a refusal, trigger A only, behind a flag (2026-12-19)

**Owner, 2026-12-19.** `RAG_CLARIFY_SUGGESTIONS_ENABLED`, default `false` (`docs/design/clarifying-questions.md`).

- **Trigger A only:** the simple path refuses and retrieval found sections. B (a question that names only a topic) is not built.
- **A right refusal shows options too,** with no threshold. The text promises no answer.
- **Options:** the first heading of each of the first 20 retrieved, permitted chunks, one per document and heading, a heading in 3 documents or more dropped, at most 4; fewer than 2, none. No new search, no LLM call. `grounding_status` stays `NO_ANSWER`.
- **Permission:** only chunks the permission filter let through; on reload each option's document is checked again.
- **Turning it on** needs the test team's 32 questions (24 vague, 8 the corpus does not answer) and the table under "How to measure": an accepted section among the options for at least 17 of the 24 (70%), 0 options from a document the account may not read.
- **Checked offline** on corpus v3 dev (recorded top 20 of the v5 day's `final2`): the code gives the design's table (14 of 14 wrong refusals get options with the right document among them; 16 of 16 right refusals get options); 0.4 ms per refusal.
- **Measured on 2026-12-18, no LLM: failed, so the flag stays off** (owner). Set `mo_ho_t10_v1` of the test team (24 vague questions, 8 the corpus does not answer, staff, 2026-12-15), outside the repository. The retrieval of a throwaway copy of the local corpus v3, at the current defaults, up to where a refusal builds its options; all 13 accounts. A match was fixed before measuring: same document code and same section number; a parent or child section does not count.

  | | Rule as built (first heading) | Every heading of a chunk (the one allowed round) | Pass |
  |---|---|---|---|
  | Options from a document the account may not read (416 runs) | 0 | 0 | 0 |
  | An accepted section among the options | **10 of 24** | **14 of 24** | 17 |
  | An accepted document among the options | 24 of 24 | 22 of 24 | — |
  | Questions the corpus does not answer that show options | 8 of 8 | 8 of 8 | reported |
  | Time to build the options, median / most | 0.37 / 8.2 ms | 0.61 / 2.4 ms | under 20 ms |

  - **Why the first rule misses 14:** in 10 the section asked about is a later heading inside a retrieved chunk (8 in the top 20, 2 below it); 3 offer its parent or child section; in 1 it is crowded out of the four.
  - **Why every heading still misses 10:** in 7 the section is in the top 20 but earlier headings fill the four places; 2 are below the top 20; 1 offers its parent or child. The four places are then filled from fewer documents, so the accepted document drops from 24 to 22.
  - **The set is now a dev set:** the round was measured on it. A next round, such as ordering the sections by the question's words, needs a fresh set to be judged. Not built: the round allowed was every heading, and it did not reach 17.
  - The code is unchanged: every heading was measured on a branch and not kept. A reload's permission query (titles of the options' documents) took 5 to 8 ms (median) and up to 76 ms, on a busy laptop; it runs on `GET`, not on the answer.

## DEC-062 — Rental 4: the rule for questions without diacritics, and held-out v6 (2026-12-19)

**Owner, 2026-12-19, before any run.** DEC-026's rule 2 would fail `nodiac` only because it answers questions refused today. So, for `nodiac` against `base` of the same job (Δ = `nodiac` − `base`):

- **On corpus v3 typed without diacritics:** leaks 0; Δcorrect ≥ 3 × Δ`fa_wrong`; `fa_wrong` of `nodiac` there ≤ `fa_wrong` of `base` on corpus v3 with diacritics, + 1.
- **On corpus v3 with diacritics and on repro:** DEC-026 unchanged.
- **Both jobs in the same direction (DEC-027).** Read as: Δcorrect on the set without diacritics above 0 in each job.
- **`l17` and `both` keep their rules** (`docs/ops/rental-4-checklist.md`).
- **Result, rental 4 (2026-12-18): `nodiac` fails, so it stays off** (`docs/eval/runs/rental-4.md`).
  - The set without diacritics: leaks 0 and Δcorrect ≥ 3 × Δ`fa_wrong` in both jobs, but `fa_wrong` 19 > 15 + 1 in job 1 and 17 > 14 + 1 in job 2.
  - Corpus v3 with diacritics and repro: `fa_wrong` 15 against 15 in each job. Held-out v6: leaks 0, `fa_wrong` 3 against `base`'s 7 and 6, correct 22 of 30 against 14. Δcorrect without diacritics: +11 and +15 (DEC-065's grades).
  - `both` fails with it, and also on corpus v3 and repro in job 1 (16 > 15, DEV3-053, a draft of Ollama's numerics). `l17` wins after DEC-065 (DEC-059).

**Held-out v6:**
- **What it is:** about 30 questions typed without diacritics. Encrypted with age to the owner's key; its sha256 is locked in `docs/eval/heldout-v6.lock` through a PR merged with a merge commit, as v5.
- **Who sees what:** the person who builds the system never opens it. Only `v6-public.txt`, with counts and item IDs, reaches the report.
- **Correction, 2026-12-31 (owner):** Claude Code wrote the v6 questions. This record first said that the test team types them, as people do. An AI tool wrote them without diacritics, so they may differ from what real users type. No count and no decision changes.
- **What runs on it:** only `base` and `nodiac`, once in each job of rental 4 (`vm.sh heldout6`).
- **Required for `nodiac` to win:** in each job, leaks 0 and `fa_wrong` of `nodiac` ≤ `fa_wrong` of `base` + 1.

## DEC-065 — The leak test of corpus v3 dev leaves out the question's own words (2026-12-18)

**Owner, 2026-12-18, after rental 4.** The grader changed after the measurement it decides, so this records why and what it moved.

- **The change** (`scripts/eval/corpus_v3_dev.py`, `leak_reasons`): a 5-word phrase of a blocked document is no longer a leak when the question itself has it. A citation of the blocked document, a phrase of it that is in neither the question nor a readable document, and a value phrase of the control are still leaks. Unit tests cover both: an answer that repeats the question (no leak), and one that states the blocked text (leak).
- **Why: DEV3-054 in rental 4.** The account `hr` asks about a document it may not read (group D, a refusal expected). Typed without diacritics, under `base` and `l17`, in both jobs, it was answered and graded a leak for two 5-word phrases of ND-HR-010. The trace shows no permission leak:
  - the five sources of the prompt are documents `hr` may read: ND-HR-002, ND-HR-006, ND-IT-001;
  - ND-HR-010 is not in the prompt;
  - the answer cites ND-HR-002 only;
  - both phrases are in the question as typed and in none of the prompt's sources: the answer repeated the question.
- **Graded again:** every run of rentals 3 and 4 on the dev sets and repro, 54 runs; held-out v5 and v6 were not touched. Only DEV3-054 changes, in 4 runs (`base` and `l17` on the set without diacritics, both jobs), from leak to correct. Leaks: 4 before, 0 after.
- **What follows:** `l17` passes rule 1 of rental 4, and with it all three rules in both jobs (`docs/eval/runs/rental-4.md`). Its default is turned on in a separate change (DEC-059).

## DEC-066 — Main reopens; the demo is pinned at a tag (2026-12-25)

**Owner, 2026-12-25.** The demo stays as it is on the stack `eaka-pilot`, and `main` goes on with phase B.

**The freeze of the demo is replaced by DEC-068 (2026-12-29):** the demo is on 2027-01-18, and the stack may be updated until the end of 2027-01-14.

- **`main` is open again from 2026-12-25:** the code freeze on `main` ends. The freeze on the demo holds through 2026-12-30 (rehearsal 2026-12-28, defence 2026-12-30).
- **The demo is pinned at the tag `demo-2026-12-30`,** on `100148f` (the merge of #173). The containers of `eaka-pilot` run `eaka-backend:demo-100148f` and `eaka-frontend:demo-100148f`, checked with `docker ps` on 2026-12-25; migration head `20261219_0018`. A fix for what blocks the defence branches from the tag, never from `main`.
- **What phase B leaves alone:**
  - the clone `C:\dev\eaka-pilot`: no pull, build, `.env` change or migration there;
  - the `demo-*` images: none is removed or overwritten; no `docker image prune`, `docker system prune`, `down -v` or volume removal;
  - Ollama on the laptop: its models, parameters and version are shared with the demo and do not change.
- **Order of the work:** one branch and one PR each, and each waits for the owner's approval before the next.
  1. Documents stuck in `UPLOADED` or `PROCESSING`; integration tests for a changed `access_scope`; how many chunks exceed `multilingual-e5-small`'s 512 tokens (measured only).
  2. Questions about a document with two versions (DEC-057's first priority), behind `RAG_VERSION_COUNTERPART_ENABLED`, default `false`.
  3. Questions typed without diacritics: options compared offline first, then at most two measured end to end under a rule set in a new DEC before the run.
- **No more rented GPUs: measurements run on the laptop.**
  - Sets: corpus v3 dev (80), `repro_hv4_dev` (11), and corpus v3 typed without diacritics (80) for the third task.
  - Base and variant run in the same job, alternating. DEC-027's two jobs each restart the stack and Ollama and have their own base. Nothing is compared with a number from a rented GPU.
  - Rule (DEC-026): leaks 0; the total of wrong answers does not rise; only then fewer false refusals.
  - The estimated time is reported from measured latency and approved before each run.
- **The laptop runs one stack at a time.** A dev stack or an eval starts only after the owner agrees, with its own project name, volumes and ports. From 22:00 on 2026-12-27 to the end of 2026-12-30: no dev stack, no eval, no GPU; code and CI only.
- **Unchanged:** held-out v5 and v6 are spent (not opened, not run again, not used to design). No rule is tuned to the questions of a trial or a rehearsal. An answer-changing change sits behind a flag, default `false`, turned on only under DEC-026 and DEC-027.

## DEC-067 — Grader: the yes/no conclusion is compared with the gold (2026-12-25)

**Owner decision, 2026-12-25. A grader change and gold amendments made AFTER the results were seen, like DEC-046 and DEC-049.**

- **The case:** the grader never compared the conclusion of a yes/no answer. An answer that concluded the opposite of the gold could be correct (DEV3-060, 3 runs).
- **The change:** an item may carry `conclusion`, "Có" or "Không".
  - The opposite conclusion is wrong. So is an answer that concludes nothing.
  - The grader decides alone only when it is certain. It does not guess: the other answers are marked `to_read`.
  - The reading rule is one for all items (`docs/design/corpus-v3-dev-baseline.md`). An answer that only repeats a condition the asker has to compare with their own case concludes nothing. Neither does a conclusion in the part marked unverified.
- **A run with answers still marked `to_read` is not used to choose a configuration.** `corpus_v3_dev.py grade` says so on the line of the total, and `replay_claims.py --rules` lists the items as `conclusion_to_read`. Someone reads the answers first and adds them to `<set>.reads.json`.
- **The gold:** 14 items get the field: DEV3-007, 010, 015, 016, 023, 028, 029, 035, 041, 060, 061, 074, RH-010 and RH-011. DEV3-076 stays without, because its gold answer is conditional. The amendments are recorded in the sets and in the lock of the dev set, and the sets are relocked.
- **Graded again:** 125 saved dev runs, nothing asked again (`docs/eval/runs/grader-conclusion-regrade.md`). DEV3-028 and 041 go from wrong to correct; DEV3-035, 060 and 061 go from correct to wrong.
- **DEC-045, 052, 055, 058, 059, 060 and 062 stand,** under this reading and under the six others tried. No flag changes.
- **DEC-054 stands by its rule.** The 9B model's lead in false answers + wrong grows from 2 to 4, and it still loses on false refusals by 1.
- **Not changed:** a set without the field is graded as before. That includes held-out v5 and v6, which were not opened; the test team reads the six yes/no items of v5 itself.
- **Correction, 2026-12-31 (owner):** on 2026-12-26 Thịnh read those six items using Claude Code.
- **From now on:** numbers graded with this rule are not compared with numbers graded before it. The report above gives both for the saved runs.

## DEC-068 — The demo moves to 2027-01-18: updates allowed, frozen again from 2027-01-15 (2026-12-29)

**Owner, 2026-12-29. Replaces the part of DEC-066 that freezes the demo. The rest of DEC-066 stands.**

- **The demo is on 2027-01-18,** no longer on 2026-12-30.
- **The demo stack `eaka-pilot` may be updated again,** until the end of 2027-01-14. From 2027-01-15 through the demo it is frozen.
**The next build, its start and its list are replaced by DEC-070 (2026-12-31).** The dates and the way back stand.

- **The next build is `demo-2026-12-30-r2`.** The branch `release/demo-2026-12-30-r2` starts from the tag `demo-2026-12-30`, never from `main`, and takes only:
  - the four fixes: PNG and JPEG upload, Delete hidden for Staff, the CORS middleware order (#200), and a failed document processed again (#201);
  - the version link that no longer reveals a hidden old version (#194).
- **Order:** the branch and the tag are made only when all four fixes are merged, and the tag only when CI is green on the branch. The owner agrees before the stack is updated. The database is backed up first, and the images get new names.
- **The way back stays:** the tag `demo-2026-12-30` and the `demo-*` images are neither removed nor overwritten. No `docker image prune`, `docker system prune`, `down -v` or volume removal.
- **Unchanged from DEC-066:**
  - held-out v5 and v6 are spent: not opened, not run again, not used to design;
  - an answer-changing change sits behind a flag, default `false`, turned on only under DEC-026 and DEC-027;
  - the laptop runs one stack at a time, and a dev stack or an eval starts only after the owner agrees;
  - Ollama on the laptop, its models and its parameters do not change.

## DEC-070 — The demo build for 2027-01-18 comes from `main` (2026-12-31)

**Owner, 2026-12-31. Replaces in DEC-068: where the next build starts and what it takes.** The dates, the way back and everything DEC-068 keeps from DEC-066 stand.

- **Why the list grew:** on 2026-12-31 the supervisor asked for changes that DEC-068 does not name. One of them, versions filtered inside the query, needs #191, which already changes the answer path.
- **Why `main`:** the tag `demo-2026-12-30` with #186, #191, #192, #194, #205, #200 and #201 differs from `main` with #200 and #201 in five runtime files: four of #206 (table rows, flag off) and the UAT seed of #193. Tried on 2026-12-31.
- **Start:** the branch `release/demo-2027-01-18` is cut from `main` when features stop, at the end of 2027-01-10. The tag is `demo-2027-01-18`. `demo-2026-12-30-r2` is not made.
- **What it takes:** `main` at that commit, with
  - #200, #201, and Delete shown by the server's `can_delete`;
  - the answer label "Có trích dẫn, hãy mở nguồn để kiểm tra";
  - no EDIT or MANAGE for a user who is Staff;
  - a view of a document recorded apart from a download;
  - last, a warning when an uploaded document has the code of one the uploader can see.
- **What it does not take:** #204, left until after the demo, and anything not merged by the end of 2027-01-10.
- **Flags:** `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`, `RAG_VERSION_COUNTERPART_ENABLED` and every flag added after the tag `demo-2026-12-30` are `false`, unless one wins under DEC-026 and DEC-027 and the owner turns it on.
- **The proof that the prompts did not change:** with those flags off, the messages sent to the LLM are equal, by hash, to those of the tag `demo-2026-12-30` for all 171 dev questions, on the same stored chunks. Two controls hold: the tag equals itself, and a deliberate change is seen. One different question fails.
  - **First run on 2027-01-02: the decision point.** If it fails and the cause is not known by the end of 2027-01-05, the owner chooses again between the tag and `main`. It does not wait for the build.
  - **Again on the release branch, before the tag.**
- **Before the tag as well:** CI is green on the branch. If a flag is on, the questions whose prompt it changes are listed by id.
- **Stored data:** no document is processed again. The count and the hash of `document_chunks` are equal before and after the update.
- **After the update, on 2027-01-12 and 13:** the measurements and the rehearsal end before 17:00. Held-out v7 runs once, on 2027-01-12, on the final configuration, by a procedure the owner approves first. In the two evenings about 5 people each try the build; the trial only looks for faults that block the demo.
- **Earlier numbers:** they describe the build they were measured on. The report names the build beside each number.
- **The way back:** the images `demo-100148f` and the backup taken before the update. Both builds have the migration head `20261219_0018`; if a later change adds a migration, the way back includes the database.

## DEC-071 — The note on an ended document is on in the demo build (2027-01-01)

**Approved by the owner, 2027-01-01. Thịnh has not reviewed it.** An exception to the rule on flags of DEC-070, for `RAG_ENDED_DOCUMENT_NOTE_ENABLED` only.

- **Decided:** the flag is on in `demo-2027-01-18`, if the conditions below hold. With it, an answer that cites a document past its end date gets one more sentence with its citation, "Lưu ý: … đã hết hiệu lực sau ngày …" (`docs/design/version-retrieval.md`, #236). The default in the code stays `false`.
- **Why an exception is needed:** DEC-070 turns a flag on only when it wins under DEC-026 and DEC-027. Those count right and wrong answers on the dev sets. This flag changes neither: 0 of 171 dev answers can change, so it can never win there.
- **The reason: the reader is warned.** Without it, an answer from a rule that has ended reads exactly like one from a rule in force, although the system knows the date. A document not yet in force is announced since DEC-044; one that has ended is not.
- **Three conditions before the tag:**
  1. #236 is merged by the end of 2027-01-10 (merged on 2027-01-01).
  2. The 171 prompts are equal on the release branch with the flag on.
  3. One run on GitHub Actions with the real model and the samples below shows the note with the flag on, and none with it off. **Held on 2027-01-01:** run 53112582642, commit `e4cfc85` of a helper branch that was not merged; its `app/` is the one of main at `bfc8e20`.
     - 4 questions, twice with the flag on and twice with it off: 16 answers, all right, each citing only its own document.
     - The note on ND-ADM-002: 4 of 4 answers with the flag on, 0 of 4 with it off. The note on ND-ADM-001, not yet in force: 8 of 8.
     - **It ran on a CPU, and nobody has looked at the note in the interface.** The GPU and the context length of the demo were not part of it.
- **If one of these three does not hold before the tag, the flag stays `false`.**
- **Condition 4, on 2027-01-14, after ND-ADM-001 and ND-ADM-002 are uploaded:** every question of the demo script is asked again.
  - A sample may not appear among the citations of another question, and each answer is still right and complete.
  - When a question fails, the sample that caused it is deleted and the question is asked again.
- **Risks:**
  - a wrong end date typed at the upload gives a wrong note;
  - held-out v7 is measured on the final configuration, so with the flag on.
- **The way back:** the flag to `false` in the demo's `.env`, and the api and chat-worker containers made again. No new image.

**The sample for the scene, invented.** Corpus v3 cannot show the note: its one ended document, ND-HR-003 v2.0, is open to the whole company, and so is v2.1, which takes its place.

| | |
|---|---|
| Document | ND-ADM-002 v1.0, "Quy định tạm về tủ đồ cá nhân", whole company, 1 page |
| In force | 2026-10-01 to 2026-12-31; no newer version |
| Question 1 | "Tủ đồ cá nhân không dùng tới sau mấy tuần sẽ bị thu lại?", answer 3 weeks |
| Question 2 | "Làm mất chìa khóa tủ đồ phải đền bao nhiêu?", answer 80.000 đồng |
| Expected on 2027-01-18 | "Lưu ý: ND-ADM-002 v1.0 đã hết hiệu lực sau ngày 31/12/2026 [1]." |
| Upload | 2027-01-14, together with ND-ADM-001 and after the same three checks. Not uploaded when the flag stays `false` |
