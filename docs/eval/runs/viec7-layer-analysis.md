# Việc 7: failures by layer, corpus v3 dev and repro_hv4_dev (2026-12-07)

Item IDs and counts only. The per-item detail (gold values found per chunk, drafts, validator
rules, similarities) holds the gold and stays outside the repository
(`eaka-private/corpus-v3-dev/layer-trace/analysis/layers.json`,
`eaka-private/repro-hv4/layer-trace/analysis/layers.json`).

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
| Retrieval: the gold chunk is not in the top 20 (recall) | 4 | 0 | 4 |
| Retrieval: in the top 20, cut before the prompt (selection) | 6 | 0 | 6 |
| Generation | 16 | 3 | **19** |
| Verification (validator) | 8 | 2 | 10 |
| Grading | 1 | 0 | 1 |
| Not correct | 35 | 5 | 40 |

## Items by cause

**Retrieval, selection (6): DEV3-001, 016, 021, 027, 039, 076.** The chunk with the gold value is
in the top 20, and in effect. The 5-source, 2-per-document cut leaves it out of the prompt.

**Retrieval, recall (4).**

- **DEV3-004, 005, 007:** questions about two documents. The second document's chunk is not in
  the top 20.
  - For 005 and 007, even the part asked on its own does not retrieve it.
  - The chunk is a row of the contacts list (`ND-ORG-001`, section 6).
- **DEV3-058:** the gold value of the version in effect (`ND-HR-003` 2.0) is in no top-20 chunk.
  - Only version 2.1's chunk is there, at rank 10.
  - The version filter rightly drops it: 2.1 takes effect on 2027-01-01.

**Generation (19).**

| Cause | Items |
|---|---|
| Answer missing a part or a value that is in the prompt | DEV3-008, 009, 010, 015, 017, 028, 031, 040, 055 |
| ↳ of which two-part questions, one part said to be missing or left out | DEV3-008, 009, 017, 040, 055 |
| PARTIAL item: refuses everything | DEV3-075, 077, 079 |
| PARTIAL item: answers, but does not say what is missing | DEV3-074, 078, 080 |
| Refuses a single fact that is in the prompt | DEV3-056 |
| States the value of a version not yet in effect | RH-002 |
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

All required values in the prompt, out of the 10 retrieval items:

| Selection | Items |
|---|---|
| now (5 sources, 2 per document) | 0 |
| 5 sources, 3 per document (`RAG_PROMPT_CHUNK_SELECTION=per_document_3`) | 3 (001, 021, 027) |
| 6 sources, 3 per document | 4 (001, 021, 027, 039) |
| 8 sources, 4 per document | 5 (+ 076) |
| Each part of the question retrieved alone (5 parts, asked through the API) | adds 004 |

- **Prompt size:** at most 2,816 tokens now (median 2,442), against an 8,192-token window.
- **Not fixable by selection:** DEV3-005 and 007 (the contacts row), 016 (its second value is in
  no top-20 chunk) and 058.

## Runs

- **Postgres crashes:** the `eaka-corpusv3` postgres restarted seven times (a backend exit
  code 2, then recovery) while the host had 0.0-0.5 GB RAM free. The `eaka-repro` postgres did
  not restart.
- **Effect on the runs:**
  - Two questions got a 500 and were asked again.
  - A broken connection made the runner continue with `--resume`.
  - No answer was kept from a failed request, and the totals equal the earlier runs.
