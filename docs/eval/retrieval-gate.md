# The retrieval gate

Does a pull request change what retrieval finds? `.github/workflows/retrieval-gate.yml` answers it on
GitHub Actions with PostgreSQL and e5, without an LLM (`scripts/eval/retrieval_gate.py`).

**State (2026-12-28):** written, with unit tests. It has not run on Actions yet, so there is no
baseline and no score: everything measured is NOT_VERIFIED.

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

A drop does not turn the check red until the owner sets a threshold. Red means a permission leak, no
conclusive permission pair, a baseline changed against its rule, or a run that broke.

## The baseline

`eval-data/uat/retrieval-baseline.json` is a `result.json` taken from the artifact of a run.

- It changes only in a commit that changes nothing else and whose message has a body with the reason.
  `compare` checks this on every commit of the pull request.
- No step writes it: `measure` refuses that path, and `compare` only reads it.
- When the questions, the gold or the corpus manifest change, nothing is compared until there is a new
  baseline.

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
  fixes both (random ids once moved a question, DEC-034). Another CPU can still round e5 differently;
  how much that moves is measured before a threshold is proposed.

## Before it can be trusted

1. Run it 5 times on one commit and report what moves.
2. Commit the baseline, then propose a threshold to the owner.
3. Open a test pull request that breaks retrieval in two ways, in turn, and is closed without a merge:
   - **the right chunk is lost:** the first fused hit is thrown away;
   - **only the rank drops:** the first two fused hits change places. Both still go to the prompt, so
     nothing is lost and only the ranks and MRR can show it.
