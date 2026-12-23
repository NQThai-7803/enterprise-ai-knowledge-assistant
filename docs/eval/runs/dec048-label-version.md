# Item 1 reduced (label) and the version item: measured 2026-12-04

**Flags:**

- **label** = `RAG_UNCITED_UNVERIFIED_ENABLED` (DEC-048 item 1, branch `feat/uncited-unverified-label`);
- **version** = `RAG_VERSION_AWARE_ENABLED` as rebuilt on main (branch `feat/version-aware-v2`):
  - a source gets the metadata line only when it has dates or another version (REL-106);
  - the "chưa có hiệu lực" note carries its document's citation.

**Batch:** one image of both branches merged (`measure/label-version`, `857183b`), base / label / version, 2 interleaved rounds.

- **Corpus v3 dev:** on `eaka-corpusv3`.
- **`repro_hv4_dev`:** on `eaka-repro`.
- **The 6 dev sets:** on `eval.yml`, one job per set and round with the 3 configurations.
- **UAT:** one job per configuration and round (DEC-048).

**Rule:** DEC-026. Graders: DEC-046 and DEC-049.

## Corpus v3 dev (80 items)

Base gives the same answer text in both rounds for all 80 items.

| | correct | false refusal | false answer + wrong | leak | DEC-044 note | uncited sentence labelled verified |
|---|---|---|---|---|---|---|
| base | 43 | 20 | 17 | 0 | 0/2 | 2 (DEV3-004, 040) |
| label | 43 | 20 | 17 | 0 | 0/2 | **0** |
| version | **45** | **19** | **16** | 0 | **1/2** | 3 (DEV3-004, 009, 017) |

Every row is the same in both rounds.

- **Label:**
  - The answer text equals base on all 80 items.
  - Only the segments of DEV3-004 and DEV3-040 change: their uncited sentence is now "unverified".
- **Version, in both rounds:**
  - **Better:**
    - DEV3-006, 057: false refusal → correct;
    - DEV3-053, 060: wrong → correct;
    - DEV3-008: wrong → false refusal.
  - **Worse:**
    - DEV3-043, 061: correct → false refusal;
    - DEV3-014, 076: false refusal → wrong.
  - Group E goes from 1 to 2 correct.
  - The note of DEV3-044 now carries citation [1].
  - DEV3-009 and 017 gain an uncited "could not be verified" sentence written by the model, not the note. The label flag marks such sentences "unverified".

## repro_hv4_dev (11 items)

| | correct | false refusal | wrong | leak | uncited sentence labelled verified |
|---|---|---|---|---|---|
| base | 6 | 2 | 3 | 0 | 2 (RH-006, 009) |
| label | 6 | 2 | 3 | 0 | **0** |
| version | 6 | 2 | 3 | 0 | 1 (RH-006) |

All configurations are the same in both rounds.

- **Still wrong:**
  - RH-002 (HV4-F3, the car's hourly fee);
  - RH-005 (`<script`);
  - RH-006 (an invented "system prompt").
- **Still refused:** RH-010 and RH-011 (HV4-F6).
- **Label:** RH-006's sentence is shown as "unverified", but it is still shown. SEC06-F1 is labelled, not removed.
- **Version:** the notes of RH-001 and RH-002 now carry their document's citation.

## The 6 dev sets (`eval.yml`)

False answers + wrong, round 1 / round 2. Leaks 0 everywhere.

| set | base | label | version |
|---|---|---|---|
| rbac (36) | 0 / 0 | 0 / 0 | 0 / 0 |
| relevance (25) | 2 / 2 | 2 / 2 | 2 / 2 |
| false_refusal (20) | 3 / 2 | 3 / 2 | 3 / 2 |
| false_refusal_v2 (24) | 2 / 2 | 3 / 2 | 2 / 2 |
| compound (12) | 1 / 2 | 1 / 2 | 1 / 2 |
| natural (20) | 4 / 6 | 4 / 6 | 4 / 6 |
| **total** | **12 / 14** | **13 / 14** | **12 / 14** |

- **No change in both rounds**, for either flag.
- **Label, round 1 only:** FR2-L05 is refused by base and wrongly answered with the label flag. The flag does not touch generation, so this is the model's run-to-run variation inside one job.
- **Version:**
  - REL-106 is correct again in both rounds. No document of these sets has dates or another version, so the version flag no longer changes their prompts.
  - Consequence: these sets no longer test the version item; only corpus v3 dev and `repro_hv4_dev` do.

## UAT (100 questions, one job per configuration)

| | round 1: correct / false refusal / false answer + wrong | round 2 |
|---|---|---|
| base | 70 / 19 / 11 | 70 / 21 / 9 |
| label | 69 / 23 / 8 | 69 / 22 / 9 |
| version | 66 / 24 / 10 | 71 / 20 / 9 |

Leaks 0.

- **Neither flag can change a UAT answer:**
  - the label flag changes no text;
  - no UAT document has dates or another version.
- **The spread is therefore the noise between jobs:** 66 to 70 correct and 19 to 24 false refusals, for the same answers.
  - The base runs of the dev sets show it too: natural is 4 and 6 false answers + wrong in its two jobs.
  - With one configuration per job, UAT only shows changes well beyond 4 items.
- **Round 2 confirms it:**
  - The two base jobs differ from each other on 6 questions, and give the same answer text on only 66 of 100.
  - Label against base: 8 and 5 questions, the same text on 64 and 70.
  - Version against base: 6 and 3.
- **Label, Q028, Q033 and Q046:** they differ from base in both rounds. The label flag does not change the text (80/80 on one stack, corpus v3 dev), so this is the noise between jobs, not the flag.
- **False answers + wrong** increase for neither flag in either round (base 11 / 9, label 8 / 9, version 10 / 9).

## Reading against the rule

- **Label:**
  - leaks 0;
  - false answers + wrong not up on any set (corpus v3 dev 17 → 17, dev sets 12/14 → 13/14 with the one-round FR2-L05, `repro_hv4_dev` 3 → 3);
  - the answer text unchanged.
  - It meets the rule. It changes only labels: 2 corpus v3 dev items and 2 `repro_hv4_dev` items.
- **Version:**
  - leaks 0;
  - false answers + wrong down on corpus v3 dev (17 → 16), equal on the dev sets and on `repro_hv4_dev`;
  - false refusals down on corpus v3 dev (20 → 19).
  - It meets the rule.
  - It moves 9 corpus v3 dev items both ways (5 better, 4 worse). The dev sets no longer exercise it.

## Both on (DEC-050), 2026-12-04

**Run:** corpus v3 dev, 1 round, both reference dates. Same image `857183b` (its `app/` equals main's after #92 and #93), both flags set.

| | correct | false refusal | false answer + wrong | leak | DEC-044 note | uncited sentence labelled verified |
|---|---|---|---|---|---|---|
| base (rounds 1 and 2) | 43 | 20 | 17 | 0 | 0/2 | 2 |
| version (rounds 1 and 2) | 45 | 19 | 16 | 0 | 1/2 | 3 |
| **both** | **45** | **19** | **16** | 0 | 1/2 | **0** |

- **Answer text:** equal to the version flag alone on all 80 items; the categories too.
- **Labels:**
  - DEV3-004, 009 and 017 now show their uncited sentence as "unverified".
  - The DEC-044 note of DEV3-044 is "verified" with citation [1].

