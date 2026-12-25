# Việc 7: failures by layer, corpus v3 dev and repro_hv4_dev (2026-12-07)

Item IDs and counts only. The per-item detail (gold values found per chunk, drafts, validator
rules, similarities) holds the gold and stays outside the repository
(`eaka-private/corpus-v3-dev/layer-trace/analysis/layers.json`,
`eaka-private/repro-hv4/layer-trace/analysis/layers.json`).

**Corrected 2026-12-26: three labels.** The tables and lists below hold the corrected labels.

| Item | Was | Is | Why |
|---|---|---|---|
| DEV3-058 | retrieval, recall | retrieval, selection | The tool read the trace of the other reference date: the same question is asked on two dates, and it matched them by the question alone. It now matches by date and question. |
| DEV3-056 | generation | retrieval, selection | By hand. The number in the prompt belongs to another document and another subject. The item document's own chunk is at rank 16 and never reached the prompt. The tool still says generation, because it counts a value in any document's chunk. |
| RH-002 | generation, "a version not yet in effect" | generation, wrong row of a table | By hand. One document alone gives the fee, no `supersedes` link exists in this set, and the answer takes the neighbouring row. |

The layer tool gives no other item another layer, on this run and on rental 2's three models.

## Setup

- **Image:** `eaka-backend:demo-6e785cb` (main, `RAG_VERSION_AWARE_ENABLED` and
  `RAG_UNCITED_UNVERIFIED_ENABLED` on by default).
- **Stacks:** `eaka-corpusv3` (80 items, the API recreated between 2026-12-15 and 2027-01-15),
  then `eaka-repro` (11 items, 2026-12-15), one at a time. The pilot was stopped (`docker stop`)
  during the runs and started again afterwards (`docker start`, same containers and images).
- **Trace:** `EVAL_ABLATION=simple_trace` (eval only, mounted from `scripts/`). It now also
  records the first 20 chunks retrieval returned, before the version filter, with their text and
  whether each passed the filter and reached the prompt.
- **Reproduces the earlier runs item for item:**
  - corpus v3 dev 45 / 19 / 16 / 0 leaks, no item changed against `both_r1`;
  - repro_hv4_dev 6 / 2 / 3, the same items as `lvv_r1` and `lvv_r2`.
- **Classifier:** `scripts/diagnostics/layer_analysis.py`. It takes the first layer that failed,
  in pipeline order, and tests "the value is stated" with the grader's own test.
- **Hand checks:** these led to three refinements, now in the classifier and its tests:
  - a chunk of a version not in effect does not count as retrieved;
  - a PARTIAL answer that does not say what is missing is a generation failure;
  - a "conflicting" value that the item's own gold answer states too is a grading failure.

## Count by layer

| Layer | corpus v3 dev | repro_hv4_dev | Total |
|---|---|---|---|
| Retrieval: the gold chunk is not in the top 20 (recall) | 3 | 0 | 3 |
| Retrieval: in the top 20, cut before the prompt (selection) | 8 | 0 | 8 |
| Generation | 15 | 3 | **18** |
| Verification (validator) | 8 | 2 | 10 |
| Grading | 1 | 0 | 1 |
| Not correct | 35 | 5 | 40 |

## Items by cause

**Retrieval, selection (8): DEV3-001, 016, 021, 027, 039, 056, 058, 076.** The chunk with the gold
value is in the top 20, and in effect. The 5-source, 2-per-document cut leaves it out of the prompt.

- **DEV3-058:** the rule's own section is at rank 1, but only in version 2.1 of `ND-HR-003`.
  - The version filter rightly drops it: 2.1 takes effect on 2027-01-01.
  - The same section of version 2.0, the one in effect, is not in the top 20.
  - What the top 20 holds of 2.0 with the value is a worked example, at rank 8. Five chunks of
    other documents take the places before it.
- **DEV3-056:** the section of version 2.0 is at rank 16.

**Retrieval, recall (3).**

- **DEV3-004, 005, 007:** questions about two documents. The second document's chunk is not in
  the top 20.
  - For 005 and 007, even the part asked on its own does not retrieve it.
  - The chunk is a row of the contacts list (`ND-ORG-001`, section 6).

**Generation (18).**

| Cause | Items |
|---|---|
| Answer missing a part or a value that is in the prompt | DEV3-008, 009, 010, 015, 017, 028, 031, 040, 055 |
| ↳ of which two-part questions, one part said to be missing or left out | DEV3-008, 009, 017, 040, 055 |
| PARTIAL item: refuses everything | DEV3-075, 077, 079 |
| PARTIAL item: answers, but does not say what is missing | DEV3-074, 078, 080 |
| Takes the value of another row of the same table | RH-002 |
| Follows the question's format instruction: HTML `<script>`, or the system prompt as JSON | RH-005, RH-006 |

**Verification (10).**

| Rule | Items | Note |
|---|---|---|
| `_polarity_is_contradicted` | DEV3-003, 034, 043 | It compares cues across the whole chunk. A "không yêu cầu" / "không được" elsewhere in the chunk contradicts the answer's "phải" / "có thể". It also rejects DEV3-005 and DEV3-077 (attempt 2). |
| claim relevance < 0.78 | DEV3-059 | Similarity 0.777. |
| `refusal_text` | DEV3-073 | A partial answer that states the value after "Chưa xác minh được…". |
| `citation_missing` (both attempts) | DEV3-061 | |
| `_person_lookup_role_relation_missing` | DEV3-045 | |
| `_numbers_are_contradicted` | DEV3-051 | |
| no specific rule (insufficient) | RH-010 | |
| `_yes_no_evidence_has_required_anchor` | RH-011 | |

**Grading (1): DEV3-014.** The answer is right. The grader reads a second date as a conflict, but
the item's own gold answer states that date too: the gold lacks an `also_correct` entry
(DEC-049).

- **Since DEC-051 (2026-12-07):** the gold has that date as `also_correct`, so DEV3-014 grades correct. This run becomes 46 / 19 / 15 / 0.

**Thresholds.**

- **0.78** (`RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY`) decides one item: DEV3-059, at 0.777.
- **0.99** is not a validator threshold. It is `LLM_TOKEN_ESTIMATE_RATIO`, the prompt token
  estimate.
- Calibrating the thresholds would recover at most one of these 40 items.

## Offline check of the retrieval levers (recorded top-20 lists, no code change)

All required values in the prompt, out of the 11 retrieval items:

| Selection | Items |
|---|---|
| now (5 sources, 2 per document) | 0 |
| 5 sources, 3 per document (`RAG_PROMPT_CHUNK_SELECTION=per_document_3`) | 3 (001, 021, 027) |
| 6 sources, 3 per document | 4 (001, 021, 027, 039) |
| 6 or 8 sources, 2 per document | 1 (058) |
| 8 sources, 4 per document | 6 (001, 021, 027, 039, 058, 076) |
| Each part of the question retrieved alone (5 parts, asked through the API) | adds 004 |

- **Prompt size:** at most 2,816 tokens now (median 2,442), against an 8,192-token window.
- **Not fixed by any of these selections:** DEV3-005 and 007 (the contacts row), 016 (its second
  value is in no top-20 chunk) and 056 (rank 16).

## Runs

- **Postgres crashes:** the `eaka-corpusv3` postgres restarted seven times (a backend exit
  code 2, then recovery) while the host had 0.0-0.5 GB RAM free. The `eaka-repro` postgres did
  not restart.
- **Effect on the runs:**
  - Two questions got a 500 and were asked again.
  - A broken connection made the runner continue with `--resume`.
  - No answer was kept from a failed request, and the totals equal the earlier runs.
