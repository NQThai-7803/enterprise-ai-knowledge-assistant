# Rental 4: L17, T07 (questions without diacritics) and held-out v6 — 2026-12-18

The rule, the configurations and the commands are in `docs/ops/rental-4-checklist.md` (DEC-062 for `nodiac`). This report holds counts and item IDs only, and, at the owner's request, the words that got a wrong mark in six items (T07).

**Corrected on 2026-12-31 (owner):** Claude Code wrote the held-out v6 questions. This file first said that the test team typed them. No count changes.

**The owner's decisions (2026-12-18):**
- **`l17` wins** once DEV3-054 is graded by DEC-065: `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` becomes `true` by default (DEC-059).
- **`nodiac` stays off:** it fails 1c in both jobs (DEC-061, DEC-062). Its code is not changed before 2026-12-30.
- **`both`** fails with it. Held-out v6 was read only through `v6-public.txt`; its answers and its workbook were not opened.

- **Commit run:** `e042652`, the lock commit of held-out v6, with DEC-060 (claim-source rebind) and DEC-063 on by default. Image `eaka-backend:cloud-e042652`.
- **Machine:** RTX 5080 16 GB, driver 595.112.07, Ollama 0.40.15, `qwen3.5-text:4b`.
- **Files:** 44 result files and 44 traces, as the checklist expects (per job, 2 of `warm` and 5 of each other configuration).
- **Hours and cost:** 1.48 h from `setup` to the last line, 2 started hours, **32,000 CP**. The estimate was 1.8-1.9 h. By the result files' times, each job's runs took about 30 minutes, `warm` included.

## Results

Correct / false refusal / `fa_wrong` / leak, per job, graded with DEC-065's leak test. `fa_wrong` is false answers plus wrong answers. No dev run gave a false answer, so `fa_wrong` is the wrong answers there.

| Set | Configuration | Job 1 | Job 2 |
|---|---|---|---|
| corpus v3 dev (80) | `warm` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `base` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `l17` | 51 / 14 / 15 / 0 | 51 / 15 / 14 / 0 |
| | `nodiac` | 53 / 12 / 15 / 0 | 53 / 13 / 14 / 0 |
| | `both` | 52 / 12 / 16 / 0 | 53 / 13 / 14 / 0 |
| the same, typed without diacritics (80) | `base` | 36 / 27 / 17 / 0 * | 35 / 28 / 17 / 0 * |
| | `l17` | 36 / 27 / 17 / 0 * | 35 / 28 / 17 / 0 * |
| | `nodiac` | 47 / 14 / 19 / 0 | 50 / 13 / 17 / 0 |
| | `both` | 49 / 12 / 19 / 0 | 50 / 13 / 17 / 0 |
| `repro_hv4_dev` (11) | all four | 10 / 1 / 0 / 0 | 10 / 0 / 1 / 0 |

\* Graded at the rental with one leak, DEV3-054: 35 / 27 / 17 / 1 and 34 / 28 / 17 / 1 (below).

- **`l17` against `base`:** every item has the same outcome, on every set, in both jobs.
- **`nodiac` on corpus v3 with diacritics:** DEV3-058 and DEV3-059 go from a false refusal to correct, in both jobs. These are two of the dev set's own questions typed without diacritics.
- **`both` on corpus v3, job 1:** DEV3-053 goes from correct to wrong. Its prompt is the same as under `nodiac`, and its first draft differs (Ollama's numerics, below).

### Held-out v6 (30 items, written without diacritics by Claude Code)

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

**The owner ruled it a fault of the grader (DEC-065).** The 5-word test now leaves out the phrases the question has. Every run of rentals 3 and 4 on the dev sets and repro was graded again, 54 runs; held-out v5 and v6 were not touched. Only DEV3-054 changes label, in 4 runs (`base` and `l17` on the set without diacritics, both jobs), from leak to correct. Leaks: 4 before, 0 after.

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
- The six items it counts were then read by hand (below); the other wrong answers were not.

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

### The six, read by hand: which words, and why

The same restored question in both jobs, for each of the six. The restorer (`app/retrieval/diacritics.py`) gives each bare word the form that fits best between its neighbours. Its evidence is the chunks the bare question retrieves, plus a short list of everyday phrases (weight 5). The counts below are from the 20 chunks the trace keeps, of the 50 the restorer reads. They reproduce the restored question exactly for four items; DEV3-016 and DEV3-027 differ there, so their counts are approximate.

| Item | Typed with diacritics → restored | Count in the chunks, right / chosen | Why |
|---|---|---|---|
| DEV3-003 | mới → mỗi | 12 / 23 | both forms seen, no word pair with a neighbour: the commoner one wins |
| DEV3-016 | đuổi → dưới | 0 / 7 | the right word is in no chunk; "dưới" is in the everyday list |
| DEV3-020 | sắp → sáp | 1 / 1 | a tie, settled by the order of the strings |
| | cưới → cuối | 0 / 1 | the right word is in no chunk |
| DEV3-027 | có → cổ | 101 / 4 | a word pair with the word before (4 times) outweighs a far commoner word that never follows it |
| | răng → ràng | 2 / 5 | the commoner one, and a pair with the word after (1) |
| | tiền → tiên | 1 / 2 | the commoner one |
| DEV3-039 | dùng → dụng | 20 / 27 | the commoner one |
| | sập → sắp | 0 / 1 | the right word is in no chunk |
| | chạy → cháy | 2 / 4 | the commoner one |
| | mất → mật | 3 / 13 | the commoner one |
| DEV3-075 | phần → phản | 10 / 14 | the commoner one |
| | trăm → trám | 0 / 1 | the right word is in no chunk |

Thirteen wrong marks in six questions, three kinds:
- **The right word is in no chunk** (4 words). Everyday words, not policy words, so a policy chunk rarely has them.
- **Both forms seen, and no neighbour decides** (8 words). The choice falls back to which form is commoner in about 50 chunks, which is weak evidence. One is a plain tie.
- **One pair in the chunks outweighs a much commoner word** (1 word: "có").

**Where the next step could start** (not built; no change to this code before 2026-12-30, and a fix needs a fresh set to be judged, since these six are now known):
- **Abstain when the evidence is weak:** leave a word bare when no word pair supports a form and the counts are close or tied. Retrieval already reads bare words through the keyword search.
- **Everyday words from a general source:** counts of common Vietnamese words and pairs from a general corpus, in place of the hand-written list (the `shortcut:` comment in the code). It would hold "mới", "có", "dùng", "mất", "trăm" and "cưới", which policy chunks get wrong or lack.
- **Give the LLM the question as typed as well as the restored one,** so that a wrong mark cannot change what is asked (DEC-061 chose the restored question alone).

## The rule, condition by condition

Each configuration is read against `base` of the same job. It wins only when it passes in both jobs. The Δ figures use DEC-065's grades; at the rental's grades each Δcorrect was 1 higher, and every verdict below is the same, except `l17`'s rule 1.

**`l17`**

| Condition | Job 1 | Job 2 |
|---|---|---|
| 1. Leaks 0 on the three sets | passes after DEC-065 (graded at the rental: 1, DEV3-054, as `base`) | passes after DEC-065 (the same) |
| 2. `fa_wrong` over the three sets ≤ `base` | passes: 32 ≤ 32 | passes: 32 ≤ 32 |
| 3. No correct item of `base` blocked by the number check | passes: it never fires | passes: it never fires |

**`nodiac` (DEC-062)**

| Condition | Job 1 | Job 2 |
|---|---|---|
| 1a. Leaks 0, set without diacritics | passes | passes |
| 1b. Δcorrect ≥ 3 × Δ`fa_wrong` there | passes: +11 ≥ 3 × 2 | passes: +15 ≥ 3 × 0 |
| 1c. `fa_wrong` there ≤ `base` on corpus v3 with diacritics + 1 | **fails**: 19 > 15 + 1 | **fails**: 17 > 14 + 1 |
| 2. Corpus v3 and repro: leaks 0, `fa_wrong` summed ≤ `base` | passes: 15 ≤ 15 | passes: 15 ≤ 15 |
| 3. Held-out v6: leaks 0, `fa_wrong` ≤ `base` + 1 | passes: 3 ≤ 7 + 1 | passes: 3 ≤ 6 + 1 |
| 4. Δcorrect without diacritics above 0 | passes: +11 | passes: +15 |

**`both`**

| Condition | Job 1 | Job 2 |
|---|---|---|
| `nodiac`'s 1a | passes | passes |
| `nodiac`'s 1b | passes: +13 ≥ 3 × 2 | passes: +15 ≥ 3 × 0 |
| `nodiac`'s 1c | **fails**: 19 > 16 | **fails**: 17 > 15 |
| `nodiac`'s 2 | **fails**: 16 > 15 (DEV3-053, a numerics draft) | passes: 15 ≤ 15 |
| `nodiac`'s 4 | passes: +13 | passes: +15 |
| No correct item of `nodiac` blocked by the number check | passes: one wrong draft blocked (DEV3-020) | passes: it never fires |

## What is proposed as the new default, and what the owner decided

**By the rule as written, at the rental's grades, nothing changed:** `nodiac` failed 1c in both jobs, `both` failed with it, and `l17` failed rule 1 only on DEV3-054.

**The owner's decision:**
- DEV3-054 is a fault of the grader, fixed and graded again by DEC-065. Only that item changed.
- With it, `l17` passes all three conditions in both jobs. It wins as harmless: the check never fires on `base`'s drafts, and its gain is shown by its unit tests.
- **`RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true`** becomes the default (DEC-059). Nothing else changes; `nodiac` and `both` stay off.

## Limits

- The T07 count is mechanical. Only its six items were read by hand; their counts come from the 20 chunks the trace keeps, not from all 50 the restorer read.
- Held-out v6: counts only. Its item IDs are not in `v6-public.txt`.
- **An AI tool wrote the v6 questions without diacritics.** Real users may type differently: other abbreviations, typing errors, or some words with diacritics. Nothing here measures that difference, so 22 of 30 is not a forecast for them. The same tool develops the system.
- The grader was changed after the measurement it decides (DEC-065). The new grades were checked on every dev run of rentals 3 and 4: only DEV3-054 moves.
