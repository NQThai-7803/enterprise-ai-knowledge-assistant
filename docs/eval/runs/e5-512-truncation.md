# Does multilingual-e5-small cut our chunks at 512 tokens? -- 2026-12-25

**Not on corpus v3: 0 of 166 chunks.** The worry was that a chunk holds up to 700 tiktoken tokens
while the model reads 512 of its own. The two counts are not the same size: on this Vietnamese
corpus one tiktoken token is about 0.54 e5 token, so a chunk of 700 comes to about 400. English
goes the other way, and is cut (see "Control").

## Method

`scripts/diagnostics/embedding_truncation.py`: the pipeline's own extraction and chunking
(`cl100k_base`, target 500, max 700), then the e5 tokenizer on `passage: ` + chunk text, special
tokens counted, truncation off. The limit is `max_seq_length` 512 of the model's
`sentence_bert_config.json`. It reads only the tokenizer file: offline, no model loaded, no stack,
nothing changed. "In no vector" is the cut text that the next chunk's overlap does not repeat.

## Corpus v3, 14 PDFs, overlap 75 (the default)

| Document | Chunks | Median | Max | Over 512 | Tokens cut | In no vector |
|---|---:|---:|---:|---:|---:|---:|
| ND-COMP-001 v1.0 | 4 | 330 | 362 | 0 | 0 | 0 |
| ND-CORP-001 v2.0 | 7 | 289 | 337 | 0 | 0 | 0 |
| ND-EXEC-001 v1.0 | 5 | 283 | 344 | 0 | 0 | 0 |
| ND-HR-002 v2.0 | 25 | 291 | 375 | 0 | 0 | 0 |
| ND-HR-003 v2.0 | 16 | 292 | 373 | 0 | 0 | 0 |
| ND-HR-003 v2.1 | 16 | 292 | 373 | 0 | 0 | 0 |
| ND-HR-004 v2.0 | 16 | 282 | 374 | 0 | 0 | 0 |
| ND-HR-005 v2.0 | 15 | 298 | 328 | 0 | 0 | 0 |
| ND-HR-006 v2.0 | 14 | 284 | 323 | 0 | 0 | 0 |
| ND-HR-007 v2.0 | 10 | 288 | 345 | 0 | 0 | 0 |
| ND-HR-010 v1.0 | 7 | 301 | 371 | 0 | 0 | 0 |
| ND-HR-011 v1.0 | 8 | 288 | 336 | 0 | 0 | 0 |
| ND-IT-001 v1.0 | 12 | 302 | 349 | 0 | 0 | 0 |
| ND-ORG-001 v1.0 | 11 | 291 | 394 | 0 | 0 | 0 |
| **All** | 166 | 293 | 394 | 0 | 0 | 0 |

- 47,556 e5 tokens in all, none cut. e5 per tiktoken: median 0.54, highest 0.71.
- tiktoken per chunk: median 534, max 697, so the chunks do reach the 700 limit.
- With overlap 100: 174 chunks, median 289, max 394, none over 512.

## Control: an English PDF

A PDF made for this run from the repo's `SECURITY.md` and `RAG_DESIGN.md` (English, with code
names), to check that the script sees a cut when there is one: 30 chunks, median 650, max 844,
**23 over 512**, 4,197 of 19,179 tokens cut (21.9%), 2,088 of them in no vector. e5 per tiktoken:
median 1.27, highest 1.45. Plain English prose may be cut less; it was not measured.

## What follows

- Vietnamese documents: nothing to fix. Truncation explains no miss on corpus v3.
- English documents: the end of a long chunk is missing from its vector. Keyword search still
  reads the whole chunk.
- Proposal, not made: also bound a chunk by e5 tokens (512 with the prefix) when it is built,
  behind a flag that is off by default. Vietnamese chunks would stay the same; English documents
  would need reprocessing. Worth doing only if English documents are in scope.

Not covered: scanned pages (the 14 PDFs have a text layer) and OCR noise, which may split into
more tokens.
