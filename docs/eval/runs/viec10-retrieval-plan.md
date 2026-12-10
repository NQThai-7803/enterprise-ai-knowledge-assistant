# Việc 10: retrieval metrics without the LLM, and the rental plan -- 2026-12-10

Prepared, not run end-to-end.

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
  per question.

Checks:
- the simulated 5 / 2 packing equals the recorded selection on every item of all four runs;
- `tests/unit/test_retrieval_metrics.py` checks that the packing is `_simple_select_hits`.

Only an item document's chunk counts, because the grader wants an item document cited. A value
the prompt holds only through another document does not count.

## Variant (a), packing: measured offline on both bases

Items with required values: corpus v3 dev 64, `repro_hv4_dev` 11.

| | cv3 local | cv3 rental 2 | repro (both) |
|---|---|---|---|
| every value in the top 20 | 56 | 56 | 11 |
| every value in the prompt, 5 / 2 (now) | 46 | 46 | 11 |
| 5 / 3 | 50 (+001, 008, 021, 027) | 49 (+001, 008, 021) | 10 (RH-005 loses one) |
| **6 / 3 (a)** | **51** (+ 039) | **50** (+ 039) | **11** |

- **6 / 3 loses no item** on either set or machine; 5 / 3 loses RH-005.
- **Packing cannot help** where a value is in none of the 20: 004, 005, 007, 047, 049, 051, 053,
  055, on both machines (the recall layer).
  - For 047, 049, 051, 053 and 055 (group D), no item-document chunk is in the 20 at all.
- **The token budget is not simulated:** prompts were at most 2,816 of 8,192 tokens (Việc 7),
  so one more chunk fits.
- **No setting gives 6 sources yet:** `_SIMPLE_TOP_K` is 5. Needed: an int setting, default 5.

## Variant (b), a cross-encoder on CPU over the top 20

- **DEC-025:** the pipeline has no cross-encoder. This is a measurement; using one needs the
  owner's decision.
- **The simple path never reranks.** `RERANKER_PROVIDER` only acts on the legacy path, so an
  end-to-end run needs a flag that reorders the hits before `_simple_select_hits`.
- **Models:**

  | Model | Size | Notes |
  |---|---|---|
  | **`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`** (proposed) | 118M parameters, about 470 MB in fp32 | multilingual MiniLM, trained on mMARCO (Vietnamese included); already in `data/models` (s5) |
  | `BAAI/bge-reranker-v2-m3` | 568M parameters, 2.3 GB | the `RERANKER_MODEL` default; stronger, about 5 times the compute; too heavy for this 8 GB host with 1 GB kept free |

- **Time per question:** not measured here. The host had 1.5 GB free, and loading the model
  needs about 0.6 GB.
  - Estimate for MiniLM-L12, 20 pairs of up to 512 tokens on a desktop CPU: 0.3-1 s per
    question. bge-m3: 2-5 s.
  - `--rerank` records the real figure. Run it on the VM's CPU (Core Ultra 7 270K) from the base
    traces of the same rental.

## Variant (c), each part retrieved alone (items with two documents)

- **Needs the stack:** retrieval runs in the database, so it cannot be done offline.
- **The legacy path already does it:** `information_need_queries`, one retrieval per need,
  `grounded_answer_service.py:899`.
- **The simple path needs a flag** that retrieves each need, merges the lists by rank, and then
  packs as now.
- **Việc 7, through the API:** it added DEV3-004.
- **To measure:** run the stack with the flag; `retrieval_metrics.py` reads that run's traces.

## Before the rental (code, flags off by default)

1. **(a):** an int setting for the number of simple-mode sources (default 5), used with
   `per_document_3`.
2. **(b):** a simple-path flag that reorders the hits with the configured reranker
   (`RERANKER_PROVIDER=sentence_transformers`, `RERANKER_MODEL=<mmarco>`) before packing.
3. **(c):** a simple-path flag for per-part retrieval.
4. **Batch configurations:** `base`, `v9` (the four Việc 9 flags), `a`, `b`, `c`, and `best`.

## One rental (RTX 5080, 16,000 CP per hour)

**What it measures:**
- the retrieval-only metrics of (a), (b) and (c);
- end-to-end, each variant and the four Việc 9 flags against the base of the same VM (DEC-026);
- the best combination.

| Step | Minutes |
|---|---|
| Login, `setup`, `qwen3.5-text:4b` only | 13 |
| Corpus v3 and repro stacks | 10-15 |
| Round 1: base, v9, a, b, c (cv3 both dates + repro, about 4 min each, rental 2) | 20 |
| Retrieval-only: `retrieval_metrics.py` on round 1's traces, `--rerank` on CPU | 5 |
| Round 2, in the same order (two rounds per configuration) | 20 |
| `best` (the variants that won, together) and base, 2 rounds | 16 |
| Seal, pull, wipe | 5 |
| **Total** | **about 90 (1.5 h)** |

- **Cost:** 2 billed hours, 32,000 CP; 24,000 CP if billing is per minute.
- **DEC-027:** a variant that loses in this job is rejected. One that wins needs a second job (a
  second rental, 1 h, 16,000 CP) before a default changes.
