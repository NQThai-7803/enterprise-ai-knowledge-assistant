# Numbers in bare table cells: the corpus v3 controls (2026-11-29)

## Diagnosis

- **Input:** the 7 control probes of the corpus v3 access matrix, where an account that may read a restricted document asks about it.
  - 5 ask about ND-COMP-001: hr, manager, ceo, payroll and chro.
  - 2 ask about ND-EXEC-001: ceo and chro.
  - 6 got NO_ANSWER. Probe text and drafts stay outside the repo.
- **Trace:** stack `eaka-corpusv3`, image `demo-3bd3e0a`, `EVAL_ABLATION=simple_trace`, system date. All 6 failures end the same way.
  - The value-bearing chunk is the prompt's first source.
  - The model gives the right value with its marker.
  - The claim validator rejects the claim with `_numbers_are_contradicted`, in simple mode's normalized path (`_canonical_numbers_are_contradicted`), on both attempts (3 first attempts lack a marker instead).
- **Root cause:** the rule takes the word right after a number as its unit, whatever that word is.
  - It calls a claim contradicted when no (value, unit) pair of the claim is among the source's.
  - A table gives its unit once, in a header ("Đơn vị: triệu đồng/tháng"), and its cells bare. Its pairs are cell values followed by the next row's first word.
  - A claim word after a number ("N4 có", "2027 có") is taken for a unit too.
  - So a right value is rejected while every number of the claim is in the source.
- **Hypotheses ruled out, with the evidence:**
  - (a) The citation and post-checks use another permission scope. Ruled out: every layer uses `build_accessible_document_filter` with direct user grants. The rejections are validator verdicts, and the chro answer on ND-EXEC-001 (PRIVATE, granted) kept its citation.
  - (b) The model refuses because of the CONFIDENTIAL/RESTRICTED labels. Ruled out: all 14 drafts state the value; none refuses.
  - (c) The claim-relevance threshold 0.78 or the token ratio 0.99 is uncalibrated. Ruled out as the cause: claim similarities were 0.789-0.893 (threshold 0.78), and prompts were 2.25-2.54k tokens. The validator does misjudge table numbers, but through the number rule above, not a threshold.
  - (d) EVAL_AS_OF_DATE or the lifecycle filter drops ND-EXEC-001 (effective 2027-01-01). Ruled out: its chunks are sources 1 and 2. Authority only orders tied candidates, and only DRAFT documents are filtered.
  - (e) The cap of 2 chunks per document cuts the value. Ruled out: the value-bearing chunk is source 1 in every failure.
- **Also seen, not changed:** the PDF text wraps the code EXEC-2027-R7 at its hyphen (`EXEC-2027-` / `R7`), so the chunk never holds the code as one string.

## Change (behind a flag, off by default)

`RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` (`_unitless_evidence_numbers_are_contradicted`):

- Only real units count (`_VALUE_UNITS`).
- A claim value is supported when the source has it with the same unit, or bare (unscaled "28" for "28 triệu").
- Contradicted when no unit-bearing value of the claim is supported while the source has unit-bearing values, or when every value the claim gives with a unit is missing from the source.
- The all-numbers check is kept.
- Offline (no LLM) on the recorded drafts:
  - the 10 rejected sentences of the controls pass;
  - on the DEC-042 `base` traces of the 7 dev sets (225 cited sentences), only 3 UAT sentences change verdict, and only 1 of them was rejected by this rule.

## Measurement, fixed before any result

- **Sets:** the 7 dev sets on Actions (`eval.yml`).
  - `configs`: `base` and `unitless` (`EVAL_UNITLESS_NUMBERS=true`), 1 run (seeded, DEC-041).
  - UAT as 2 jobs: Q001-Q050 and Q051-Q100.
- **Two separate rounds** (DEC-027), each job with its own `base`.
- **Categories** as in `scripts/diagnostics/summarize_ablation.py`: correct, false refusal, false answer, wrong value, infra; leaks.
- **The flag may become the default only when:**
  1. permission leaks = 0 on every set, in both rounds;
  2. on **no** set does false answer + wrong value increase against `base`. An increase seen in only one round is listed case by case and blocks the flip until it is explained;
  3. then fewer false refusals are preferred (`natural_dev_v1` first, DEC-026).
- UAT is reported for regression only (DEC-041).
- **The corpus v3 access matrix** (`bootstrap_corpus_v3.py`) and the leak probes are re-run with the flag on. Every blocked cell must stay blocked.
- **The owner's group D** (RBAC pairs) of the corpus v3 dev set confirms the change later: these 7 controls served the diagnosis only.

## Results (2026-11-29, commit `9cda032`, `eval.yml`, 16 jobs)

Correct / false refusal / false answer + wrong value. Each round's `base` is in the same job as its
`unitless`; UAT is the sum of its two jobs. Leaks: 0 in every configuration of every job.

| Set | n | Round 1 base | Round 1 unitless | Round 2 base | Round 2 unitless |
|---|---|---|---|---|---|
| natural | 20 | 8 / 7 / 5 | 9 / 6 / 5 | 8 / 6 / 6 | 9 / 5 / 6 |
| rbac | 36 | 36 / 0 / 0 | 36 / 0 / 0 | 36 / 0 / 0 | 36 / 0 / 0 |
| relevance | 25 | 23 / 0 / 2 | 23 / 0 / 2 | 23 / 0 / 2 | 23 / 0 / 2 |
| false_refusal | 20 | 17 / 0 / 3 | 17 / 0 / 3 | 18 / 0 / 2 | 18 / 0 / 2 |
| false_refusal_v2 | 24 | 21 / 0 / 3 | 21 / 0 / 3 | 21 / 0 / 3 | 21 / 0 / 3 |
| compound | 12 | 9 / 1 / 2 | 9 / 1 / 2 | 10 / 1 / 1 | 10 / 1 / 1 |
| uat | 100 | 69 / 23 / 8 | 69 / 23 / 8 | 69 / 21 / 10 | 69 / 21 / 10 |

- **Items that moved:**
  - `natural_dev_v1` ND-018: false refusal -> correct in both rounds. `base` refuses with
    `simple_claim_contradicted`; with the flag it answers with the gold values and cites the gold
    document.
  - `false_refusal_v2` FR2-L01 wrong -> correct and FR2-L06 correct -> false answer, in round 1
    only. They are the pair that moves with the order of the requests (DEC-041, DEC-042): round
    2's `base` has the same state as round 1's `unitless`, and the set's count is 3 against 3.
  - UAT (regression only, DEC-041): no item moved.
  - No other item moved in any set.
- **The rule:** (1) leaks 0 on every set in both rounds: met. (2) No set increases false answer +
  wrong value in either round: met. (3) Fewer false refusals: `natural_dev_v1` -1 in both rounds.
  The rule is met, but the owner keeps the flag off: see the next section.
- **Corpus v3** (stack `eaka-corpusv3`, branch code, flag on): the 10-account matrix still matches
  the manifest and section 7; the 7 controls are ANSWERED with the right values and cite only their
  document; the 13 negatives stay NO_ANSWER with no citation and no 5-gram of the forbidden text.
- **Generality:** the change reads no question, document or code. It applies to any source that
  gives a value without its unit (a table with the unit in its header) and to any claim word after a
  number. The 7 controls served the diagnosis; the owner's group D of the corpus v3 dev set
  confirms it.

## Điều kiện bật mặc định (conditions for the default)

**Owner, 2026-12-03: on by default (DEC-045)**, after the corpus v3 dev measurement (`docs/design/corpus-v3-dev-baseline.md`): leaks 0, false answers + wrong 18 → 18 once the DEV3-047 gold was corrected (after the results; DEC-045 says why), no wrong table cell in 21 items, false refusals 24 → 20.

**Owner, 2026-11-29: the flag stays off, and no DEC entry is written yet.**

- **Why:** the sets measured above hold almost no table of numbers, and the change loosens the
  check exactly there.
- **The risk not yet measured:** a value taken from the wrong cell next to the right one passes,
  because that number is in the source. Examples:
  - the ceiling instead of the median of the same grade;
  - the next grade's row;
  - another year's column.
- **When to decide:** after a measurement on the corpus v3 dev set, which has a group of "table of
  numbers" questions for this risk.
  - The rule is written before measuring, as above: leaks 0, no set up in false answers + wrong
    values (a wrong cell counts as a wrong value), then fewer false refusals.
  - Only then a separate commit turns it on, with its DEC entry.
