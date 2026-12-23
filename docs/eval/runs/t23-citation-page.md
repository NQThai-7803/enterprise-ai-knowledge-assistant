# T23a: the page a citation shows -- 2026-12-18

A chunk can hold text of two pages. Until now its citation always showed the chunk's first page. It now shows the page that holds the evidence of the claim.

## Cause

- The chunker fills a chunk up to its token target across pages, and it starts a chunk with an overlap copied from the one before. Either makes a chunk of two or more pages.
- `app/citations/mapper.py` always wrote `page_number = start_page`.

## Change

- The chunker records where each page begins in the chunk's text (`document_chunks.page_offsets`, revision `20261218_0016`).
- The mapper scores the claim against each page's part with the score that already selects `evidence_text`, and shows the best page. The first page stays when no part scores enough, or when the chunk has no offsets.
- The prompt, the retrieval, the answer and the validators are unchanged, so there is no flag. The range form ("trang 3-4") was not built: the evidence page was found for every citation below.

## Corpus v3: chunks over two pages

The 14 PDFs, extracted and chunked by the pipeline's own code. TEXT chunks only; a table-row chunk is always on one page.

| Document | Pages | Chunks | Over 2 pages |
|---|---|---|---|
| ND-COMP-001 | 3 | 4 | 2 |
| ND-CORP-001 v2.0 | 3 | 7 | 3 |
| ND-EXEC-001 | 3 | 5 | 2 |
| ND-HR-002 v2.0 | 8 | 25 | 7 |
| ND-HR-003 v2.0 | 6 | 16 | 5 |
| ND-HR-003 v2.1 | 6 | 16 | 5 |
| ND-HR-004 v2.0 | 6 | 16 | 6 |
| ND-HR-005 v2.0 | 5 | 15 | 4 |
| ND-HR-006 v2.0 | 5 | 14 | 4 |
| ND-HR-007 v2.0 | 4 | 10 | 4 |
| ND-HR-010 | 3 | 7 | 2 |
| ND-HR-011 | 4 | 8 | 3 |
| ND-IT-001 | 5 | 12 | 5 |
| ND-ORG-001 | 5 | 11 | 5 |
| **Total** | 66 | **166** | **57 (34%)** |

No chunk holds three pages. For all 166 chunks, each page's part was found on that page of the PDF (0 misplaced).

## Corpus v3 dev: citations before and after

Saved answers of the dev run of 2026-12-13 (`final`), one round, both dates. Rental 3's `v9` j1 gives the same moves.

| | Citations |
|---|---|
| On corpus v3 chunks | 53 |
| On a chunk of one page (unchanged) | 40 |
| On a chunk of two pages | 13 |
| ... of which the page changes | **10** |

| Document | Page before | Page after |
|---|---|---|
| ND-COMP-001 | 2 | 3 |
| ND-CORP-001 v2.0 | 1 | 2 |
| ND-HR-003 v2.0 | 3 | 4 |
| ND-HR-004 v2.0 | 1 | 2 |
| ND-HR-004 v2.0 | 2 | 3 |
| ND-HR-005 v2.0 | 2 | 3 |
| ND-HR-007 v2.0 | 1 | 2 |
| ND-HR-010 | 2 | 3 |
| ND-IT-001 | 2 | 3 |
| ND-ORG-001 | 3 | 4 |

- **Checked against the PDF pages, all 13 on two-page chunks:**
  - For 10, the citation's `evidence_text` is word for word on the page now shown. Before, that was true of 3.
  - For the other 3 (ND-ORG-001, ND-HR-007, ND-COMP-001) it is joined from pieces of a table or a list, so it is on no page word for word. All its words are on the page now shown, and only some of them on the page shown before.
- **The gold has sections, not page numbers,** so the check is against the PDF text, not against a gold page.
- 11 more citations are on the `repro_hv4_dev` documents, which this count leaves out.

## Documents already stored

Their chunks have no offsets, so their citations keep the first page until they are processed again:

```
python -m app.scripts.reprocess_documents            # lists them
python -m app.scripts.reprocess_documents --apply    # queues them on the worker
```

- A document cannot be searched while it is processed. If processing fails, its status is FAILED and its old chunks are kept; run the command again.
- Old citations in the chat history keep their stored page and excerpt. Their link to the chunk becomes empty (`ON DELETE SET NULL`).
