# The retrieval gate

Does a pull request change what retrieval finds? `.github/workflows/retrieval-gate.yml` answers it on
GitHub Actions with PostgreSQL and e5, without an LLM (`scripts/eval/retrieval_gate.py`).

**State (2026-12-28):** it runs, in 3 to 6 minutes. Baseline: commit `6c9fe73`, which has the same `app/`
as `main` at `1f3670a`.

## What it does

1. Runs only when the pull request touches retrieval: the list is `WATCHED` in the script. The filter
   is a step inside the job, so an unrelated pull request gets a green check, not a pending one.
2. Loads corpus V2 (9 PDFs) through the real ingestion pipeline into an empty database.
3. Asks the 99 UAT questions that have gold as `staff`, through the real answer path. It stops where
   the prompt would be built (`simple_trace.retrieval_only`).
4. Loads the 4 documents of `rbac_dev_v1` and asks its 18 questions twice: as the account that may read
   the document, then as the one that may not.
5. Compares with the baseline and writes the report to the job summary.

Settings are the defaults of `app/core/config.py`, so a changed default is measured too.

## How to read the report

- **Lost from the prompt / new in the prompt:** whether a chunk of a gold page is among the chunks
  chosen for the prompt.
- **Rank dropped / rank rose:** the rank of the first gold chunk, among all that retrieval returned
  after the version filter. It moves before anything is lost, so it is the more sensitive sign.
- **Recall@5, MRR@10:** as in `docs/learning/rag-evaluation.md`, on that rank. Three questions have two
  gold pages; either is enough.
- **Recall@5 of 98% or more:** the report says that it can hardly show a drop. The ranks and MRR decide.
- **Chunks in the corpus:** a change of chunking shows here first.

## When it is red

The report says first which of these it is.

- **A drop past a limit of DEC-068:** a net loss from the prompt of 2 questions or more; MRR@10 down by
  more than 0.015; or 3 questions or more lost from the prompt, whatever was gained.
- A permission leak, or no conclusive permission pair.
- A baseline changed against its rule, or a run that broke.

A smaller drop is listed and stays green. Red asks for a look: an accepted drop gets a new baseline.

## The baseline

`eval-data/uat/retrieval-baseline.json` is a `result.json` taken from the artifact of a run.

- It changes only in a commit that changes nothing else and whose message has a body with the reason.
  `compare` checks this on every commit of the pull request.
- No step writes it: `measure` refuses that path, and `compare` only reads it.
- When the questions, the gold or the corpus manifest change, nothing is compared until there is a new
  baseline.

## The first measurement

5 runs of `6c9fe73` on 2026-12-28, on three processors (Intel Xeon 6975P-C, Intel Xeon Platinum 8573C, AMD
EPYC 7763). Every question had the same rank in all five.

| | Each of the 5 runs |
|---|---|
| Gold page in the prompt | 79 of 99 |
| Recall@5 | 0.889 |
| MRR@10 | 0.648 |
| Permission leaks | 0 in 135 searches |
| Conclusive permission pairs | 18 of 18 |

In 11 questions a gold page is in the first 5 chunks and not in the prompt, which takes at most 2 chunks
from one document.

## Limits

- **The gold favours EAKA.** It is the pages that EAKA's own reviewed answers cited. It shows a drop, not
  how good retrieval is.
- **Not comparable with `docs/eval/runs/retrieval-scores.md`.** That one ranks values on corpus v3; this
  one ranks pages on corpus V2.
- **The version filter is not tested.** No document of corpus V2 has two versions. Unit tests cover it.
- **Permissions:** 0 leaks means none in these 135 searches. A pair whose permitted account did not find
  the document proves nothing. The report counts the conclusive ones and says when there are fewer than
  in the baseline; with none, the check is red.
- **Ids are fixed, the processor is not.** Equal scores are ordered by document and chunk id, so the gate
  fixes both (random ids once moved a question, DEC-034). Another CPU can still round e5 differently; the
  three above did not move a rank.
- **Without a comparison there is no limit:** when a pull request changes the questions, the gold or the
  corpus manifest, no drop can turn it red until it brings a new baseline.

## Does it catch a broken retrieval?

Yes, in the three ways tried on 2026-12-28. Pull request #199 broke it on purpose, one way at a time, and
was closed without a merge.

| Breakage | The gate | Reason it gave |
|---|---|---|
| The right chunk is lost: the first hit is thrown away | red | 28 questions lost, 11 gained; MRR@10 down 0.2135 |
| Only the rank drops: the first two hits change places | red | MRR@10 down 0.1111; no question lost, Recall@5 unchanged |
| The permission filter is off | red | 76 leaks; no score past a limit |

These are large breakages. A small one stays green on purpose: see the limits above.
