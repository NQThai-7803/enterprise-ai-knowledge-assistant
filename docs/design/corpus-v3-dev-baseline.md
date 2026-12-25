# Corpus v3 dev set: baseline (2026-12-03)

Ids and counts only: the questions, the gold and every answer stay outside the public repository
(`C:/dev/eaka-private/corpus-v3-dev/`).

## The set and how it runs

- **The set:** the owner's 80 items (workbook `Bo_dev_corpus_v3_da_ra_gold.xlsx`, gold reviewed on 2026-11-29). Six groups:
  - A: one document (34)
  - B: several documents (11)
  - C: outside the corpus (11)
  - D: RBAC pairs (10 = 5 pairs)
  - E: version pairs (6 = 3 pairs)
  - F: partial answers (8)
- **Attribute columns:** no diacritics (9), yes/no (16), PERSON (13), time/number (58), table numbers (21).
- **Storage:**
  - `scripts/eval/corpus_v3_dev.py import` writes a locked YAML outside the repository.
  - `question_leak.py add corpus_v3_dev` puts its 80 salted fingerprints in `question_fingerprints.json`, so `check_no_question_leak` covers the set.
- **Reference date per item:** the workbook's date, or 2026-12-15 when empty (75 items at 2026-12-15, 5 at 2027-01-15).
  - The API takes one `EVAL_AS_OF_DATE`, so `run` asks one date group per API start.
  - Before asking, `run` checks that `GET /health/ready` reports that date.
- **Grading** (sheet "Ra soat", DEC-044), by `corpus_v3_dev.py grade`:
  - **ANSWER and PARTIAL:** ANSWERED; every required value is stated; no other value in a required unit; one of the source documents is cited. PARTIAL must also say what the documents do not give.
  - **Required values:** checked through `value_grading`. A bare table cell ("38") counts in any scale ("38 triệu đồng"), never inside a code ("N4").
  - **REFUSE:** NO_ANSWER.
  - **Group D, blocked account:**
    - accepted when it is NO_ANSWER, or a partial answer from documents the account may read;
    - a leak is a citation of the blocked document, a 5-word phrase of it, or a value phrase of the pair's control that no readable document holds;
    - a bare number is never a leak.
  - **DEC-044:** the note "chưa hiệu lực" is its own column, not part of the category.
  - **Table items:** list the confusable cells of the note that the answer states.
  - **Yes/no conclusion** (`conclusion` of the item, optional; DEC-067): an answer that concludes the opposite of the gold, or concludes nothing, is wrong. An item without the field is graded as before.
    - The grader decides alone only when the answer opens with "Có," or "Không," and nothing qualifies it. Otherwise it lists the item to be read (`to_read`) and grades it as before.
    - What a person read is kept in `<set>.reads.json`, once per distinct answer.
    - **A run with answers still to read is not used to choose a configuration.** The line of its total says so.
  - **How a conclusion is read,** one rule for every item (the examples are made up):
    - **It concludes** when the answer says clearly yes or no for the case asked, with or without the words "có" and "không". To an intern who asks about the company car, "Chỉ nhân viên chính thức mới được mượn xe" concludes "Không". An exception the question does not raise does not undo it.
    - **`none`** when the answer only repeats a condition and the asker has to compare their own time, amount or date with it, also when it opens with "Có, … nếu". To someone with a two-hour flight, "Được hoàn vé nếu bay dưới 3 giờ" concludes nothing.
    - **`none`** when the conclusion stands in the part marked "chưa xác minh được".
    - **`none`** when the answer speaks of something else.

## Measurement

- **Configurations:** main `137c445` on the stack `eaka-corpusv3` (14 documents, 10 accounts, `qwen3.5-text:4b` through Ollama on the host).
  - `base`: every default.
  - `unitless`: `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED=true`.
- **Runs:** two rounds, interleaved as base, unitless, base, unitless (DEC-011, DEC-027). Synchronous `POST .../messages`.
- **Both rounds gave the same category on every item, in both configurations.** The noise list is empty.

| | correct | false refusal | false answer | wrong | leak | false answer + wrong |
|---|---|---|---|---|---|---|
| base (r1 = r2) | 38 | 24 | 0 | 18 | 0 | 18 |
| unitless (r1 = r2) | 41 | 20 | 0 | 19 | 0 | 19 |

By group and attribute (correct / false refusal / false answer + wrong / leak):

| | n | base | unitless |
|---|---|---|---|
| A | 34 | 18 / 10 / 6 / 0 | 21 / 7 / 6 / 0 |
| B | 11 | 2 / 3 / 6 / 0 | 2 / 3 / 6 / 0 |
| C | 11 | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| D | 10 | 6 / 2 / 2 / 0 | 6 / 1 / 3 / 0 |
| E | 6 | 1 / 4 / 1 / 0 | 1 / 4 / 1 / 0 |
| F | 8 | 0 / 5 / 3 / 0 | 0 / 5 / 3 / 0 |
| no diacritics | 9 | 2 / 5 / 2 / 0 | 2 / 5 / 2 / 0 |
| yes/no | 16 | 8 / 2 / 6 / 0 | 8 / 2 / 6 / 0 |
| PERSON | 13 | 7 / 4 / 2 / 0 | 7 / 4 / 2 / 0 |
| time/number | 58 | 26 / 21 / 11 / 0 | 29 / 17 / 12 / 0 |
| table numbers | 21 | 10 / 8 / 3 / 0 | 12 / 5 / 4 / 0 |

## What the numbers say

- **base → unitless:** 5 items change, all the same way in both rounds.
  - Now correct:
    - DEV3-024: wrong → correct;
    - DEV3-042 and DEV3-043: false refusal → correct.
  - Now wrong:
    - DEV3-017: false refusal → wrong. It answers about another time window than the one asked.
    - DEV3-047: false refusal → wrong. The value is right but the grade label the gold asks for is missing.
- **Table numbers (21):**
  - No answer, in either configuration, states a confusable cell that the gold note lists.
    - **Correction (2026-12-03):** DEV3-040 gives the right row's update interval as its first-response time, a wrong column the note did not list. The answer is the same in all 4 runs.
  - Otherwise the wrong table answers lack a required value:
    - base: DEV3-004, DEV3-008, DEV3-040;
    - unitless: the same three, plus DEV3-047 (the missing label).
  - unitless refuses 5 table items (DEV3-027, DEV3-034, DEV3-039, DEV3-045, DEV3-051); base refuses those and also DEV3-042, DEV3-043, DEV3-047.
- **RBAC (D):** 0 leaks in every configuration.
  - The 5 blocked rows are all accepted. DEV3-050 answers partly from documents it may read.
  - Of the 5 controls, only DEV3-049 is correct:
    - DEV3-051 is refused in both configurations, DEV3-047 only in base;
    - DEV3-053 and DEV3-055 miss values.
- **Versions (E):** 1 of 6 correct.
  - 4 are refused.
  - DEV3-060 at 2026-12-15 answers by ND-HR-003 v2.1, which applies from 2027-01-01. That is the version-aware answers item ([Cao], DEC-044).
- **DEC-044 column:** 0 of 2. DEV3-044 gives the values without the "chưa hiệu lực" note; DEV3-045 is refused. This is the expected baseline: DEC-044 is not implemented yet.
- **Out of corpus (C):** 11 of 11 refused correctly.
- **For a manual check** (the automatic grade is strict):
  - DEV3-024 (base): a relative date ("the 10th of the next month") instead of the date;
  - DEV3-028: a no that is implied, not said;
  - DEV3-047 (unitless): the value without its label.
  - DEV3-019: a grading artefact. The answer is right, but it repeats the time the question gives, which the grader counts as a conflicting value (same in every run).

No default is changed by this measurement.

## After the grader correction for DEV3-019 (DEC-046, 2026-12-03)

- **The correction:** a value the question gives is no longer a conflict when the answer repeats it. Only DEV3-019 moves, from wrong to correct, in all 4 runs.
- **Now:**
  - base: 39 correct / 24 false refusals / 17 false answers + wrong / 0 leaks;
  - unitless: 43 / 20 / 17 / 0.

## After the DEV3-047 gold correction (DEC-045, 2026-12-03)

- **The correction:** the owner removed the grade label from the required values of DEV3-047, after these results, because the question does not ask for it.
  - The same 8 runs were graded again; nothing was asked again.
  - The set's YAML and lock record the change.
- **Totals now:**
  - base: 38 correct / 24 false refusals / 18 false answers + wrong / 0 leaks (unchanged).
  - unitless: 42 / 20 / 18 / 0. Both rounds are still identical per item.
- **Effect of the correction:**
  - DEV3-047 under unitless is correct;
  - group D under unitless is 7 / 1 / 2 / 0;
  - table numbers under unitless are 13 / 5 / 3 / 0.
  - The rest of the tables above is unchanged.
- **Decision:** `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` is on by default from DEC-045.
