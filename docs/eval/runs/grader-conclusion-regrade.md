# Yes/no conclusions: the saved dev runs graded again — 2026-12-25

**Why:** `corpus_v3_dev.py grade` never compared the conclusion of a yes/no answer. A required "Không" was met by any "không" in the text, and an item without that word in its required values was not checked at all. This report holds counts and item IDs only.

**Status: the gold conclusions are proposed, not approved.** The dev set, its lock and `repro_hv4_dev_v1.yaml` are unchanged, so the official grades are unchanged. The numbers below come from the proposed gold, held in memory.

## Method

- **No question was asked again.** 125 saved runs were graded with the old and the new rule: the local runs, rentals 1 to 4 and the dev runs of the v5 rentals. Held-out v5 and v6 were not opened.
- **The old rule gives the grades on file:** 0 differences from the latest grade file of each batch, except two items graded there before a later decision: DEV3-014 (DEC-051) and DEV3-054 without diacritics (DEC-065).
- **Items with a proposed conclusion:** DEV3-007, 010, 015, 016, 023, 028, 029, 035, 041, 060, 061, 074, RH-010 and RH-011. DEV3-076 has none, because its gold answer is conditional.
- **Reading:** 99 distinct answers to these 14 items, each read once by Claude. The grader decides 6 of them alone, and all 6 agree with the reading. The other 93 are flagged.

## Items that change

| Item | Change | Runs | Reason |
|---|---|---|---|
| DEV3-028 | wrong → correct | 66 | concludes as the gold without the word the old rule looked for |
| DEV3-041 | wrong → correct | 12 | the same |
| DEV3-061 | correct → wrong | 41 | 39 do not conclude for the case asked, 2 conclude the opposite |
| DEV3-035 | correct → wrong | 28 | the conclusion stands in a sentence marked unverified, or is missing |
| DEV3-060 | correct → wrong | 3 | concludes the opposite (`q14`, `a` j1, `v9a` j1) |

No RH item changes. The grader alone, without the reading, changes one grade: DEV3-060 in one run.

## The decisions

Correct / false refusal / false answers + wrong. Leaks are 0 everywhere. "Set" is corpus v3 dev with `repro_hv4_dev`, unless it says otherwise.

| Decision | Compared | Old rule | New rule | Stands |
|---|---|---|---|---|
| DEC-055, job 1 | `base` → `v9` | 56/21/14 → 62/14/15 | 56/21/14 → 62/14/15 | yes |
| DEC-055, job 2 | `base` → `v9` | 56/21/14 → 62/13/16 | 56/21/14 → 62/13/16 | yes |
| DEC-058 | `base` → `final2` | 55/22/14 → 62/15/14 | 55/22/14 → 62/15/14 | yes |
| DEC-059, job 1 | `base` → `l17` | 61/15/15 → 61/15/15 | 62/15/14 → 62/15/14 | yes |
| DEC-059, job 2 | `base` → `l17` | 61/15/15 → 61/15/15 | 62/15/14 → 62/15/14 | yes |
| DEC-062, job 1, no diacritics | `base` → `nodiac` | 36/27/17 → 47/14/19 | 38/27/15 → 47/14/19 | yes, `nodiac` stays off |
| DEC-062, job 2, no diacritics | `base` → `nodiac` | 35/28/17 → 50/13/17 | 37/28/15 → 49/13/18 | yes, `nodiac` stays off |

- **DEC-055:** the seven items the choice rests on (DEV3-003, 034, 043, 045, 051, RH-010, RH-011) were read in full, and every answer `v9` gives to them is right. The dropped configurations stay dropped; in job 1, `a` goes from +2 to +3 false answers + wrong.
- **DEC-058:** the answers on file are those of 2026-12-13. The answers of 2026-12-12 were not kept, so that pair could not be graded again.
- **DEC-059:** `l17` gives the same grade as `base` on every item, on the three sets, in both jobs. The one item its offline replay blocked, DEV3-023, does not change.
- **DEC-060:** the replay moved a citation on DEV3-080 only, which has no yes/no conclusion. The items it names for the stricter validator (DEV3-007, 023, 029, 055) keep their grades in every run. The traces were not replayed again.
- **DEC-062:** the bound is `base` on corpus v3 with diacritics + 1. It was 16 and 15, and becomes 15 and 14, against 19 and 18 for `nodiac`. In job 1, Δcorrect ≥ 3 × Δ`fa_wrong` now fails as well (+9 against +4).
- **Also checked:** DEC-045 (still a tie) and DEC-052 (each Việc 8 flag still raises false answers + wrong: 14 against 16, 16 and 19).

## How much rests on the reading

The comparisons were repeated with three other readings. No decision changes under any of them:

- the "unverified" sentences of DEV3-035 count as the conclusion;
- only the opposite conclusion is wrong, and an answer without one is not;
- DEV3-028 gets no `conclusion`.
