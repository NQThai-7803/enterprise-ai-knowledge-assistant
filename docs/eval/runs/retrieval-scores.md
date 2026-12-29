# Recall@k and MRR of retrieval, corpus v3 dev (2026-12-28)

Item IDs and counts only. The per-item ranks stay outside the repository.

## What was measured

- **Trace:** `simple_trace-base_r1`, both reference dates, recorded 2026-12-07 on commit `83b3d37` with the Việc 8 flags off. Nothing was asked again: no LLM, GPU, Docker or stack.
- **Not today's `main`:** `app/retrieval` changed after that commit. The scores of `main` are NOT_VERIFIED.
- **Questions:** 64 of 80. The other 16 must be refused, so they have no value to find.
- **Tools:** `retrieval_metrics.py`, then `retrieval_scores.py`, both at `f57aa82`.
- **Where:** a cloud workspace with Python 3.12 and `requirements.lock`, without torch and sentence-transformers, which these tools do not load.

## Scores

After the version filter, the order the prompt selection receives:

| Metric | Mean | 95% interval |
|---|---|---|
| Recall@1 | 0.596 | 0.484-0.706 |
| Recall@3 | 0.792 | 0.698-0.878 |
| Recall@5 | 0.896 | 0.826-0.958 |
| Recall@10 | 0.935 | 0.880-0.982 |
| MRR@10 | 0.776 | 0.692-0.854 |

Before the version filter, the order retrieval returned:

| Metric | Mean | 95% interval |
|---|---|---|
| Recall@1 | 0.596 | 0.484-0.706 |
| Recall@3 | 0.776 | 0.680-0.865 |
| Recall@5 | 0.849 | 0.763-0.924 |
| Recall@10 | 0.935 | 0.880-0.982 |
| Recall@20 | 0.974 | 0.940-1.000 |
| MRR@20 | 0.772 | 0.687-0.852 |

The intervals are a percentile bootstrap over the 64 questions, seed 20261231.

## Where the values are lost

| Step | Questions with every required value |
|---|---|
| In the top 20 | 61 of 64 |
| In the prompt | 51 of 64 |

- **Not found (3):** DEV3-004, 005, 007. Each has one value at rank 1 and misses another.
- **Found, not in the prompt (10):** DEV3-001, 008, 016, 021, 027, 039, 056, 058, 076, 079.
  - For 001, 008, 021 and 027 every value is within the first 5 after the filter. The limit of 2 chunks per document leaves one out.
- Every question has at least one required value in the top 20.
- **A wider prompt is not the next step by itself:** 6 sources with 3 per document would bring in 5 of the 10, but variant `a` lost end-to-end in rental 3 and was dropped (DEC-055).

## Checks

- The fields that `retrieval_metrics.py` had before are equal on all 64 rows, and its summary is byte for byte the same.
- `all_top20` 61, `as_run` 51, 5x3 55 and 6x3 56 equal the local column of `viec10-retrieval-plan.md`.
- `test_retrieval_metrics.py`, `test_retrieval_scores.py` and `test_layer_analysis.py`: 30 passed. Ruff check and format: clean.

## Limits

- The interval covers the choice of questions only, not a bias of the set.
- Later flags were tuned on this set, so these scores do not say how unseen questions do.
- The trace holds 20 chunks before the filter, so nothing past rank 10 is reported after it.
