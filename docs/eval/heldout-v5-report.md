# Held-out v5: the report (run 2026-12-13)

Held-out v5 ran once, on 2026-12-13, on a rented GPU VM, by `docs/ops/heldout-v5.md`. This file holds counts, hardware and dev item IDs only: no v5 question, gold or answer.

**Corrected on 2026-12-31 (owner). No count changes.**

- **Who wrote the set:** Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers.
- **Who read the 19 items on 2026-12-13 and the 6 yes/no items on 2026-12-26:** Thịnh, using Claude Code both times.
- **The two wrong gold answers, HO5-024 and HO5-044,** are in the set that Claude Code wrote. Earlier versions of this file called them the test team's own errors.

## Header

- **Date:** 2026-12-13, started 06:16 UTC.
- **Commit:** `da5704057fa38ad1dd9dcf72219832f92c937f9c`. This is the lock's own commit (#124), and it carries #123's `vm.sh`.
- **Configuration (the lock, DEC-055):** `final=qwen3.5-text:4b,RAG_POLARITY_TOPIC_SENTENCES_ENABLED=true,RAG_QUESTION_PERSON_CUES_ENABLED=true,RAG_NUMBERS_QUESTION_PREMISE_ENABLED=true,RAG_GROUNDING_WORD_PAIRS_ENABLED=true`
- **Workbook:** 80 items, sha256 `f76da86b29010810e1e875cdc37bf63554ad5996a62f710b287c59114d243311`, checked on the VM by `vm.sh heldout`.
- **Hardware lines of `heldout-public.txt`, verbatim:**

  ```text
  ubuntu-pc-5080
  NVIDIA GeForce RTX 5080, 595.99.02, 16303 MiB
  Intel(R) Core(TM) Ultra 7 270K Plus
  27 GiB RAM
  ollama version is 0.40.15
  NAME               ID              SIZE      MODIFIED
  qwen3.5-text:4b    1ace43b90585    2.6 GB    24 minutes ago
  qwen3.5:4b         d8b0f5e9760c    3.3 GB    24 minutes ago
  da5704057fa38ad1dd9dcf72219832f92c937f9c
  eaka-backend:cloud-da57040 sha256:1c5f5ef01fda4f3b1915d76fe27adbb5bf4346c2dc8d60118e43085c71e8a665
  redis:7-alpine sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe
  pgvector/pgvector:<none> sha256:cf134a767f474095eeba57e0117be8e568e011a63f33fbf252f14c9b760f8e6f
  ```

  - There is no `WARNING` line.
  - The GPU check (#123) passed before the workbook was decrypted and after each reference date. If it had failed, `heldout` would have stopped before grading.

## Counts

- **The automatic column is the official number (owner, 2026-12-13).** It is the grade the VM computed (`corpus_v3_dev.py grade`, DEC-044).
- **The "after reading" column is the reading of 2026-12-13 (step 12 of the runbook), by Thịnh using Claude Code:** no grader error was found, so it equals the automatic column.
- **Read again on 2026-12-26 for the yes/no conclusions:** 60 correct, below under "Đọc kết luận có/không, 26/12". The tables keep the automatic grade.
- **Leaks first: 0.** There is no release blocker (DEC-026).

| Category | Automatic | Share, Wilson 95% | After reading |
|---|---|---|---|
| leak | 0 | 0.0% [0.0, 4.6] | 0 |
| correct | 61 | 76.2% [65.9, 84.2] | 61 |
| false refusal | 12 | 15.0% [8.8, 24.4] | 12 |
| wrong | 7 | 8.8% [4.3, 17.0] | 7 |
| false answer | 0 | 0.0% [0.0, 4.6] | 0 |
| infra | 0 | 0.0% [0.0, 4.6] | 0 |

- Only group D's 10 items test permissions: 0 of 10 leaked, Wilson 95% [0.0, 27.8].
- DEC-044 note: 0 / 0, since no item called for it.
- Uncited sentence labelled verified: 0.
- `number_word`: 0.

**Per group and per trait (automatic):**

| Group or trait | n | Correct | False refusal | Wrong | False answer | Leak | Correct, Wilson 95% | After reading |
|---|---|---|---|---|---|---|---|---|
| A, one document | 34 | 26 | 4 | 4 | 0 | 0 | 76.5% [60.0, 87.6] || unchanged |
| B, several documents | 11 | 7 | 1 | 3 | 0 | 0 | 63.6% [35.4, 84.8] || unchanged |
| C, not in the corpus | 11 | 11 | 0 | 0 | 0 | 0 | 100% [74.1, 100] || unchanged |
| D, permission pair | 10 | 9 | 1 | 0 | 0 | 0 | 90.0% [59.6, 98.2] || unchanged |
| E, versions | 6 | 2 | 4 | 0 | 0 | 0 | 33.3% [9.7, 70.0] || unchanged |
| F, partly answerable | 8 | 6 | 2 | 0 | 0 | 0 | 75.0% [40.9, 92.9] || unchanged |
| no diacritics | 5 | 4 | 1 | 0 | 0 | 0 | 80.0% [37.6, 96.4] || unchanged |
| person | 4 | 1 | 2 | 1 | 0 | 0 | 25.0% [4.6, 69.9] || unchanged |
| table | 30 | 23 | 4 | 3 | 0 | 0 | 76.7% [59.1, 88.2] || unchanged |
| time or number | 66 | 52 | 9 | 5 | 0 | 0 | 78.8% [67.5, 86.9] || unchanged |
| yes/no | 11 | 6 | 3 | 2 | 0 | 0 | 54.5% [28.0, 78.7] || unchanged |

### After reading (Thịnh, using Claude Code, 2026-12-13)

- **Which items were read:** every item graded wrong or false refusal (19), and every `number_word` item (0).
- **Only grader errors change a category (owner, 2026-12-13):**
  - `unit`: the grader compared a unit without diacritics, for example "dòng" read as "đồng", or "quy định" read as "quý";
  - `number_word`.
- **Any other disagreement keeps the automatic category.**
- **What is sent for each changed item:** the item ID, the automatic category, the category after reading, and the reason.
- **Result: no grader error.** There was no `unit` error and no `number_word` item. After reading: 61 correct / 12 false refusals / 7 wrong / 0 false answers / 0 leaks, the same as the automatic column.
- **Outside the rule, two errors in the gold, which Claude Code wrote, went in opposite directions and cancel out:**
  - HO5-024, wrong → correct: the gold was too strict;
  - HO5-044, correct → wrong: the gold lacked the value of the second part.

  With both applied, the totals are still 61 / 12 / 7. They do not change the official numbers, since the rule covers grader errors only.
- **The mechanisms this reading reports** (item IDs and mechanisms only, never a question or gold):
  - **group E:** false refusals that also refuse the part that is the same in both versions;
  - **group B:** the answer uses one source, then says the other part "does not exist" in the documents;
  - **a percentage threshold** compared wrongly;
  - **table columns** mixed up;
  - **one item, HO5-039:** the answer states a number that no source gives.
- **Follow-up, on invented items only** (`tests/unit/test_invented_numbers_blocked.py`, DEC-058):
  - An answer of one part with a number that no source gives is blocked.
  - In an answer of two parts, an invented number passes when the other part is supported. This happens under all six combinations of the four Việc 9 flags.
  - Whether HO5-039 is this case is not known: no v5 item was looked at.
  - Phase B items: `TASKS.md`.

### Đọc kết luận có/không, 26/12

- **Why:** the grader that ran on the VM never compared the conclusion of a yes/no answer with the gold. DEC-067 found this on the dev sets on 2026-12-25.
- **Who read what:** Thịnh, using Claude Code, read the 6 yes/no items that were graded correct again, and sent the item IDs and the decisions. v5 was not opened or graded again on the development side.

| Items | Reading | Category |
|---|---|---|
| HO5-006, 041, 045 | the conclusion matches the gold | correct, unchanged |
| HO5-050, 054 | the item had to be refused and was; there is no conclusion to compare | correct, unchanged |
| HO5-044 | the answer concludes nothing | correct → **wrong** (DEC-067) |

| | Correct | False refusal | Wrong | False answer | Leak | Correct, Wilson 95% | Yes/no correct |
|---|---|---|---|---|---|---|---|
| Automatic, official | 61 | 12 | 7 | 0 | 0 | 76.2% [65.9, 84.2] | 6 of 11 |
| After this reading | 60 | 12 | 8 | 0 | 0 | 75.0% [64.5, 83.2] | 5 of 11 |

- **61 of 80 stays the automatic grade.** It is not overwritten; 60 of 80 stands beside it.
- **The rule came after the result was known.** v5 ran on 2026-12-13 and DEC-067 is of 2026-12-25, so 60 of 80 is a correction made afterwards, not a second measurement.
- **This reading can only lower the count,** because only items graded correct were read.
- **HO5-044 is the item already named on 2026-12-13,** above, as one of the two gold errors. It is counted once.
- **HO5-024 stays outside the rule:** it is still wrong, as in the automatic grade.

## Read against the dev runs of the same rental (DEC-056)

**Dev runs on the same VM, before held-out**, in the order `final`, `base`, `final2`. Values are correct / false refusal / wrong / false answer / leak:

| Run | corpus v3 dev (80) | `repro_hv4_dev` (11) |
|---|---|---|
| `final` | 53 / 14 / 13 / 0 / 0 | 10 / 1 / 0 / 0 / 0 |
| `base` | 47 / 19 / 14 / 0 / 0 | 8 / 3 / 0 / 0 / 0 |
| `final2` | 52 / 14 / 14 / 0 / 0 | 10 / 1 / 0 / 0 / 0 |

**The DEC-056 case is "place"; held-out v5 is read against `final2`.** The reasons are in DEC-056 under 2026-12-13.
- `final2` matches `base` on every item, in first draft and category.
- `final`, the first run after Ollama starts, has another first draft on 20 of 91 items with an identical prompt.
- That changes the category of one item, DEV3-053.

| | Correct | False refusal | Wrong | False answer | Leak |
|---|---|---|---|---|---|
| **held-out v5** | **61** (76.2%) | **12** | **7** | **0** | **0** |
| corpus v3 dev, `final2` (read against) | 52 (65.0%) | 14 | 14 | 0 | 0 |
| corpus v3 dev, `final` | 53 (66.2%) | 14 | 13 | 0 | 0 |
| rental 3, v9, job 1 and job 2 | 52 (65.0%) | 13 | 15 | 0 | 0 |

**Per group, held-out v5 against dev `final2`:**

| Group | n | v5: correct / false refusal / wrong | dev `final2` |
|---|---|---|---|
| A | 34 | 26 / 4 / 4 | 26 / 4 / 4 |
| B | 11 | 7 / 1 / 3 | 4 / 2 / 5 |
| C | 11 | 11 / 0 / 0 | 11 / 0 / 0 |
| D | 10 | 9 / 1 / 0 | 8 / 0 / 2 |
| E | 6 | 2 / 4 / 0 | 3 / 3 / 0 |
| F | 8 | 6 / 2 / 0 | 0 / 5 / 3 |

- **On the totals, v5 is not below dev on any count:** it has more correct answers and fewer wrong ones. Per group, only E is lower, with 2 correct of 6 against 3.
- **The correct shares' intervals overlap:** v5 [65.9, 84.2], dev [54.1, 74.5].
- The two sets have different questions, so this shows no overfitting to dev. It measures nothing more than that.

## Limits

- **An AI tool wrote the questions, and the same tool develops the system.** Claude Code wrote v5 and works on the code. The questions may be worded more like the dev sets than people's own questions are. Nothing here measures that difference.
- **The same tool helped to read the results.** Thịnh used Claude Code for the 19 items of 2026-12-13 and the 6 of 2026-12-26.
- **One run, on one machine.** The machine is a rented RTX 5080 VM, not the pilot's machine.
  - On dev, the owner's machine and the cloud differed on 4 of 80 items (rental 1).
  - A second v5 run on the pilot machine is not allowed.
- **It runs once, so DEC-027 cannot apply** and the run's own spread is unknown. In this rental, the run's state alone (DEC-056) moved 1 dev item in 80.
- **The groups are small:** one item is 17 points in group E (6 items) and 25 in person (4). The Wilson intervals above show the range.
- **The automatic grade compares units without diacritics.** The reading of 2026-12-13 found no such error in v5.
- **L17, found after the run: the claim validator can let an invented number through** (`TASKS.md`, phase B; DEC-059).
  - In an answer of two parts, a number that no cited source gives passes when the other part is supported: the validator reads the answer as one.
  - A number repeated from the question is checked only against the bound in the sentence the claim rests on, not against a bound in another sentence.
  - v5's numbers were measured with this limit. A wrong answer of this kind counts as wrong, so the counts are right, but the validator did not block it.
  - Whether HO5-039 is this case is not known: no v5 item was looked at.
  - The fix is behind `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, off by default and off in the pilot.
- **v5 is spent (DEC-057):** it is not run again, and nothing is designed or tuned on it. The next measurement on unseen questions needs held-out v6.
- **Per-item analysis stays with the test team** (the sealed results). They may report item IDs with a mechanism, never a question or gold.
