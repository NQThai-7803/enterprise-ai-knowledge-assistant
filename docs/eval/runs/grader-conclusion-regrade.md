# Yes/no conclusions: the saved dev runs graded again — 2026-12-25

**Why:** `corpus_v3_dev.py grade` never compared the conclusion of a yes/no answer. A required "Không" was met by any "không" in the text, and an item without that word in its required values was not checked at all.

**Status:** approved by the owner on 2026-12-25 (DEC-067). The dev set, the set without diacritics and `repro_hv4_dev_v1.yaml` now hold the conclusions. This report holds counts and item IDs only.

## Method

- **No question was asked again.** 125 saved runs were graded with the old and the new rule: the local runs, rentals 1 to 4 and the dev runs of the v5 rentals. Held-out v5 and v6 were not opened.
- **The old rule gives the grades on file:** 0 differences from the latest grade file of each batch, except two items graded there before a later decision: DEV3-014 (DEC-051) and DEV3-054 without diacritics (DEC-065).
- **Items with a conclusion:** DEV3-007, 010, 015, 016, 023, 028, 029, 035, 041, 060, 061, 074, RH-010 and RH-011. DEV3-076 has none, because its gold answer is conditional.
- **Reading:** 99 distinct answers to these 14 items. The grader decides 6 of them alone, and all 6 agree with the reading. Claude read the other 93, under the rule of `docs/design/corpus-v3-dev-baseline.md`.
- **Read twice.** The first reading took the same conditional sentence as a conclusion in DEV3-060 and as none in DEV3-061. The owner set one rule, and all 99 were read again. Only DEV3-060 changed: 4 of its answers, in 44 runs, are now `none`.

## Items that change

| Item | Change | Runs | Reason |
|---|---|---|---|
| DEV3-028 | wrong → correct | 66 | concludes as the gold without the word the old rule looked for |
| DEV3-041 | wrong → correct | 12 | the same |
| DEV3-060 | correct → wrong | 47 | 44 only repeat the condition, 3 conclude the opposite |
| DEV3-061 | correct → wrong | 41 | 39 do not conclude for the case asked, 2 conclude the opposite |
| DEV3-035 | correct → wrong | 28 | the conclusion stands in the part marked unverified, or is missing |

- **A wrong day in DEV3-060:** 4 of the 44 runs also name the wrong day (`nodiac` and `both`, set without diacritics, both jobs).
- No RH item changes.

By configuration, for each run (+ wrong → correct, − correct → wrong):

| Batch | Configurations | Change |
|---|---|---|
| rentals 1 and 2, v5 dev runs | `base`, `final`, `final2` | +028, −060, −061 |
| rental 2 | `q9` | +041 |
| rental 2 | `q14` | +041, −060 |
| rental 3 | `base`, `v9`, `c`, `g` | +028, −060, −061 |
| rental 3 | `a`, `v9a` | +041, −061; job 1 also −060 |
| rental 3 | `b` | +028, +041, −035, −060, −061 |
| rental 4, with diacritics | all five | +028, −060 |
| rental 4, no diacritics | `base`, `l17` | +028, +041 |
| rental 4, no diacritics | `nodiac` | +028, −035, −060; job 2 also −061 |
| rental 4, no diacritics | `both` | +028, −035, −060, −061 |
| local | `v`, `lvv`, `v8base`, `v8pol`, the Việc 7 run | +028, −060 |
| local | `v8pp`, `v8both` | +028, −035, −060 |
| local | `base`, `unitless`, `b`, `i1`, `i2`, `lvb`, `lvl`, `vb`, `trace_base` | +028, −035, −061 |
| local | `both` | round 1: +028, −060; round 2: +028, −035, −061 |
| all | `repro_hv4_dev` | none |

## The decisions

Correct / false refusal / false answers + wrong. Leaks are 0 everywhere. The set is corpus v3 dev with `repro_hv4_dev`, unless the row says otherwise.

| Decision | Compared | Old rule | New rule | Stands |
|---|---|---|---|---|
| DEC-045, per round, corpus v3 | `base` → `unitless` | 39/24/17 → 43/20/17 | 38/24/18 → 42/20/18 | yes |
| DEC-052, per round, corpus v3 | `v8base` → `v8pp` / `v8pol` / `v8both` | wrong 15 → 16 / 17 / 19 | wrong 15 → 17 / 17 / 20 | yes, none is turned on |
| DEC-055, job 1 | `base` → `v9` | 56/21/14 → 62/14/15 | 55/21/15 → 61/14/16 | yes |
| DEC-055, job 2 | `base` → `v9` | 56/21/14 → 62/13/16 | 55/21/15 → 61/13/17 | yes |
| DEC-058 | `base` → `final2` | 55/22/14 → 62/15/14 | 54/22/15 → 61/15/15 | yes |
| DEC-059, each job | `base` → `l17` | 61/15/15 → 61/15/15 | 61/15/15 → 61/15/15 | yes |
| DEC-062, job 1, no diacritics | `base` → `nodiac` | 36/27/17 → 47/14/19 | 38/27/15 → 46/14/20 | yes, `nodiac` stays off |
| DEC-062, job 2, no diacritics | `base` → `nodiac` | 35/28/17 → 50/13/17 | 37/28/15 → 48/13/19 | yes, `nodiac` stays off |

- **DEC-055:** the seven items the choice rests on (DEV3-003, 034, 043, 045, 051, RH-010, RH-011) were read in full, and every answer `v9` gives to them is right. The dropped configurations stay dropped: false answers + wrong against `base` are now +2 / +2 for `a`, +5 / +4 for `b` and +1 / +1 for `c`. `g` still fails the owner's rule on RH-005.
- **DEC-058:** the answers on file are those of 2026-12-13. The answers of 2026-12-12 were not kept, so that pair could not be graded again.
- **DEC-059:** `l17` gives the same grade as `base` on every item, on the three sets, in both jobs. The one item its offline replay blocked, DEV3-023, does not change.
- **DEC-060:** the replay moved a citation on DEV3-080 only, which has no yes/no conclusion. The items it names for the stricter validator (DEV3-007, 023, 029, 055) keep their grades in every run. The traces were not replayed again.
- **DEC-062:** `nodiac` now fails two of its criteria in both jobs. Its wrong answers are 20 and 19 against a bound of 16 and 15, and Δcorrect (+8, +11) is less than 3 × Δ`fa_wrong` (+5, +4).
- **DEC-054 (the 4B model), not on the owner's list, stands by its rule, with a wider gap.** `q9` has 11 false answers + wrong against 15 for `base` (it was 12 against 14), and still loses on false refusals, 22 against 21. `q14` still fails, 19 against 15. DEV3-041 is no longer wrong for the two larger models, so L14 rests on DEV3-006, 040 and 053.

## How much rests on the reading

Every comparison was repeated with six other readings. No decision changes under any of them:

- the conditional answers of both DEV3-060 and DEV3-061 count as "Có" (the owner's test);
- only the DEV3-060 answer that opens with "Có, … nếu" counts as "Có";
- the unverified sentences of DEV3-035 count as the conclusion;
- the DEV3-028 answers that say who is entitled, without naming the asker's case, are `none`;
- the strictest reading: those are `none`, and so are every answer of DEV3-029, whose rule has an exception, and three borderline answers of DEV3-015 and DEV3-023;
- only the opposite conclusion is wrong, and an answer without one is not.
