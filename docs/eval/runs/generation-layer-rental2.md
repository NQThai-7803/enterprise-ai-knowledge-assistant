# Generation layer on rental 2 base: mechanisms, fix 1, plan (2026-12-10)

**Scope:** the 16 items `layer_analysis.py` puts in the generation layer on rental 2's base (`qwen3.5-text:4b`, commit `381f0e9`, `docs/ops/cloud-eval.md`, "Rental 2 result"): 15 of corpus v3 dev and RH-002 of `repro_hv4_dev`. Read from the rental 2 traces (`simple_trace`: the 20 first chunks with their text, the prompt's sources, every draft and its outcome) and the graded results, on the owner's machine. Only item IDs and counts are written here; the questions, gold and values stay in `C:\dev\eaka-private`.

**Value criterion:** a required value counts as "in the prompt" only in a chunk of an item document, as the grader reads it. `layer_analysis.py` counts a value in any document, so 4 of its generation items are retrieval failures in disguise (row R below).

## Mechanisms

| Mechanism | Items | n | Value in the prompt? | What the accepted or last draft lacks |
|---|---|---|---|---|
| R. Value not really in the prompt (retrieval in disguise) | DEV3-008, 009, 056, 079 | 4 | No: only in another document's chunk (008, 056, 079), or the second item document is in the top 20 (ranks 11, 15, 17) but not packed (009) | The value; 056 and 079 refuse. A generation fix cannot help |
| L14. A value left out when several are needed | DEV3-010, 015, 031, 055 | 4 | Yes: S1 (015, 031, 055) or S4 (010, the item document at rank 5) | 031 and 055: one value of the source sentence the answer quotes from (the same sentence holds the stated and the omitted value). 010 and 015: the answer gives only the verdict ("Không …") and none of the values that qualify it |
| L1. One part answered, the other called absent | DEV3-017 | 1 | Yes, S1 | The second part: the answer says the documents give no such rule while S1 states it |
| Wrong row or column of a flattened table | DEV3-077, 080, RH-002 | 3 | Yes, in a table chunk (S1) | 077 takes the neighbouring row; 080 merges two classification levels' cells; RH-002 says a fee in the row is not stated (refused twice for a missing citation) |
| No explicit yes / no | DEV3-028 | 1 | Yes | The verdict: the answer gives the condition without "Không" |
| PARTIAL item that does not name the gap, or adds a detail | DEV3-074, 078 | 2 | The answerable part, yes | 074: no sentence saying what the documents do not give; 078: the value is right, plus a channel taken from another sentence of the source |
| PARTIAL item written as a refusal | DEV3-075 | 1 | The answerable part, yes | The answerable part: the draft opens with the unverified part and is caught as `refusal_text` |
| Wrong version | none | 0 | | |
| **Total** | | **16** | | |

- **Generation proper:** 12 of the 16 (all rows but R).
- **L14 and the table rows (7 items)** are the largest group: the value is in the prompt and the 4B model answers with fewer values, or the wrong cells, than the question needs. q9 and q14 left out a value on the same 4 correct-on-base items (DEC-054), so a larger model does not remove L14.

## Fix 1: completeness check, then one retry with a hint (implemented, flag off)

`RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` (default `false`; `app/chat/answer_completeness.py`, `GroundedAnswerService._simple_complete`).

- **When:** after the simple path has accepted an answer (it passed claim and citation validation).
- **Check, without the LLM**, four gaps, each named in a hint:
  1. **Verdict:** a question that only asks yes or no (no wh-word, one information need, no "mấy") whose first claim sentence does not open with a verdict word.
  2. **Quantity:** a number or time is asked for ("bao nhiêu", "bao lâu", "tối đa", "khi nào", …), the answer holds no digit and names no part as unverified.
  3. **Unverified part a source holds:** a sentence names something as not in the sources while one prompt source shares at least two of its content words. The hint names that source and says to keep the sentence if the source does not answer it.
  4. **Same sentence:** for each source sentence holding a value the answer states, the other values of the same kind in that sentence (a time, a number with its unit, a bound such as "dưới 2"). The hint lists them and says to include each one the question asks about.
- **Retry:** one more draft, shown the first answer and the hints ("keep every part the sources support, add what is missing"). It goes through the same `_simple_validate`.
- **The new draft replaces the first only if** it is accepted, still states every number of the first, and adds only numbers that a prompt source writes. The last rule exists because the claim check lets through some numbers no source states (a bound read as met). Otherwise, or when the call fails, the first answer stays: the fix can lose a completion, never an accepted answer.
- **Cost:** at most one more LLM call per question, only on questions with a gap.
- **Counters:** `simple_completeness_retry` (asked) and `simple_completeness_used` (the new draft replaced the first).
- **Tests:** `tests/unit/test_generation_completeness.py` (invented sentences: each gap and its negatives; in the service, flag off gives 1 call; a complete retry is used; a retry that drops a number, adds an unquoted number or loses its marker is not, and neither is a failed call).

**Offline reach** (`completeness_gaps` on each item's last accepted draft; the retry itself is not simulated):

| Base | Accepted drafts graded not correct, with a gap | Graded correct, with a gap |
|---|---|---|
| Rental 2 | 7 of 14: DEV3-017, 028, 031, 055, 074 (generation) and 004, 009 (retrieval: the hint cannot help) | 6 of 33: DEV3-019, 022, 025, 037, 061 (same sentence), 060, 061 (verdict) |
| Local (Việc 8) | 9 of 15 | 4 of 31 |

- **At most 5 generation items on rental 2** can be fixed, if the model fills the gap on the retry: 017 (gap 3), 028 (gap 1), 031 and 055 (gap 4), 074 (gap 2).
- **Not reachable:** R (4), the table rows (3), 010 and 015 (no stated value to anchor gap 4), 075 (no accepted draft) and 078 (an added detail is not a gap).
- **Risk on correct answers (6 on rental 2):** their retry can replace them only through validation and the number rules. A changed verdict word or reworded text is not checked by the number rules, so the end-to-end run below must show no correct item lost.

## Fix 2: list the values, then write (proposal only, not implemented)

- **What:** a first call asks, for each part of the question, the values the sources give with their markers (a short list, or "none"); a second call writes the answer from the sources and that list. The list fixes what fix 1 cannot anchor: L14 with no stated value (010, 015) and table rows (077, 080, RH-002: each value with its row label).
- **Why not now:**
  - every question pays a second call (fix 1 pays only on a gap), about double the latency;
  - the output contract changes, and the validators read only the final answer;
  - a 4B model at 512 output tokens risks a truncated list on multi-part questions.
- **If fix 1 leaves L14 and table rows unchanged end to end,** fix 2 is the next candidate, behind its own flag, on the same dev sets.

## End-to-end plan (next rental, not run)

**Run instead in rental 3, 2026-12-11, as `g` against base** (`docs/ops/cloud-eval.md`, "Rental 3 result"):
- DEV3-031 and 074 went wrong → correct in both jobs, as predicted.
- RH-005 went correct → wrong in both jobs: the retry reworded a correct answer.
- Dropped (DEC-055). The plan below is kept for the record.

- **Configurations:** `final` (the configuration rental 3 chooses) and `final+g` (`final` with `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED=true`; `vm.sh batch` already accepts the key). Corpus v3 dev (both dates) and `repro_hv4_dev`, one round per job, two jobs with `vm.sh restack` (DEC-027).
- **Decision (DEC-026):** 0 leaks; false answers + wrong not up on either set; then fewer false refusals. Per item, a change counts when both jobs show it.
- **Also read:**
  - how many questions asked a retry and how many used it: the trace has the extra draft after an accepted one, and the result's answer is the draft that was used;
  - whether 017, 028, 031, 055 and 074 change, and whether any of the 6 correct items with a gap changes;
  - time per question: one more call on questions with a gap.
- **Time:** about 4 minutes per configuration and job, so with setup, stacks, `restack` and `seal` about 60-70 minutes (one or two started hours).
- **Order against held-out v5:** held-out v5 runs once, on the configuration chosen after rental 3 (`docs/ops/heldout-v5.md`). If fix 1 is measured after it, held-out v5 does not include it, and a configuration with fix 1 would need another held-out set before its numbers are published.
