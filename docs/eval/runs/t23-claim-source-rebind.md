# T23b: a claim cited to a source that does not hold it -- 2026-12-18

In the pilot, an answer had the label "Đã xác minh nguồn" on a claim cited to the cover page of ND-IT-001, which does not hold it. The cause was reproduced with invented documents and on the saved dev drafts, never with pilot content.

## Causes

1. **The page, for a citation whose chunk does hold the claim.** A chunk over two pages was shown on its first page, so a claim from page 2 was shown on the cover page. Fixed by T23a (`t23-citation-page.md`). The first two chunks of ND-IT-001 both span pages 1 and 2.
2. **The validator accepts a source that only shares a few words.** Its last test (`_answer_has_grounded_signal`) passes when three words of four letters or more are anywhere in the source. A cover page or a scope section names the document's whole subject, so it passes for almost any claim about that subject.
3. **All cited sources are read as one text.** A claim cited to source 1 passes when source 2, cited elsewhere in the answer, holds it.
4. **The label follows the number, not the content.** A sentence is "verified" when it has a citation number (DEC-048).

`tests/unit/test_claim_source_rebind.py` reproduces 2 and 3 with an invented document. The saved dev drafts have one such claim: ND-IT-001 again, cited to the chunk of pages 1 and 2 (purpose and scope), while the table on page 2 holds it.

## Fix, behind `RAG_CLAIM_SOURCE_REBIND_ENABLED` (default `true` since 2026-12-18, DEC-060)

- **Measure:** the share of a claim's words and word pairs that the best passage of a source holds, 0 to 1 (`claim_coverage`).
- **Rule:** a claim is cited to another retrieved source only when all of these hold:
  - its own cited sources hold less than 0.5 of it;
  - the other source holds at least 0.2 more;
  - the other source, alone, passes the claim validator.
- The words of the answer stay; only the marker moves. Candidates are the sources already in the prompt, which are permission-filtered, and the citation step checks the permission again.
- It runs before the relevance check and the claim validator, so both read the right source. No LLM call; a few milliseconds.

## Measured offline

**Choosing the limits,** on the 303 distinct pairs of claim and sources in the 1,000 answered dev drafts (rental 3 and 2026-12-13). "Found" is the share of the 1,316 cases where the right citation was swapped on purpose for another source of the same prompt.

| Own below | Margin | Recorded citations moved | Swapped citations found |
|---|---|---|---|
| 0.5 | 0.15 | 9 | 88% |
| **0.5** | **0.2** | **3** | **84%** |
| 0.5 | 0.25 | 0 | 78% |
| 0.4 | 0.2 | 1 | 83% |
| the score of `evidence_text`, own at most half of the other | | 3 | 73% |

Of the 3 moved, one was cited wrongly and is now right. The other two are one rule on overtime, held by both the table and a worked example; in the replay below the validator condition leaves them where they are.

**Replay** of all 1,826 saved drafts (34 runs, corpus v3 dev and `repro_hv4_dev`), flag off and on:

- 4 drafts move a citation: one claim (ND-IT-001), in the four runs of variants `a` and `v9a`. All 4 moves are right.
- No draft's outcome changes, and no item's grade changes.
- The fault is rare on dev, so this replay shows that the flag does no harm there, not how much it helps in use.

## Every moved citation, for the owner (DEC-060, 2026-12-19)

`replay_claims.py --rules --fix rag_claim_source_rebind_enabled` now lists each moved citation in `moved_citations`, as `<item>#<draft> SOURCE_a p.N -> SOURCE_b p.M, same|other document (<draft outcome>)`, with no text. Run on **every dev run with traces: 44 runs** (rentals 1, 2 and 3, and 2026-12-13; corpus v3 dev and `repro_hv4_dev`), 2,002 items and 2,254 drafts, today's defaults otherwise:

| Item | Moved | Same document | Drafts | Draft outcome | Runs |
|---|---|---|---|---|---|
| DEV3-080 | `SOURCE_2` p.1-2 -> `SOURCE_3` p.2 | yes | 4 | answered | rental 3, variants `a` and `v9a`, both jobs |

- This is the ND-IT-001 claim above: from the purpose-and-scope chunk to the table that holds it.
- The 4 drafts are graded wrong with the flag and without it, for a part the move does not touch. No item's grade changes and no draft's outcome changes. Rentals 1 and 2 add 10 runs and no move.
- **For the owner's reading:** the claims and the sources of the 4 drafts are in `C:\dev\eaka-private\t23\moves-detail.json`. The decision to turn the flag on comes before T13. Rental 4's traces get the same replay (`rental-4-checklist.md`).

## Not fixed

- **A claim that no retrieved source holds** keeps its citation and its label. A limit on the coverage alone was tried: at 0.2 it marks 0 of 303 recorded claims, but finds only 22% of the claims whose true source was taken away. At 0.3 it finds 61% and marks 3 right claims. It is not built.
- **Judging each claim alone** with the validator would fail claims in 4 dev items: 3 wrong answers (DEV3-007, 023, 055) and 1 correct one (DEV3-029, in 15 runs). Not taken, since it blocks a correct item.
- The limits were chosen on the same drafts as the replay, so they are confirmed only by a fresh run: the next rental's traces, replayed with the flag on.

## Reproduce

`replay_claims.py --rules --fix rag_claim_source_rebind_enabled` on the runs' traces. `--attach` also moves the citations that the tool itself adds for grading; they are not in the counts above.
