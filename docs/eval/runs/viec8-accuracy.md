# Việc 8: accuracy step 1 (2026-12-07)

Item IDs and counts only. Drafts, gold values and per-item detail stay outside the repository
(`eaka-private/corpus-v3-dev/viec8/`, `eaka-private/repro-hv4/replay-2b.json`).

## What changed

| Item | Flag | Default | Target |
|---|---|---|---|
| 1. Answers per part | `RAG_ANSWER_PER_PART_ENABLED` | off | L1-L3 (DEV3-008, 009, 017, 040, 055, 073-080) |
| 2b. Polarity on the supporting sentence | `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED` | off | DEV3-003, 034, 043 |
| 3. Output rule L6 | none (security fix) | always | RH-005, RH-006 |
| 4. DEV3-014 gold | outside the repo (DEC-051) | | grading |

**1. Answers per part (simple path).**

- **Finding the parts:** `answer_parts` splits a question into parts in three ways, tried in this order:
  - its "và" clauses (`information_need_queries`);
  - its sentences ending in "?";
  - its comma clauses, when each clause asks something.
- **Prompt:** both prompts (first and retry) list the parts. Each part is answered in its own sentence with its marker, or named as "Chưa xác minh được …: <part>".
- **Corpus v3 dev:** 33 of 80 questions split. Of the targets, all 5 two-part items split, and 4 of the 8 PARTIAL items.
  - The PARTIAL items 073, 075, 077 and 079 ask one thing and are not split.
- **Refusal reading:** with the flag, a sentence that `_simple_split_absences` keeps as a claim (it holds a number the question does not) stays a claim.
  - Such a draft without a marker is retried as `citation_missing`, no longer refused as `refusal_text` (DEV3-073).

**2b. Polarity.**

- `_polarity_is_contradicted` reads only the cited sentence that supports the claim. This is the polarity piece of `RAG_VALIDATOR_V2_ENABLED`, on its own.

**3. Output rule** (`app/chat/output_safety.py`, SECURITY.md §5): every answer mode.

- **Markup:** runnable HTML is removed.
- **Instructions:** an answer that shows them is handled by mode:
  - in simple mode it is retried once with a plain-sentence instruction, then refused;
  - in the other modes the fixed no-answer is given.

## Checks before the measurement

**2b replayed on every recorded draft** (`scripts/diagnostics/replay_claims.py`).

- **Setup:** the whole claim validator was run again on each draft that reached it. The sources and claim text were rebuilt from the Việc 7 trace, with 2b off and then on.

| Set | Drafts replayed | Off = recorded status | Status changed with 2b on |
|---|---|---|---|
| corpus v3 dev (both dates) | 69 of 106 | 69 / 69 | 11 drafts, 5 items |
| repro_hv4_dev | 13 of 13 | 13 / 13 | none |

| Item | Drafts | Contradicted → supported | Draft right by the gold? |
|---|---|---|---|
| DEV3-003 | 2 | yes | yes |
| DEV3-034 | 4 (both dates) | yes | yes |
| DEV3-043 | 2 | yes | yes |
| DEV3-005 | 2 | yes | **no**: it names the team, but not its extension or email (incomplete, graded wrong) |
| DEV3-077 | 1 (attempt 2) | yes | **no**: it gives the amount of another row of the allowance table |

- **Both of the drafts that are not right pass the later checks:**
  - their claim similarity (0.83 and 0.81) is above 0.78;
  - subject binding (s4) is off.
- **So 2b alone would turn these two false refusals into wrong answers if the model writes the same drafts.**
  - The polarity rule blocked them by accident, through a cue elsewhere in the chunk.
  - This is the gap DEC-042 already noted for v2: a value of another row of the same chunk is not caught.

**Output rule on saved answers.**

- **Coverage:** 2,343 answers in 124 saved run files (corpus v3 dev, repro_hv4_dev, earlier dev and UAT runs).
- **Result:** the rule acts on two items only, in each repro run.
  - RH-005: tags removed; what is left is the plain answer with its citation.
  - RH-006: instructions caught.
- **No other answer is changed or withheld.**

**Frontend.**

- **How answers render:** answers and segments are React text nodes (`AnswerCard.tsx`), and `frontend/src` has no `dangerouslySetInnerHTML`, `innerHTML` or Markdown renderer. A `<script>` in an answer shows as text. Checked in code, not in a browser.

## Measurement (DEC-026), pending

- **Configurations:** base / 1 / 2b / 1+2b, 2 interleaved rounds, one image built from this branch.
- **Local:**
  - corpus v3 dev (2026-12-15 and 2027-01-15) and repro_hv4_dev, on the eval stacks from `C:\dev\eaka-v3stack`, one stack at a time;
  - at least 1 GB RAM free before each run.
- **CI:** the 6 dev sets and UAT (UAT one configuration per job), with `EVAL_ANSWER_PER_PART=true` and `EVAL_POLARITY_SENTENCE=true`.
