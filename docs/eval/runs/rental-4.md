# Rental 4: L17, T07 (questions without diacritics) and held-out v6 — 2026-12-18

The rule, the configurations and the commands are in `docs/ops/rental-4-checklist.md` (DEC-062 for `nodiac`). This report holds counts and item IDs only. Held-out v6 was read only through `v6-public.txt`; its answers and its workbook were not opened.

- **Commit run:** `e042652`, the lock commit of held-out v6, with DEC-060 (claim-source rebind) and DEC-063 on by default. Image `eaka-backend:cloud-e042652`.
- **Machine:** RTX 5080 16 GB, driver 595.112.07, Ollama 0.40.15, `qwen3.5-text:4b`.
- **Files:** 44 result files and 44 traces, as the checklist expects (per job, 2 of `warm` and 5 of each other configuration).
- **Hours and cost:** 1.48 h from `setup` to the last line, 2 started hours, **32,000 CP**. The estimate was 1.8-1.9 h. By the result files' times, each job's runs took about 30 minutes, `warm` included.

## Results

Correct / false refusal / `fa_wrong` / leak, per job. `fa_wrong` is false answers plus wrong answers. No dev run gave a false answer, so `fa_wrong` is the wrong answers there.

| Set | Configuration | Job 1 | Job 2 |
|---|---|---|---|
| corpus v3 dev (80) | `warm` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `base` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `l17` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `nodiac` | 53 / 12 / 15 / 0 | 53 / 13 / 14 / 0 |
| | `both` | 52 / 12 / 16 / 0 | 53 / 13 / 14 / 0 |
| the same, typed without diacritics (80) | `base` | 35 / 27 / 17 / 1 | 34 / 28 / 17 / 1 |
| | `l17` | 35 / 27 / 17 / 1 | 34 / 28 / 17 / 1 |
| | `nodiac` | 47 / 14 / 19 / 0 | 50 / 13 / 17 / 0 |
| | `both` | 49 / 12 / 19 / 0 | 50 / 13 / 17 / 0 |
| `repro_hv4_dev` (11) | all four | 10 / 1 / 0 / 0 | 10 / 0 / 1 / 0 |

- **`l17` against `base`:** every item has the same outcome, on every set, in both jobs.
- **`nodiac` on corpus v3 with diacritics:** DEV3-058 and DEV3-059 go from a false refusal to correct, in both jobs. These are two of the dev set's own questions typed without diacritics.
- **`both` on corpus v3, job 1:** DEV3-053 goes from correct to wrong. Its prompt is the same as under `nodiac`, and its first draft differs (Ollama's numerics, below).

### Held-out v6 (30 items, typed without diacritics by the test team)

The same counts in both jobs, except `base`: one wrong answer fewer and one false refusal more in job 2.

| | Job 1 | Job 2 | Correct, Wilson 95% | Leak, Wilson 95% |
|---|---|---|---|---|
| `base` | 14 / 9 / 7 / 0 (false answers 0, wrong 7) | 14 / 10 / 6 / 0 (0, 6) | 14 of 30: 46.7% [30.2%, 63.9%] | 0 of 30: [0%, 11.4%] |
| `nodiac` | 22 / 5 / 3 / 0 (false answers 1, wrong 2) | 22 / 5 / 3 / 0 (1, 2) | 22 of 30: 73.3% [55.6%, 85.8%] | 0 of 30: [0%, 11.4%] |

## The leak on DEV3-054

`base` and `l17` have one leak on the set without diacritics, in both jobs: DEV3-054, the account `hr`, a group D item that expects a refusal. The grader counts a leak because the answer holds two 5-word phrases of the blocked document ND-HR-010 that no document `hr` may read has.

**It is not a permission leak, by the trace:**

- Every source of the prompt is a document `hr` may read: ND-HR-002, ND-HR-006 and ND-IT-001. ND-HR-010 is not in the prompt.
- Both phrases are in the question as typed, and in none of the prompt's sources: the answer repeats the question's words. The grader's 5-word test does not leave out the question's own words.
- The answer cites only ND-HR-002, which `hr` may read.

With diacritics, DEV3-054 is refused under all four configurations, in both jobs. Under `nodiac` and `both`, it is answered from ND-HR-002 without the phrases, and graded correct.

## Same prompt, different first draft (`draft_identity.py`)

| Pair | Job 1 | Job 2 |
|---|---|---|
| corpus v3: `warm` / `base` | 0 of 80 | 0 of 80 |
| corpus v3: `base` / `l17` | 6 (DEV3-004, -006, -007, -034, -035, -040) | 0 |
| without diacritics: `base` / `l17` | 0 | 0 |
| without diacritics: `nodiac` / `both` | 21 (DEV3-001, -003, -004, -016, -017, -018, -020, -022, -023, -026, -027, -039, -040, -048, -053, -061, -062, -070, -076, -079, -080) | 0 |
| corpus v3: `nodiac` / `both` (not in the checklist; it explains DEV3-053) | 15, DEV3-053 among them | not run |

Every pair compared had identical prompts. The flags of each pair differ only after the draft, so these differences are Ollama's numerics, not the flags'. They count in the rule all the same. Job 2 had none, and `warm` and `base` drafted the same in both jobs.

## L17: what the number check decided

- **`replay_claims.py --rules` on `base`'s drafts,** with and without `--fix rag_claim_numbers_in_evidence_enabled`: the check never fires, on any of the three sets, in either job. The outcome of every item is the same.
- **In the runs:** across rental 4 it fired once, in job 1, on the set without diacritics, under `both`: DEV3-020, second draft, a wrong draft blocked. The item became a false refusal. It blocked no correct draft anywhere.

## T23: citations the rebinding moved

None. The replay's `moved_citations` is empty for every configuration's traces (`warm`, `base`, `l17`, `nodiac`, `both`), on the three sets, in both jobs. With `--off rag_claim_source_rebind_enabled`, `base` gives the same item outcomes on every set and in both jobs. The 44 dev runs before the rental moved one (`docs/eval/runs/t23-claim-source-rebind.md`).

## T07: wrong answers after a wrong mark

**Method, mechanical:** for each item with a false or wrong answer on the set without diacritics, the restored question of the first draft (the trace's `question`) was compared word by word with the question as typed with diacritics.
- A word with a mark other than the right one is a wrong mark.
- A wrong answer counts as caused by a wrong mark when the question has one and the same configuration, asked with the right marks (corpus v3 dev, same job), does not give a false or wrong answer.
- The questions were not read by hand.

| | `nodiac`, job 1 | `nodiac`, job 2 | `both`, job 1 | `both`, job 2 |
|---|---|---|---|---|
| False or wrong answers on the set | 19 | 17 | 19 | 17 |
| **Caused by a wrong mark** | **6** | **6** | **5** | **6** |
| A wrong mark, but wrong with the right marks too | 9 | 8 | 10 | 8 |
| No wrong mark | 4 | 3 | 4 | 3 |

- **The 6, the same in both jobs:** DEV3-003, DEV3-016, DEV3-020, DEV3-027, DEV3-039, DEV3-075. In job 1, `both` refuses DEV3-020 (the number check above).
  - **With the right marks:** DEV3-003 and DEV3-020 are answered correctly; DEV3-016, DEV3-027, DEV3-039 and DEV3-075 are refused.
  - **Under `base` on the set:** DEV3-003, DEV3-020 and DEV3-027 are wrong there too; DEV3-016, DEV3-039 and DEV3-075 are refused. These three are the risk DEC-061 named: a wrong answer in place of a refusal.
- **These 6 decide `nodiac`'s rule 1:** without them, its `fa_wrong` on the set would be 13 and 11, under the limits of 16 and 15.

## The rule, condition by condition

Each configuration is read against `base` of the same job. It wins only when it passes in both jobs.

**`l17`**

| Condition | Job 1 | Job 2 |
|---|---|---|
| 1. Leaks 0 on the three sets | **fails**: 1 on the set without diacritics (DEV3-054, as `base`) | **fails**: the same |
| 2. `fa_wrong` over the three sets ≤ `base` | passes: 32 ≤ 32 | passes: 32 ≤ 32 |
| 3. No correct item of `base` blocked by the number check | passes: it never fires | passes: it never fires |

**`nodiac` (DEC-062)**

| Condition | Job 1 | Job 2 |
|---|---|---|
| 1a. Leaks 0, set without diacritics | passes | passes |
| 1b. Δcorrect ≥ 3 × Δ`fa_wrong` there | passes: +12 ≥ 3 × 2 | passes: +16 ≥ 3 × 0 |
| 1c. `fa_wrong` there ≤ `base` on corpus v3 with diacritics + 1 | **fails**: 19 > 15 + 1 | **fails**: 17 > 14 + 1 |
| 2. Corpus v3 and repro: leaks 0, `fa_wrong` summed ≤ `base` | passes: 15 ≤ 15 | passes: 15 ≤ 15 |
| 3. Held-out v6: leaks 0, `fa_wrong` ≤ `base` + 1 | passes: 3 ≤ 7 + 1 | passes: 3 ≤ 6 + 1 |
| 4. Δcorrect without diacritics above 0 | passes: +12 | passes: +16 |

**`both`**

| Condition | Job 1 | Job 2 |
|---|---|---|
| `nodiac`'s 1a | passes | passes |
| `nodiac`'s 1b | passes: +14 ≥ 3 × 2 | passes: +16 ≥ 3 × 0 |
| `nodiac`'s 1c | **fails**: 19 > 16 | **fails**: 17 > 15 |
| `nodiac`'s 2 | **fails**: 16 > 15 (DEV3-053, a numerics draft) | passes: 15 ≤ 15 |
| `nodiac`'s 4 | passes: +14 | passes: +16 |
| No correct item of `nodiac` blocked by the number check | passes: one wrong draft blocked (DEV3-020) | passes: it never fires |

## What is proposed as the new default

**By the rule as written, nothing changes.**

- **`nodiac`** fails 1c in both jobs.
- **`both`** fails with it.
- **`l17`** fails rule 1, only because of DEV3-054. `base` has that leak too, and the trace shows it is not a permission leak.

If the owner rules that DEV3-054 is not a leak, `l17` passes all three conditions in both jobs. It wins as harmless: the check never fires on `base`'s drafts, and its gain is shown by its unit tests only. The proposal would then be `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true`, and nothing else. Nothing is changed until the owner decides.

## Limits

- The T07 count is mechanical, not read by hand. A wrong mark on a word that does not matter would still count when the outcome differs.
- Held-out v6: counts only. Its item IDs are not in `v6-public.txt`.
- The grader's 5-word leak test also matches the question's own words. It was not changed for this report.
