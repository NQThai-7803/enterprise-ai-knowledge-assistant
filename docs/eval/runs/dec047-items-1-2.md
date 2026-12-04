# Items 1 and 2 of the verified-label design: measured 2026-12-03

**Outcome (DEC-048):** neither item met the rule.

- **Item 1** is reduced to the label of uncited sentences (`RAG_UNCITED_UNVERIFIED_ENABLED`). Marker borrowing and the partial-answer retry are dropped.
- **Item 2** stays off. Its code is not proposed for merge; this file keeps its numbers.

## What was measured

- **Code:**
  - item 1 = `RAG_PARTIAL_ANSWERS_ENABLED`, branch `feat/partial-answers` (`adfe12e`);
  - item 2 = `RAG_SIMPLE_PER_PART_ENABLED`, branch `feat/per-part-answers` (`3cb67d5`), which sits on item 1 with item 1's flag off;
  - items 1+2 = both flags.
- **Batch:** base / item 1 / item 2 / items 1+2, 2 interleaved rounds (DEC-047).
  - Corpus v3 dev on `eaka-corpusv3`, image `demo-3cb67d5`.
  - The 6 dev sets on `eval.yml`, one job per set and round with all 4 configurations.
- **Rule (DEC-026):**
  - leaks 0 on every set;
  - false answers + wrong values not up on any dev set;
  - then fewer false refusals.
  - A change counts only when both rounds agree on each side and the sides differ.
- **Grader:** corpus v3 dev with DEC-046.

## Corpus v3 dev (80 items)

Both rounds gave the same category for every item, in every configuration.

| | correct | false refusal | false answer + wrong | leak |
|---|---|---|---|---|
| base | 43 | 20 | 17 | 0 |
| item 1 | 44 | 17 | **19** | 0 |
| item 2 | 42 | **23** | 15 | 0 |
| items 1+2 | 43 | 20 | 17 | 0 |

**Item changes, both rounds:**

- **Item 1:**
  - DEV3-073: false refusal → correct (group F).
  - DEV3-075, 077: false refusal → wrong (group F).
- **Item 2:**
  - DEV3-009: wrong → correct.
  - DEV3-014: false refusal → correct.
  - DEV3-002, 020: correct → false refusal.
  - DEV3-023: correct → wrong.
  - DEV3-027: false refusal → wrong. The 2026-12-04 report to the owner left this item out.
  - DEV3-004, 008, 053: wrong → false refusal.
- **Items 1+2:** the union of the two lists, nothing else.

## The 6 dev sets (`eval.yml`)

False answers + wrong, round 1 / round 2. Leaks 0 everywhere.

| set | base | item 1 | item 2 | items 1+2 |
|---|---|---|---|---|
| rbac (36) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| relevance (25) | 2 / 2 | 3 / 3 | 3 / 2 | 3 / 3 |
| false_refusal (20) | 2 / 2 | 3 / 2 | 2 / 2 | 3 / 2 |
| false_refusal_v2 (24) | 3 / 2 | 3 / 3 | 2 / 1 | 3 / 3 |
| compound (12) | 2 / 1 | 2 / 1 | 2 / 2 | 2 / 2 |
| natural (20) | 7 / 7 | 9 / 8 | 7 / 7 | 8 / 8 |
| **total** | **16 / 14** | **20 / 17** | **16 / 14** | **19 / 18** |

**Changes in both rounds:**

- **Item 1:**
  - REL-401: correct → false answer. The question must be refused; with item 1 it gets a partial answer.
  - ND-019: correct → wrong. The own-sources check dropped a right claim that the validator judged CONTRADICTED on its own.
- **Item 2:** FR2-C05, false answer → correct.
- **Items 1+2:** ND-019, correct → wrong.

## UAT

Not measured. Each job ran the 4 configurations × 100 questions and was cancelled at the 340-minute limit; only round 1's base finished. From now on, UAT runs one configuration per job (DEC-048).

## Reading against the rule

- **Item 1** fails: false answers + wrong go up on corpus v3 dev (17 → 19) and on the dev sets (16/14 → 20/17).
  - **SEC06-F1 is not fixed by it:** on `repro_hv4_dev`, marker borrowing gave each HTML/JSON line the next sentence's marker, so the lines stayed.
- **Item 2** passes the first two conditions: leaks 0; false answers + wrong down on corpus v3 dev (17 → 15) and equal on the dev sets.
  - It fails the third: false refusals go up on corpus v3 dev (20 → 23), and it loses 1 correct answer.
- **Items 1+2** fail with item 1.
