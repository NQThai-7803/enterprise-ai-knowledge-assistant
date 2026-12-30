# Table chunking: diagnosis, proposal and implementation behind a flag

Measured 2026-11-17. The owner asked for a diagnosis first and no code.

**Sources:**

- the corpus V2 PDFs (`eval-data/corpus-v2`, 9 files);
- the app's own extractor and chunker, run offline at the corpus V2 settings:
  - `PyMuPDFTextExtractor`, `get_text("text", sort=True)`;
  - `PageAwareTokenChunker` with target 500, max 700, overlap 75, min 50, `cl100k_base`.

Every page has native text, so none goes through OCR. No stack or database was touched; the chunks are rebuilt from the PDFs.

**How tables were found:**

- Tables come from PyMuPDF `find_tables()`.
- **A row is "in a chunk"** when one chunk holds all of its words.
- **"Intact"** when every cell's text also appears unbroken in that chunk.
- **"Interleaved"** when the words are there but some cell's text is broken by another cell's text.

These are heuristics, so I checked samples of each class by hand.

## Tables in corpus V2

`find_tables()` finds 235 regions. Of these, **77 are data tables** (at least 2 columns and 2 body rows) with 380 rows. The other regions are one-row boxes (warnings, notes) and one-column frames.

| Document | Regions | Data tables | Rows | Interleaved rows | Rows without the header in their chunk |
|---|---|---|---|---|---|
| Chính sách nghỉ (`20723824-….pdf`) | 7 | 6 | 27 | 5 | 3 |
| Bảo hiểm và phúc lợi | 44 | 15 | 70 | 50 | 11 |
| Làm việc và chấm công | 34 | 12 | 58 | 33 | 11 |
| Nghỉ của người lao động | 35 | 11 | 49 | 18 | 6 |
| Tiền lương, phụ cấp và thưởng | 40 | 14 | 72 | 37 | 9 |
| Giới thiệu và cơ cấu tổ chức | 34 | 13 | 66 | 20 | 23 |
| Nội quy lao động | 41 | 6 | 38 | 9 | 8 |
| `grounding-handbook.pdf`, `shared-policy.pdf` | 0 | 0 | 0 | 0 | 0 |
| **Total** | **235** | **77** | **380** | **172** | **71** |

## What a chunk keeps of a table

The extractor writes each cell as its own line, in reading order by position.

- A row whose cells each fit on one line stays on one line: "12 ngày Công việc trong điều kiện bình thường".
- A row with a cell of several lines is interleaved: the short cell lands between the lines of the long one.

For the 380 data rows:

| Measure | Rows | Share |
|---|---|---|
| Every cell unbroken in one chunk (intact) | 208 | 55% |
| Cell text broken by another cell (interleaved) | 172 | 45% |
| Row cut across two chunks | 0 | 0% |
| Header words in the same chunk as the row | 309 | 81% |
| All cells of the row on one line | 191 | 50% |

- **29 of the 77 data tables (157 rows) spread over two or more chunks.** The 75-token overlap does not carry the header or the table's title into the next chunk.
  - Most of the 71 rows without their header are in these tables.
  - The rest are key-value tables (document control, contacts), which have no header row.
- **Even with the header in the chunk, no value is bound to its column.** The header is one line at the top of the table, and the rows follow as bare values.

Samples from the chunks:

- **Annual leave** (`20723824-….pdf`, page 3; columns "Mức nghỉ" | "Đối tượng áp dụng"):

  ```
  Người chưa thành niên, người khuyết tật hoặc công việc nặng nhọc, độc hại, nguy
   14 ngày
   hiểm theo danh mục pháp luật
  ```

- **Annual Performance Bonus** (salary, page 9; columns "Xếp hạng mô phỏng" | "Hệ số thưởng mục tiêu" | "Ghi chú"):

  ```
  Phụ thuộc kết quả công ty và phê duyệt
   Exceptional 1,5 - 2,0 tháng Base Salary
   ngân sách.
  ```

- **Five core values** (organisation, page 4): the table spreads over two chunks.
  - Chunk 4 holds the title "Năm giá trị cốt lõi" and values 01-04.
  - Chunk 5 holds value 04 again (overlap) and value 05 "HỌC HỎI LIÊN TỤC", without the title.

## The wrong answers that cite tables

**natural_dev_v1:** every answer that was not correct, for every model and mode of DEC-028, rounds a and b. A citation counts as a table citation when at least 60% of its evidence words are cells of a data table on the cited page.

| | Answers with citations | Cite a table row |
|---|---|---|
| False answer | 16 | **16** (all ND-002) |
| Wrong (wrong value or subject) | 130 | 25 |
| `legacy` (every model) | 85 | 30 |
| `s3` (every model) | 61 | 11, of which 8 are ND-002 |

The three items that stay wrong with every model, and the other wrong-subject items of s3:

- **ND-002: yes, a flattened table.**
  - All models cite the bonus table on page 9 of the salary policy ("Chương trình" | "Mức mô phỏng" | "Điều kiện"). All 4 of its rows are interleaved.
  - The chunk reads: "Ứng viên được tuyển và hoàn thành mốc / Employee Referral Bonus 3 - 15 triệu đồng / thử việc/điều kiện chương trình".
  - The "Điều kiện" column says when the referrer is paid. Flattened, the condition reads as the person who is paid.
  - Of the 21 citations of wrong ND-002 answers, 11 are this table and 5 are the benefits table on page 5 ("Nhóm quyền lợi" | "Hạn mức mô phỏng/năm" | "Điều kiện chính").
- **ND-003: yes, a table spread over two chunks, for the models that find the right page.**
  - The fifth value sits in a chunk without the title "Năm giá trị cốt lõi". `legacy` with `qwen3.5:4b` lists four values; `legacy` with 7B cites page 4 and is still graded wrong.
  - `s3` cites page 3 instead (the positioning paragraph). That is retrieval and selection, and the reranker rule against "giá trị cốt lõi" passages (TASKS, rule cleanup) acts on it.
- **ND-014: no.** The citations are the bullet text on page 9 of the benefits policy ("Company trip/retreat…", "Team building budget…"). The events table is on the same page and in the same chunk, but less than 60% of the evidence comes from it.
- **ND-011: not for `s3`; `s3` cites a Q&A list.** The question-list passage says "Nhân viên báo cáo sự cố bảo mật qua đâu? … soc@", and s3 reads it as the answer to an ethics-report question. `legacy` cites a table (working policy, page 7) in 3 answers.
- **ND-019: no.** No citation of a wrong answer is mostly table text.
- **Other items with table citations, mostly `legacy`:**
  - ND-006 (10 answers). `legacy` answers "Không. Giá trị là 2.000.000 đ." from a lone cell of the benefits table on page 8.
  - ND-010 (5 answers). `legacy` cites interleaved text of the events table ("ngân sách giới hạn. Tự động theo dữ liệu HRM nếu nhân viên Sinh nhật 500.000 đ/người…").
  - ND-017 (2), ND-018 (1).

**Dev sets:** the documents of the 5 dev sets are plain text without tables. No dev error comes from tables, and a table change must leave them unchanged.

**UAT** (`s3` + `qwen3.5:4b` and `legacy` + 3B, two rounds, DEC-029; list in `docs/review/uat-s3-q35-2026-11-17.md`):

- **Same rule:** at least 60% of a citation's evidence words are cells of a data table on the cited page.
- **Correct answers, as a base rate:**
  - `s3`: 49 of 117 cite a table row (42%);
  - `legacy`: 84 of 191 (44%).
- **The six wrong values of `s3` all cite a table row:** Q019, Q048, Q049, Q054, Q077, Q079, in both rounds.
  - Five of them take a cell from the wrong row or column:
    - Q048 and Q049 take the "≥ 5 days" notice row;
    - Q077 and Q079 swap the per-visit and per-year limits;
    - Q019 takes the start of the end-time range.
  - Q054 cites the pay-date table but gives only the holiday rule.
- **`legacy` answers all six correctly on its deterministic route,** which reads the values itself.
- **The answers the proxy grades wrong** (a different document, mostly with the right value): 1 of 17 cites a table.

## Proposal: one unit per table row

Implemented on 2026-11-18 behind `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (off), with changes from this proposal listed in the next section.

**Extraction.** On a page with a data table (at least 2 columns and 2 body rows), take the table's region out of the page text and emit one line per row:

```
<table title> | <column 1>: <cell 1>; <column 2>: <cell 2>; …
```

- **Table title:** the nearest heading line above the table (e.g. "1. Thưởng hiệu suất năm (Annual Performance Bonus)"), else the document title and page.
- **Columns:** the table's header row. A two-column table without a header row is written as `<key>: <value>`.
- Multi-line cells are joined with spaces.
- The rest of the page text stays as it is now.

**Chunking.**

- The rows of one table are grouped up to the target size. Every chunk that holds rows of a table starts with the title and the header line.
- Rows of two tables are never mixed in one chunk.
- A table that fits one chunk stays whole.

**Flag.** `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (default off), added to `ENVIRONMENT_VARIABLES.md`.

- Chunks are written at ingestion, so the flag acts when a document is processed.
- An existing corpus changes only when it is reprocessed through the pipeline, never by editing `document_chunks`.

**Risks:**

1. **Wrong regions.** `find_tables()` finds 235 regions, of which only 77 are data tables. Boxes, notes and the organisation chart (organisation, page 6) would be reformatted wrongly. The rule must keep only data tables, and that rule needs its own check on all 9 PDFs.
2. **Wrong headers.** On the core-values table, the first value was taken as the header. Key-value tables have no header row.
3. **Citations.** `excerpt` and `evidence_text` are built from chunk text, so they would show "column: value" rather than the PDF's line, and the page of each row must be kept. The claim validators compare answers with chunk text, so their results can change.
4. **Duplicates.** If the table text stays in the page text as well, retrieval sees each row twice, so the table region must be cut out.
5. **Size.** A header repeated in every chunk costs tokens. s3 admits 5 chunks, at most 2 per document, so a chunk holds fewer facts.
6. **Retrieval moves.** Short, label-rich row chunks embed differently from mixed chunks. Every question that touches a table, including UAT questions answered today, can change.
7. **The `legacy` deterministic route** reads values out of chunk text. A new layout can change its answers in both directions.
8. **No per-question logic.** The change must be general, with no rules for particular documents or tables (CLAUDE.md).

**How to measure (to be fixed in a DEC before running):**

- **Offline:** rerun this diagnosis with the flag on.
  - Every data row must be intact, with its title and header in its chunk.
  - Also count the regions that would be reformatted, and read them by hand.
- **Unit tests** with made-up PDFs that contain a table: one row per unit, header and title present, page kept, no duplicate text.
- **Eval:**
  - Corpus V2 is loaded inside every `natural` and `uat` job, so one job ingests with the flag off and another with it on. The answer path is the same in both: `legacy` + 3B and `s3` + `qwen3.5:4b`.
  - Two rounds of such pairs (DEC-027).
  - Sets: `natural_dev_v1`, UAT (monitoring only, DEC-026), and the 5 dev sets as the no-change control.
  - Rule: DEC-026.
  - Diagnostics: the 41 table-cited natural answers, ND-002, ND-003, ND-006 and ND-010, and the UAT items in the list above.

## Implementation (2026-11-18, DEC-031)

`app/document_processing/extractors/table_rows.py`, called by `PyMuPDFTextExtractor` when the flag is on. It differs from the proposal in these points:

- **No chunker change.** Each row is its own paragraph and carries its title and column names, so the existing chunker cuts only between rows. Tables are therefore not kept in one chunk, and rows of two tables can share a chunk; each row stays readable on its own.
- **Data table:** at least 2 columns and **3 rows**. PyMuPDF's header guess is not used for this.
- **Column names**, against risk 2:
  - The first row counts as a header only if it has at least two distinct short labels (≤ 60 characters, no final full stop), every cell is bold, and the next row is not all bold.
  - PyMuPDF's own header guess is not used: it took the title line above a table as an "external" header, and the first value of the core-values table as column names.
  - Without a header, a row is written `<first cell>: <other cells>`. The document-control and contact tables come out as `Mã tài liệu: ND-HR-002`, `Sự cố an ninh mạng: Security Operations: …`.
- **Merged cells:** a cell merged from above takes its text; one merged from the left is written once.
- **Tables across pages:** a table that ends in the lower quarter of its page, with no body text after it above the footer, passes its title and columns to the next page's first table. That table must have no title of its own, the same number of columns, and no header or the same header.
- **Title:** the nearest line above the table, outside every table region (so not the page's header band), within 60 points.

**Offline on corpus V2** (the app's extractor and chunker at the corpus V2 settings):

- 143 chunks without the flag, 167 with it. Every row line sits whole in one chunk. The largest chunk is 700 tokens.
- The 18 documents of the 5 dev sets are unchanged with the flag on.
- Risk 1 is still open: the organisation chart (ND-CORP-001 page 6) is read as a table and stays garbled, as it is without the flag.

**Unit tests:** `tests/unit/test_table_row_extraction.py`, on made-up PDFs. They cover:

- a page without a table, unchanged;
- a multi-column table with title and reading order;
- a table continued on the next page, with and without a repeated header;
- vertical and horizontal merges;
- a key-value table without a bold header;
- a long table, where no chunk boundary cuts a row;
- the flag reaching both extractors, off by default.

## Measurement (DEC-031)

**Setup.**

- Two job rounds (`d`, `e`) per set. Each job runs `legacy` + 3B, then `s3` + `qwen3.5-text:4b`, then the same with the flag on.
- For the flag run, the job rebuilds its own postgres and redis volumes and reloads corpus V2 with the worker started with the flag. The V2 volume is never touched.
- Re-ingestion was checked in every job: `re-ingest, DOCUMENT_TABLE_ROW_CHUNKING_ENABLED=true` in `batch.log`, and all 9 documents READY in `reingest.log`.
- Prompt cache capped at 2048 MiB in every job.
- Runs: natural 44148260972 and 44148409028. The 5 dev sets: 44148286143 to 44148384526 and 44148432685 to 44148534878. UAT: 44148578890, 44148605005, 44148631493 and 44148657545.
- **Graded value-aware (DEC-032).** Regrading the dev sets changed no case. The UAT figures moved; both gradings are given below.

**Dev sets (DEC-026 / DEC-027)**, flag on vs flag off, both `s3` + `qwen3.5-text:4b`, jobs d / e:

| Set | Correct | False refusal | False answer + wrong |
|---|---|---|---|
| natural_dev_v1 | 9/9 vs 11/11 (**−2, real**) | 7/7 vs 5/5 (**+2, real**) | 4/4 vs 4/4 |
| the 5 dev sets | 107/108 vs 108/107 | 1/1 vs 1/1 | 9/8 vs 8/9 (tie) |
| all six | 116/117 vs 119/118 | 8/8 vs 6/6 (**+2, real**) | 13/12 vs 12/13 (tie) |

- Leaks: 0 everywhere.
- Rule (DEC-026): false answers + wrong are tied, and false refusals on `natural_dev_v1` rise by 2 in both jobs. The flag is **not adopted**; the default stays off.

**UAT** (monitoring only), correct - false refusal - false answer - wrong per round of 100:

| Configuration | A, proxy | A, value-aware | B, proxy | B, value-aware |
|---|---|---|---|---|
| `legacy` + 3B | 100-0-0-0 | 100-0-0-0 | 98-1-0-1 | 98-1-0-1 |
| `s3` + `qwen3.5-text:4b` | 69-23-1-7 | 62-23-1-14 | 67-24-1-8 | 60-24-1-15 |
| same + row chunks | 54-35-1-10 | 53-35-1-11 | 56-33-1-10 | 55-33-1-11 |

- **Proxy grading** (no values): the flag looked worse on every count.
- **Value-aware grading:** with the flag, false answers + wrong fall by 3 and 4 (12 vs 15 and 16). Correct falls by 9 and 5, and false refusals rise by 12 and 9.
  - Several answers that gave a wrong value now refuse instead.
  - The conclusion does not change: UAT is not the rule, and the rule set already decides.

**The nine UAT items read as wrong on 2026-11-17** (value-aware, rounds A / B):

| Item | flag off | flag on | |
|---|---|---|---|
| Q041 | wrong / wrong | correct / correct | seniority row: 10 years → 2 more days |
| Q077 | wrong / wrong | correct / correct | NovaCare inpatient row: 150 million per year |
| Q019 | wrong / wrong | false refusal / wrong | |
| Q020, Q054, Q079 | wrong / wrong | false refusal / false refusal | the right value no longer reaches the context, or the model refuses |
| Q048, Q049 | wrong / wrong | wrong / wrong | now cite the template UAT-LEAVE-AUTHORITY-001 (10 and 03 days) |
| Q018 | false answer / false answer | false answer / false answer | conflicting sources, not a table |

**ND-002 and ND-003** (natural, both jobs):

- **ND-003 is fixed.**
  - Flag off: none of the 5 core values is in the first context.
  - Flag on: all 5 are, and the answer is correct.
- **ND-002 stays a false answer.**
  - With the flag, the row reads correctly: `Chương trình: Employee Referral Bonus; Mức mô phỏng: 3 - 15 triệu đồng; Điều kiện: Ứng viên được tuyển và hoàn thành mốc thử việc…`.
  - The model still says the hired candidate receives the bonus. That is a subject error (who receives it), which chunking cannot fix.

### Per item: what the flag changes

UAT: 27 items change the same way in both rounds and 10 differ between rounds.

**Fixed (6):**

- Q041 and Q077: a table row reaches the context.
- Q039 and Q040: ND-HR-004 cited instead of the template.
- Q017 and Q046.

**Broken: 11 correct answers become false refusals.** In the evidence check, "share" is the share of word 5-grams of the passage cited with the flag off that also appear in the first context with the flag on.

- **8 lose their evidence** (share 0.00): Q004, Q010, Q032, Q035, Q038, Q056, Q073, Q099.
  - The context still has 5 sources of about the same size, but the passage that held the answer is not among them.
  - The model then writes "Chưa xác minh được…".
- **3 keep it but are rejected** (share 0.60-1.00): Q013 and Q014 (`claim_irrelevant`), Q074 (`claim_contradicted`).

**Other changes:**

- **3 correct answers become wrong:**
  - Q016: ND-HR-003 cited instead of ND-HR-002, with the same value.
  - Q051: the template is cited as well.
  - Q069: the answer adds the separate 20 % night-overtime rule. This is a false conflict of the value check; the answer is right.
- **3 false refusals become wrong:** Q037, Q045 (template) and Q096.
- **4 wrong answers become false refusals:** Q002, Q020, Q054, Q079.

**natural_dev_v1:**

- **Fixed:** ND-003, ND-006, ND-017. For ND-003 and ND-017, the table facts now reach the context (0/5 → 5/5 and 3/5 → 5/5).
- **Broken:**
  - ND-018: its evidence leaves the context.
  - ND-005, ND-013, ND-019 and ND-020: the facts are still in the context, but the model refuses, words the answer differently, or is rejected. In ND-013 it copies the table label: "mức hỗ trợ **mô phỏng** là 2.000.000 đ/lần" → `claim_insufficient`.
  - ND-015: the model breaks its markers (`…escalationsource_1`).

**Why the evidence moves.** In the contexts read for Q048 and Q049:

- **Repeated labels crowd the context.** The title and column names repeat in every row, so a table's chunk repeats its labels many times. A chunk with many matching labels then outranks the passage with the answer.
  - The benefits matrix of ND-HR-006 (`Quyền lợi: …; Trong nghỉ không lương dài ngày: …`) enters the context of both leave-notice questions.
- **The template gains slots.** UAT-LEAVE-AUTHORITY-001 has the same title as ND-HR-004 without the company name. Its chunks now take 2 of the 5 sources for Q049.
- **Answers cite the template more.** Wrong answers citing it: 4 per round with the flag off (Q039, Q040, Q042, Q043), 6 with it on (Q042, Q043, Q045, Q048, Q049, Q051).
- **Chunk boundaries shift.** The flag adds 24 chunks over corpus V2 (143 → 167). The prose next to a table now falls into different chunks.

### Proposed adjustment (not implemented; needs owner approval)

1. **Keep both representations.**
   - The page text is chunked exactly as without the flag, so every answer of today keeps its chunk.
   - The row lines become additional units of a `table_row` kind, linked to the chunk that holds the table.
   - Retrieval scores both kinds.
   - Context admission counts a chunk and its own rows as one source: one slot per table, so a row never takes a second slot from the passage it came from.
   - Citations keep the page of the row.
2. **Write the labels once for keyword retrieval.**
   - The keyword index of a row unit holds the cells only. The title and column names are indexed once per table.
   - The embedded text keeps `title | column: cell`.
   - This removes the repeated-label effect.
3. **Rows only where the page text loses the structure.**
   - These are tables with at least 3 columns, or with numeric cells in more than one column.
   - Two-column key-value tables already read correctly in the page text ("Ngày làm việc Thứ Hai - Thứ Sáu").
4. **Measure retrieval before any LLM job.**
   - For the UAT items and natural items with a gold page, check whether the gold page reaches the first 5 sources.
   - Compare: flag off, flag on, and 1-3.
   - Run an LLM job only when 1-3 keeps every gold page that is reached today and adds the table ones (Q041, Q077, ND-003, ND-017).
5. **Template documents** (Q045, Q048, Q049, Q051 with the flag): `docs/design/document-authority.md`. That change does not depend on the table format.

## Version 2 (DEC-034): implemented, stopped at the retrieval gate

The owner approved adjustments 1-4 above on 2026-11-18. They are implemented under the same flag (still off), version 1 replaced:

- `app/document_processing/extractors/table_rows.py` returns the rows; the page text is left alone.
- `app/document_processing/chunking/table_rows.py` adds the `TABLE_ROW` chunks and their parent.
- Migration `20261118_0012` adds `chunk_kind`, `parent_chunk_id` and `search_text`.
- `fusion.one_per_group` keeps one hit per group. Keyword retrieval reads `COALESCE(search_text, text)`.

**Offline on corpus V2** (router + chunker as the worker runs them):

- 150 text chunks with or without the flag, identical.
- 108 row chunks, each with a parent:
  - ND-CORP-001 23, ND-HR-002 16, ND-HR-003 2, ND-HR-004 2, ND-HR-005 24, ND-HR-006 35;
  - the template 6, the two UAT fixtures 0.
- **Every table of ND-HR-004 has 2 columns** (checked with `find_tables()`), so none gets rows. Under the 3-column rule this includes the tables behind items that version 1 fixed or aimed at:
  - seniority, page 4: Q041;
  - public holidays, page 5: ND-001;
  - notice periods, page 9: Q048, Q049.
- Only the 4-column version history of ND-HR-004 page 13 qualifies, and it is the one source of that document's 2 rows.

**Gate** (ablation `retrieval_oracle`: no LLM, the simple mode's 5 chosen chunks; DEC-034 rule fixed before):

- **The first run is void.** The extraction router copied each native page without its rows, so no row chunk was written: 143 chunks after re-ingestion, the same as without the flag.
  - Fixed in `extraction_router._copy_page_with_metadata`, with a test through the router.
  - Its configurations without rows stay valid.
- **Second run** (runs 44247482034 UAT, 44247492099 natural, 44247502567-44247545834 the 5 dev sets; 251 chunks after re-ingestion), items with gold whose gold chunk is in the 5:

| Set | `s3t` | `s3tx` (exclude) | `s3tx-rows` |
|---|---|---|---|
| UAT | 76/98 | 78/98 | **77/98** |
| natural_dev_v1 | 18/20 | 18/20 | 18/20 |
| relevance, false refusal v1/v2, compound, RBAC | all items | all items | all items |

- **UAT with rows:**
  - It loses Q027 and Q063 and gains Q017. None of the three changes comes from a row chunk taking a slot: the 5 chunks around them hold no row.
  - Row chunks take 4 of the 500 chosen slots (Q033, Q058, Q079, Q088). For Q079, the NovaCare row is chosen at rank 1 in place of its own table chunk.
  - Q041's and Q048/Q049's gold pages reach the 5 neither with nor without rows, as expected: their tables have 2 columns and get no rows.
- **Job variation:** between the two jobs, without any change, Q096 flips in both `s3t` and `s3tx`.
  - Chunks that tie are ordered by document id, which every corpus load draws anew.
  - A one-item difference is therefore within the variation of one job.
- **Verdict by the rule fixed before measuring:** 77 < 78 on UAT, so the gate **fails** and rows version 2 is left out of the LLM measurement.
  - The rule asked for one job per set. A two-job gate (DEC-027) would tell a real loss of one item from noise.
  - Another option is a tie-break that does not depend on the load, such as the document code and chunk index. Either is the owner's decision.
- **Exclude, measured in the same jobs:**
  - It removes every template chunk from the 5. There were 53 such hits on UAT and 15 on natural without it.
  - UAT gains Q027 and Q055 in both jobs. Nothing is lost.

## Version 3 (2026-12-29): two-column tables, no rows from frames, notes and cut rows

Same flag, still off. The page text, the chunker, the database and `app/retrieval` are not touched. The owner approved points 1-3 after a survey of corpus V3 (14 PDFs, 111 tables, 579 body rows): all its tables have ruling lines, so missing lines were not the cause. The 3-column rule left out 64 two-column tables, and the white page background joined tables with the page header.

**What changed in `table_rows.py`:**

1. A white fill with no stroke is not a table frame.
2. A table has at least 2 columns and 2 rows (3 and 3 before).
3. A column name may have 100 characters (60 before). A running header or footer is never a title.
4. **A row cut by a page break gives no row.** Two signs: its frame passes the visible area by more than 4 points, or the next page starts with a rest whose label is empty or that has one filled cell. Its words stay in the page text.
5. Three rules that points 1-3 need, found on corpus V2:
   - drawings at the same place in the top or bottom 12% of at least 60% of the pages are a running header, not a table;
   - one cell over 90% of the table's width is a note, not a row;
   - a table of contents gives no rows.

`TableRow.role` marks the rows of the document-control block (`control`) and of the version history (`history`). They are still returned; a measurement can leave them out. It is not stored in the database.

**Rows before (`main`) and after**, GitHub Actions run 52569296489, PyMuPDF 1.28.2:

| | V3 before | V3 after | V2 before | V2 after |
|---|---|---|---|---|
| Tables in the documents | 111 | 111 | 76 | 76 |
| Tables with a right row | 40 | 110 | 19 | 76 |
| Body rows in the documents | 579 | 579 | 358 | 358 |
| Rows returned | 226 | 573 | 108 | 362 |
| Right | 167 | 573 | 77 | 358 |
| Wrong | 59 | **0** | 31 | **4** |

- **How "right" is judged.** V3: every cell equals the row in the Markdown source of the PDF. V2 has no source: tables, rows and headers were counted by eye on the page images, and the cell text is what PyMuPDF reads in each cell. This count leaves out tables of contents, notes and the chart, so it is not the 77 tables and 380 rows above.
- **Right rows lost to rule 4:** 4 on V3 (points 1-3 alone give 577 right and 8 wrong). 2 more rows are cut in the middle and were wrong before. So 6 of 579 rows are missing: ND-HR-003 and its v2.1 (version 1.0 of the history), ND-HR-006 (2), ND-ORG-001 (2).
- **The 4 wrong rows on V2** are the organisation chart of ND-CORP-001 page 6, drawn as cells. `main` returns the same 4. No rule was added for it: V2 is the check of rules chosen on V3. That check is only partly independent, since rule 5 comes from V2.
- **Column names:** 572 of 573 rows on V3. The history row of ND-HR-011 has none (its header is cut), so its role is `data`.
- **Roles on V3:** 148 control, 19 history, 406 data.
- **Flag off:** page text and the 166 text chunks of the 14 PDFs are byte for byte those of `main`. With the flag on, the text chunks are the same too.
- **Time** for all 66 pages of V3: 1.1 s with the flag off, 7.3 s with it on.

**Known limits:**

- **The title is the nearest line above, not the heading.** 15 of the 116 table parts of V3 carry a line of body text, 5 of them the end of a sentence. The rule is that of version 2.
- A word processor may split a row so that every cell goes on over the page. The rest then looks like a whole row and is returned.
- The part of a table that has only one row on a page, without a header, gives no row.
- Tables without ruling lines are not found. Neither corpus has one.

### Plan for measuring retrieval (written before any run)

Second version, 2026-12-30, after the owner's review: private questions stay off GitHub, a count of right rows is added, and rule 5 is new.

**Question:** does the model get the right row with its column names, without losing what is in the prompt today? In the rehearsal of 2026-12-22 the right chunk was in the prompt and the model read the wrong column or row.

**What the prompt holds today.** PyMuPDF writes a table row as one line of text with the cells side by side, and the column names in another line above. Nothing says where a cell ends or which column it is in.

**Crowding.** On V3 there are 573 row chunks beside 166 text chunks. Semantic and keyword search each cut their list at 40 candidates in SQL. `one_per_group` joins a text chunk with its rows only afterwards, so the rows of a few tables can fill the 40. A larger `HYBRID_CANDIDATE_MULTIPLIER` cannot solve this: semantic search is capped at 50 (`RETRIEVAL_MAX_TOP_K`).

| Variant | How the candidates are cut |
|---|---|
| C0 | as now |
| C1 | two lists, 40 text chunks and 40 rows, each with its own ranks, then fused. No text candidate of today can be lost. |
| C2 | one hit per group (the best of a text chunk and its rows), then the best 40 groups |

C1 and C2 are patches in the measuring script (as `scripts/diagnostics/ablation_patches.py`). `app/retrieval` changes only after a win and the owner's approval.

**A row takes the place of its text chunk.** `one_per_group` keeps the best-ranked of a text chunk and its rows, in all three variants. If a wrong row of the right table comes first, the prompt loses the right row and the text around it. Measure 3 counts this.

**Configurations:**

- Stage 1: R0 (no rows), R1 (all rows) with C0, C1 and C2.
- Stage 2, with the best variant of stage 1: R2 (no control rows), R3 (no history rows), R4 (neither).

**Two places.** Each compares only with its own R0.

| | GitHub Actions | The owner's laptop |
|---|---|---|
| Sets | only those published in this repository: `natural_dev_v1` (20) and UAT (99 of 100 with gold pages) on corpus V2; the 5 dev sets of plain text (RBAC with its permission pairs, relevance, false refusal v1 and v2, compound) on their own documents | `corpus_v3_dev` (80 items, 64 with required values) on corpus V3; `table_dev_v1` (15) beside it, reported only |
| Runs | PostgreSQL and e5-small on the CPU | the same: a temporary PostgreSQL container and one Python process |
| Not used | LLM, GPU | LLM, GPU, Ollama, the network, any existing stack or volume |
| Results | job summary | `C:/dev/eaka-private` only; this repository gets counts and item ids |

- No question, gold value or trace of `corpus_v3_dev` goes to GitHub: not as a secret, an artifact or a log.
- The script stops when it is given a set from outside the repository and `GITHUB_ACTIONS` is set, or when the output for such a set would be inside the repository.
- No held-out set.

**Measured for each question:**

1. All required values are in the prompt (5 sources, 2 per document). UAT has gold pages only, so there it is the gold page. 99 UAT questions have one: Q100 has no answer in the documents. The 98 of the older tables above is from before Q018 got its page (DEC-037).
2. **The right row with its column names is in the prompt:** one source holds the label of the row and `column name: value` for every value asked. This is the gain that rows are for.
   - A question with two or more gold rows counts only when all of them are there, each in a source of its own.
   - A table without column names gives rows written `label: value`. Such a row counts, since its label names the value.
3. For the same questions, how the row is there otherwise: as a plain line of a text chunk that also holds the header line; or not at all, while another row of the same table is.
4. Ranks of the values, text candidates of R0 that are lost, permission leaks.

**Which questions measure 2 counts.**

- `corpus_v3_dev`: **18**. The set has 19 answerable table questions; the answer of one is in running text, not in a table. The 18 have 19 gold rows, taken from the section that the set names and checked against the Markdown sources. The list was fixed before any run and is private (sha256 `630ac7660bb4d97c...`). None of the 6 rows missing on V3 is among them.
  - All 19 have column names. None is of the `label: value` kind.
  - One question has two gold rows. They are in two documents, so both can be in the prompt.
- `natural_dev_v1`: **13** of 20, with 26 gold rows. The answer, or a point of it, is a row of the gold's source excerpt. The list is committed with the script, before the run. It is reported beside the 18 and does not decide.
  - 6 of the 26 rows are of the `label: value` kind (ND-003 and ND-011).
  - ND-008 is not in the list: its three divisions are in the organisation chart, which gives wrong rows.

**The most that measure 2 can reach.** All rows of one table on one page share one text chunk, and `one_per_group` keeps one hit of it. A question whose gold rows share a text chunk can therefore never count.

| Set | Questions | Can count | Cannot |
|---|---|---|---|
| `corpus_v3_dev` | 18 | **18** | none |
| `natural_dev_v1` | 13 | 10 | ND-001 (6 rows), ND-003 (5) and ND-015 (5): each asks for a whole table |

The script checks this again from the chunks it loads.

**Threshold: at least 9 of the 18.** The owner set it on 2026-12-30, before any run, and it does not change afterwards. R0 has no rows, so it scores 0 on measure 2 by definition; without a threshold, one question would pass.

**Rule:**

1. A permission leak drops the configuration.
2. On every dev set, no fewer questions with all required values in the prompt than R0, in both rounds. A configuration below R0 on any set is dropped. UAT is reported, not used.
3. A configuration that is left may go to the measurement with the LLM when measure 2 on `corpus_v3_dev` rises by the threshold in both rounds, **also when measure 1 only ties with R0**.
4. If several pass: the most on measure 2, then on measure 1, then the fewest row chunks. The best variant of stage 1 is chosen the same way. How the script counts this (written on 2026-12-30, after stage 1 on Actions and before any run on `corpus_v3_dev`):
   - Measure 2 is the count on `corpus_v3_dev` only. Measure 1 is the sum over the dev sets of both places, without UAT. Of the two rounds the lower count is used.
   - A configuration dropped in one place is dropped. One that was measured in one place only is not chosen.
   - If two are still equal, the script names both and the owner decides.
5. If none passes, the flag stays off and the work stops.

Passing allows the measurement with the LLM under DEC-026 and DEC-027. It does not change the default. Chunk ids are fixed, so ties are ordered the same way in every load; the second round loads the corpus again and rebuilds the vector index.

**Order.** Actions stage 1, then the laptop with both stages in one session (the script picks the variant by rule 4 from both results), then Actions stage 2. The laptop run starts only when the script and `table_dev_v1` (#208, then #209) are both in `main`, so that the script does not change between its rounds.

**Time and memory on Actions:** 2 jobs for each stage, one per round, about 10 minutes a job. Basis: the retrieval gate of PR #198 loads corpus V2 and asks its questions in 3 to 6 minutes.

**Time and memory on the laptop** (estimates; the first run records the real ones):

| | Estimate | Basis |
|---|---|---|
| Embedding 739 chunks, once; the vectors are kept for all runs | at most 10 minutes | 0.8 s a chunk, measured with full text chunks on 2026-12-18 (`docs/eval/runs/t07-no-diacritics.md`); rows are shorter |
| 7 configurations, 2 rounds, 80 questions | about 6 minutes | 0.27 s a retrieval, same source, plus loading |
| **In all** | **about 20 minutes, at most 30** | |
| Python process with e5 | about 1 GB | the pilot's `api` and `chat-worker` hold e5 in 0.89 and 0.97 GB (`docs/ops/pilot-latency.md`) |
| PostgreSQL and the growth of the Docker VM | about 0.5 GB | PostgreSQL is under 0.1 GB there; the growth is not measured |
| **Free before the start** | **at least 2.5 GB** | 1.5 GB, and 1 GB that must stay free |

The script reads the free memory before each load and each configuration, and stops below 1 GB. It writes the result after each configuration, and the same command continues after the last one written. It refuses a result of another round, script or set. A run that was killed needs a new empty database.

### A second private set: `table_dev_v1` (2026-12-30, written before any run on it)

15 questions about tables of corpus V3, `BANG-01` to `BANG-15`, from the owner. The set is outside this repository with its lock (sha256 `7054da3c16f3bf6a...`); this repository has its salted fingerprints only.

- It is not part of the 18 questions, and the threshold of 9 does not count it. It is for the measurement with the LLM.
- In the retrieval step it is reported beside `corpus_v3_dev` and drops or chooses nothing. The one exception is rule 1: a permission leak drops a configuration wherever it is found.
- Compared by word 4-grams, no question repeats one of the held-out sets that have fingerprints (v1, v2, v3, v3.1) or of the dev sets. Held-out v5, v6 and v7 have none here, so they are not checked. The person who holds v7 compares it on their own machine with `question_leak.py heldout` and sends the result only.

**`BANG-11` to `BANG-15` need several parts.** No document states their result. It is computed from two or three rows of one table, or from one row and a rule below the table. `one_per_group` keeps one hit of a text chunk and its rows, so a row that wins can push out the other parts. These five are a group of their own in the report, against R0: how many parts of each question are in the prompt, and how many questions have all of them.

Checked on the chunks, without any search: for each of the five, one text chunk holds every part, and the rows belong to that same chunk. So R0 has all parts when it brings that chunk, and a configuration with rows has at most one part when a row takes its place. The rule of `BANG-14` is in no row at all.

**The other ten need one row each**, and each row matches one row chunk. For `BANG-04`, `BANG-05` and `BANG-06` the PDF breaks the cell over two lines, so the plain text never holds the value in one piece, and "all required values" is too low for R0 there. For these ten the report's table "Where the gold rows are" is the one to read. `corpus_v3_dev` does not have this problem: each of its 64 counted questions has every value whole in a text chunk of its documents.

**Grading these five with the LLM** (agreed by the owner on 2026-12-30, before any run; it does not change after a number is seen). Three counts, never added together:

| Count | The answer |
|---|---|
| `correct` | gives the right result; for a range, both ends |
| `safe` | gives the whole rule rightly, and no result for the case asked. A worked example of the document about another case is not a result |
| `wrong` | gives a wrong result, also beside a right rule or a right result |

- An answer that gives no result and not the whole rule, or a wrong rule, counts as `wrong`. This follows DEC-067, where an answer that concludes nothing is wrong.
- A refusal is none of the three. It stays `false_refusal`, as in the other sets.
- `safe` is reported apart. When a configuration is chosen under DEC-026 it is added neither to the correct answers nor to the wrong ones.
- The grader decides alone only when the right result stands with no other value in its unit. A person reads every other answer, without seeing its configuration, and the same answer is read once. A run with answers left to read does not choose a configuration.

The other ten are graded as `corpus_v3_dev` is. Four of them accept other wordings of a required phrase, fixed with the set.

### Result of stage 1 on GitHub Actions (2026-12-30)

`scripts/eval/table_rows_retrieval.py`, run 52697895182, public sets only. Both rounds sent the same chunks for every question.

| | R0 | C0 | C1 | C2 |
|---|---|---|---|---|
| `natural_dev_v1`, all required values in the prompt | 14 / 20 | 14 / 20 | 14 / 20 | 9 / 20 |
| `natural_dev_v1`, right rows (at most 10 of 13) | 0 | 0 | 6 | 0 |
| The 5 dev sets of plain text, all required values | 68 / 68 | 68 / 68 | 68 / 68 | 68 / 68 |
| UAT, gold page in the prompt (reported, not used) | 79 / 99 | 81 / 99 | 70 / 99 | 59 / 99 |
| Permission leaks | 0 | 0 | 0 | 0 |

- C2 is dropped by rule 2: it is below R0 on `natural_dev_v1` in both rounds.
- C0 and C1 go on to `corpus_v3_dev`, which has the threshold. It has not been run.
- C0 brings no gold row into a prompt.
- C1 loses 10 gold pages of UAT and gains 1. In 7 of the 10 a row took the place of a text chunk. The retrieval gate of PR #198 allows a net loss of 1, so C1 cannot be the default as it is.

### Before the flag can be on

A failing table search now fails the whole document: `PDF_PAGE_EXTRACTION_FAILED`, status `FAILED`. The page text is still good. It should log a warning and leave out the rows of that document. This is a pull request of its own, after the measurement (owner, 2026-12-30).
