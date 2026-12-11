# Việc 10: retrieval metrics without the LLM, and the rental plan -- 2026-12-10

Prepared, not run end-to-end. The code of (a), (b) and (c) is in, behind settings that keep today's
behaviour (`ENVIRONMENT_VARIABLES.md`); the rental is planned in `docs/ops/cloud-eval.md`, "Rental 3".
Result (2026-12-11, "Rental 3 result"): (a), (b), (c) and the chunk headers lose against base and are
dropped (DEC-055).

## The tool

`scripts/diagnostics/retrieval_metrics.py --set <set> --trace <traces> --out <json outside the
repo> [--rerank <cross-encoder>]` reads the recorded top 20 of each item (permission-filtered,
each chunk marked whether its version applies at the item's date). Per item it gives:

- the gold rank: the first chunk of an item document, of a version that applies, that holds a
  required value as the grader reads it;
- whether every required value is in those 20;
- whether every required value reaches the prompt under each packing: 5 sources / 2 per
  document (now), 5 / 3 (`RAG_PROMPT_CHUNK_SELECTION=per_document_3`), 6 / 3 (variant a);
- with `--rerank`: the same after a cross-encoder orders the 20 (variant b), plus the seconds
  per question;
- `as_run`: every required value in the chunks the run put in the prompt. The trace records
  their text from rental 3 on, so a run with the (a), (b) or (c) settings is measured on its own
  traces; on the rental 2 base `as_run` is 46, the 5 / 2 figure.

Checks:
- the simulated 5 / 2 packing equals the recorded selection on every item of all four runs
  (`run_is_5x2`);
- `tests/unit/test_retrieval_metrics.py` checks that the packing is `_simple_select_hits`.

Only an item document's chunk counts, because the grader wants an item document cited. A value
the prompt holds only through another document does not count.

## Variant (a), packing: measured offline on both bases

Items with required values: corpus v3 dev 64, `repro_hv4_dev` 11.

**Corrected 2026-12-10:** the first figures matched a group D item to its refusing twin's record (the twin has no required value and was filtered out before matching). `retrieval_metrics.py` now matches on every item; the figures below are the corrected ones. Before: 56 in the top 20, 46 at 5 / 2; the gains of each packing are unchanged.

| | cv3 local | cv3 rental 2 | repro (both) |
|---|---|---|---|
| every value in the top 20 | 61 | 61 | 11 |
| every value in the prompt, 5 / 2 (now) | 51 | 51 | 11 |
| 5 / 3 | 55 (+001, 008, 021, 027) | 54 (+001, 008, 021) | 10 (RH-005 loses one) |
| **6 / 3 (a)** | **56** (+ 039) | **55** (+ 039) | **11** |

- **6 / 3 loses no item** on either set or machine; 5 / 3 loses RH-005.
- **Packing cannot help** where a value is in none of the 20: 004, 005 and 007, on both
  machines (the recall layer).
- **In the 20 but not in the prompt at 5 / 2,** both machines: 001, 008, 016, 021, 027, 039, 056,
  058, 076, 079. 6 / 3 brings in 001, 008, 021, 039 (and 027 locally).
- **The token budget is not simulated:** prompts were at most 2,816 of 8,192 tokens (Việc 7),
  so one more chunk fits.
- **Settings:** `RAG_SIMPLE_PROMPT_SOURCES=6`, `RAG_SIMPLE_CHUNKS_PER_DOCUMENT=3` (defaults 5
  and 2).

## Variant (b), a cross-encoder on CPU over the top 20

- **DEC-025:** the pipeline has no cross-encoder. This is a measurement; using one needs the
  owner's decision.
- **Setting:** `RAG_SIMPLE_RERANK_ENABLED=true` puts the first `RAG_SIMPLE_RERANK_CANDIDATES`
  (20) hits, after the version filter, in the order of the configured reranker before packing.
  With `RERANKER_PROVIDER=sentence_transformers` that order is the model score plus the lexical
  alignment, the app's reranker; `--rerank` here orders by the model score alone.
- **Models:**

  | Model | Size | Notes |
  |---|---|---|
  | **`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`** (proposed) | 118M parameters, about 470 MB in fp32 | multilingual MiniLM, trained on mMARCO (Vietnamese included); already in `data/models` (s5) |
  | `BAAI/bge-reranker-v2-m3` | 568M parameters, 2.3 GB | the `RERANKER_MODEL` default; stronger, about 5 times the compute; too heavy for this 8 GB host with 1 GB kept free |

- **Time per question:** not measured here. The host had 1.5 GB free, and loading the model
  needs about 0.6 GB.
  - Estimate for MiniLM-L12, 20 pairs of up to 512 tokens on a desktop CPU: 0.3-1 s per
    question. bge-m3: 2-5 s.
  - Rental 3 measures it end-to-end: `b`'s time per question against `base`, on the api's CPU
    (Core Ultra 7 270K), and `vm.sh batch` counts the reranker's fallbacks per run.

## Variant (c), each part retrieved alone (items with two documents)

- **Needs the stack:** retrieval runs in the database, so it cannot be done offline.
- **The legacy path already does it:** `information_need_queries`, one retrieval per need,
  `grounded_answer_service.py:899`.
- **Setting:** `RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED=true` retrieves each need for the same
  user (the same permission filter), merges the lists by rank (each list's first, then each
  one's second, each chunk once), then filters versions and packs as now.
- **Việc 7, through the API:** it added DEV3-004.
- **To measure:** rental 3 runs the stack with the setting; `retrieval_metrics.py` reads that
  run's traces.

## The rental

Planned in `docs/ops/cloud-eval.md`, "Rental 3": `base`, `v9`, `a`, `v9a`, `b`, `c`, then `best`
(`v9` and the retrieval variants that win in job 1, a rule fixed before measuring), in two
DEC-027 jobs inside one rental (`vm.sh restack` rebuilds the stacks and restarts Ollama between
them), with `retrieval_metrics.py` on every configuration's traces. About 1.7-2.0 h: 32,000 CP
within 2 started hours, 48,000 past them; two rentals would cost about 64,000.

## Phase C: values outside the top 20

No packing or reranking of the 20 reaches these; they need recall: contextual chunk headers, or
an embedding fine-tuned on the corpus.

- Corpus v3 dev, on both machines: DEV3-004, 005, 007 (corrected: 047, 049, 051, 053 and 055 have
  an item-document chunk at rank 1-2 with every value; the first count matched them to their
  refusing twins).
- Contextual chunk headers, prepared 2026-12-10: `RAG_CHUNK_CONTEXT_HEADER_ENABLED` (default
  off, read by the worker) embeds each chunk under "code | title | section"; the stored text,
  keyword search and prompts are unchanged. On the corpus v3 PDFs, 2-23 text chunks per document
  get a section name. `vm.sh headers` measures it in rental 3 without the LLM: corpus v3 ingested
  again on a third stack, both dates asked with `simple_trace.retrieval_only` on both stacks,
  `retrieval_metrics.py` on each (`docs/ops/cloud-eval.md`, "Rental 3"). It joins rental 3
  because it adds 0-8 minutes (8-13 in all, run while the owner grades job 1).
