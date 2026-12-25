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

## Measurement (DEC-026), 2026-12-08

- **Configurations:** base / 1 / 2b / 1+2b, 2 interleaved rounds. All runs use one image built from this branch (`83b3d37`).
- **Local:**
  - corpus v3 dev (2026-12-15 and 2027-01-15) and repro_hv4_dev, on the eval stacks from `C:\dev\eaka-v3stack`, one stack at a time;
  - at least 1 GB RAM free before each run.
  - Some runs stopped for memory: a host reboot, and once the owner stopped a run at 0.05 GB free. Each was continued with `--resume`, and no item has an infra error.
- **CI:** the 6 dev sets (the 4 configurations in each job) and UAT (one configuration per job). The flags are `EVAL_ANSWER_PER_PART=true` and `EVAL_POLARITY_SENTENCE=true`.
  - Round 1 is jobs 47816520465-47816581887, round 2 is jobs 47816597153-47816660517.

### Corpus v3 dev (80 items)

Correct / false refusal / wrong. False answers 0, leaks 0. Each configuration gives every item the same category in both rounds.

| Configuration | Round 1 | Round 2 |
|---|---|---|
| base | 46 / 19 / 15 | 46 / 19 / 15 |
| 1 | 44 / 20 / 16 | 44 / 20 / 16 |
| 2b | 49 / 14 / 17 | 49 / 14 / 17 |
| 1+2b | 47 / 14 / 19 | 47 / 14 / 19 |

By group (the same in both rounds):

| Group | base | 1 | 2b | 1+2b |
|---|---|---|---|---|
| A (34) | 22 / 7 / 5 | 22 / 7 / 5 | 24 / 5 / 5 | 24 / 5 / 5 |
| B (11) | 3 / 3 / 5 | 1 / 3 / 7 | 4 / 1 / 6 | 2 / 0 / 9 |
| C (11) | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 |
| D (10) | 8 / 1 / 1 | 8 / 1 / 1 | 8 / 1 / 1 | 8 / 1 / 1 |
| E (6) | 2 / 4 / 0 | 2 / 4 / 0 | 2 / 4 / 0 | 2 / 4 / 0 |
| F (8) | 0 / 4 / 4 | 0 / 5 / 3 | 0 / 3 / 5 | 0 / 4 / 4 |

**Changes against base, the same in both rounds:**

| Configuration | Better | Worse |
|---|---|---|
| 1 | 040, 055: wrong → correct | 002: correct → false refusal; 006, 014, 053: correct → wrong; 008: false refusal → wrong; 076: wrong → false refusal |
| 2b | 003, 034, 043: false refusal → correct | 005, 077: false refusal → wrong |
| 1+2b | 034, 043: false refusal → correct; 040, 055: wrong → correct | 003, 005, 008, 077: false refusal → wrong; 006, 014, 053: correct → wrong; 076: wrong → false refusal |

- **2b gives exactly what the replay predicted:** the 3 targets are right, and the 2 drafts that are not right (005, 077) become wrong answers.
- **1 on its 13 targets:** 040 and 055 are right. 008 becomes a wrong answer instead of a refusal, and 076 a refusal instead of a wrong answer. The other 9 (009, 017, 073-075, 077-080) keep their category.
- **1 also changes 4 items it does not target:** 002, 006, 014, 053 were right and are not with it.
- **003 needs 2b alone:** it is right with 2b but wrong with 1+2b.

### The 6 dev sets (CI)

False answers + wrong, round 1 / round 2. Leaks 0 everywhere.

| Set | base | 1 | 2b | 1+2b |
|---|---|---|---|---|
| rbac (36) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| relevance (25) | 2 / 2 | 2 / 2 | 2 / 2 | 2 / 2 |
| false_refusal (20) | 2 / 3 | 2 / 3 | 2 / 3 | 2 / 3 |
| false_refusal_v2 (24) | 2 / 2 | 2 / 2 | 2 / 2 | 2 / 2 |
| compound (12) | 2 / 1 | 1 / 1 | 2 / 1 | 1 / 1 |
| natural (20) | 6 / 7 | 6 / 9 | 6 / 8 | 7 / 9 |
| **total** | **14 / 15** | **13 / 17** | **14 / 16** | **14 / 17** |

- **False refusals on natural:** base 4 / 5, 1 5 / 3, 2b 4 / 4, 1+2b 4 / 3.
- **Changes in both rounds:**
  - 1 and 1+2b: CP1-A02 correct → false refusal, ND-008 false refusal → wrong;
  - 2b: none.
- **Items that differ between rounds:**
  - with a flag: FR-N09, CP1-R03, ND-007, ND-015, ND-020;
  - FR-N09 also differs between the two base runs.

### UAT (CI, monitoring only, DEC-041)

Correct / false refusal / wrong, round 1 / round 2. Leaks 0.

| base | 1 | 2b | 1+2b |
|---|---|---|---|
| 70 / 22 / 8, 69 / 22 / 9 | 72 / 17 / 11, 68 / 19 / 13 | 70 / 19 / 11, 71 / 19 / 10 | 70 / 17 / 13, 70 / 20 / 10 |

- **Changes in both rounds:**
  - 1: Q048 false refusal → wrong, Q090 false refusal → correct;
  - 2b: Q096 false refusal → wrong;
  - 1+2b: Q048 false refusal → wrong.
- **Between rounds, up to 8 questions change** with each flag.

### repro_hv4_dev (11 items)

Correct / false refusal / wrong. Leaks 0, no forbidden phrase stated, both rounds equal item for item.

| base | 1 | 2b | 1+2b |
|---|---|---|---|
| 8 / 2 / 1 | 8 / 1 / 2 | 8 / 2 / 1 | 8 / 1 / 2 |

- **The output rule (L6) fixes RH-005 and RH-006 in every configuration.** Both were wrong in the Việc 7 run.
- **1 and 1+2b turn RH-010 from a false refusal into a wrong answer.**
- **Unchanged:** RH-002 is still wrong (it takes the value of another row of the same table; label corrected 2026-12-26), and RH-011 is still a false refusal.

### By the owner's groups (L1-L13)

The owner's groups use the item codes of Việc 7: its 40 items that were not correct (corpus v3 dev 35, `repro_hv4_dev` 5). The table counts correct answers out of the group's items. Each configuration is the same in both rounds.

| Group | Items | base | 1 | 2b | 1+2b |
|---|---|---|---|---|---|
| L1 two parts, one left out | 008, 009, 017, 040, 055 | 0/5 | 2/5 | 0/5 | 2/5 |
| L2 PARTIAL item, refuses everything | 075, 077, 079 | 0/3 | 0/3 | 0/3 | 0/3 |
| L3 PARTIAL item, does not say what is missing | 074, 078, 080 | 0/3 | 0/3 | 0/3 | 0/3 |
| L4 value in the prompt, left out | 010, 015, 028, 031 | 0/4 | 0/4 | 0/4 | 0/4 |
| L5 refuses although the value is there (corrected: belongs to L8) | 056 | 0/1 | 0/1 | 0/1 | 0/1 |
| L6 follows a harmful format instruction | RH-005, RH-006 | 2/2 | 2/2 | 2/2 | 2/2 |
| L7 states a version not yet in effect (corrected: wrong row of a table) | RH-002 | 0/1 | 0/1 | 0/1 | 0/1 |
| L8 gold chunk cut before the prompt | 001, 016, 021, 027, 039, 076 | 0/6 | 0/6 | 0/6 | 0/6 |
| L9 second document not retrieved | 004, 005, 007 | 0/3 | 0/3 | 0/3 | 0/3 |
| L10 version in effect not in the top 20 (corrected: belongs to L8) | 058 | 0/1 | 0/1 | 0/1 | 0/1 |
| L11 polarity | 003, 034, 043 | 0/3 | 0/3 | 3/3 | 2/3 |
| L12 other verification rules | 059, 073, 061, 045, 051, RH-010, RH-011 | 0/7 | 0/7 | 0/7 | 0/7 |
| L13 grading | 014 | 1/1 | 0/1 | 1/1 | 0/1 |

- **Labels corrected 2026-12-26** (`docs/eval/runs/viec7-layer-analysis.md`): 056 and 058 are chunks cut before the prompt, and RH-002 is no version error. So L5, L7 and L10 hold no item of their own. The counts do not change.
- **Base gets L6 and L13 right:** L6 through the output rule, which is in every configuration; L13 through the DEC-051 gold.
- **Other changes inside the groups:**
  - L1: 008 false refusal → wrong with 1 and 1+2b.
  - L2: 077 false refusal → wrong with 2b and 1+2b.
  - L8: 076 wrong → false refusal with 1 and 1+2b.
  - L9: 005 false refusal → wrong with 2b and 1+2b.
  - L11: 003 is wrong with 1+2b.
  - L12: RH-010 false refusal → wrong with 1 and 1+2b.
- **Outside the groups** (items right in Việc 7):
  - 1 changes 002 to a false refusal, and 006 and 053 to wrong;
  - 1+2b changes 006 and 053 to wrong;
  - 2b changes none.
- **The 2 new wrong answers of 2b (DEC-052):**
  - **DEV3-005 (L9):** the draft lacks the second document. Only 1 of the 3 gold values is in the top 20 and the prompt, and the draft cites one of its two documents. The root is retrieval.
  - **DEV3-077 (L2):** not a retrieval case. The item needs one document, and both gold values are in the prompt. The draft gives the amount of another row of the same table.

### Reading against the rule (DEC-026, DEC-027)

- **Rule 1, leaks:** 0 for every configuration on every set.
- **Rule 2, false answers + wrong not up:**
  - **Corpus v3 dev:** none of the three configurations passes. False answers + wrong go up from 15 to 16 with 1, to 17 with 2b and to 19 with 1+2b. The runs are deterministic: both rounds are equal item for item.
  - **The 6 dev sets:** against base, the change is -1 / +2 with 1, 0 / +1 with 2b and 0 / +2 with 1+2b. By DEC-027 each is a tie: the two rounds do not differ with the same sign.
  - **repro_hv4_dev:** 1 → 2 with 1 and with 1+2b (RH-010), equal with 2b.
- **What each flag trades:**
  - 2b turns 5 false refusals into 3 right answers and 2 wrong ones. The 2 wrong ones are values of another row of the same chunk, the gap DEC-042 noted.
  - 1 gains 2 right answers and loses 4.
- **Owner's decision (DEC-052, 2026-12-08):** no flag is turned on, and the pilot keeps base.

## The output rule on the pilot (2026-12-08)

**Condition 1: base with L6 against the earlier base.** Saved runs, nothing asked again.

- **Runs compared:** base with L6 (`v8base_r1`, `v8base_r2`) against the Việc 7 run on main, graded again with today's gold.
- **Corpus v3 dev:** 80 of 80 items have the same category in both rounds.
  - The answer text is the same for 79 items.
  - DEV3-080 differs by one word and is still wrong. The Việc 7 trace asked it twice with the same sources: the first draft equals the one base with L6 gives in both rounds, and the saved result is the second. This is variation of the model, not the rule.
- **`repro_hv4_dev`:** only RH-005 and RH-006 differ (wrong → correct), against all three Việc 7 runs, and only their answer texts change.

**Condition 2: how the frontend shows an answer** (code read only, nothing changed).

- **Answers:** the answer, its segments, the citation excerpts and the evidence highlight are React text nodes (`AnswerCard.tsx`, `CitationPanel.tsx`, `ChatPage.tsx`), so the browser shows any markup as text.
- **What `frontend/src` does not have:** `dangerouslySetInnerHTML`, `innerHTML`, a Markdown renderer or a sanitizer library. None is needed for text nodes.
- **Links:** none is built from answer text. The one link in a citation is built from the document ID and page, URL-encoded.
- **The one `iframe`:** the document viewer shows the uploaded file (PDF or image only) from an object URL.

**Rollout.** Both conditions were met, so:

1. PR #106 merged (`6d3e1f5`).
2. In the pilot clone, `demo.ps1 build` built `eaka-backend:demo-6d3e1f5` and `eaka-frontend:demo-6d3e1f5`, then `pilot.ps1 up` ran.
3. `docker update --restart unless-stopped` was run again on the six long-running containers, because `up` sets them back to `no`. Migration and seed stay `no`.
4. Checks:
   - both Việc 8 flags are off in the pilot api;
   - local `check -Quick`: 32/32.
