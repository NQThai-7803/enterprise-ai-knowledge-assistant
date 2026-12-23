# Verified label and source attribution: design (2026-12-03, not implemented)

**Status:** owner decisions in DEC-047 and DEC-048.
- Item 1 measured, then reduced to the label of uncited sentences (`RAG_UNCITED_UNVERIFIED_ENABLED`). On by default since DEC-050, with the version item.
- Item 2 measured and kept off.
- Numbers: `docs/eval/runs/dec047-items-1-2.md`.

**Inputs:**

- The testers' findings HV4-F1 to F6 and SEC06-F1, as the owner described their mechanisms (Việc 4).
  - The testers' reproduction steps and self-made documents (parking fee, zone A/B, Alpha/Beta, registration form) are not in this repository. The reproduction set below needs them.
  - Nothing here uses or guesses the content of held-out v4.
- The corpus v3 dev set with `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` on (DEC-045), main `137c445`, 2 rounds identical per item (`docs/design/corpus-v3-dev-baseline.md`).
- The code at `0a0c5e1`.

**Deadline:** code freezes on 2026-12-17, with a pilot from 17 to 23/12. That leaves about 10 working days, and the pilot report (Việc 6) needs one of them.

## Where the corpus v3 dev failures are

38 of 80 items are not correct (20 false refusals, 18 wrong, 0 leaks). Each item is in exactly one class:

| Class | n | Items | What goes wrong |
|---|---|---|---|
| Two questions in one | 13 | 001, 003, 004, 005, 006, 007, 008, 009, 014, 017, 034, 039, 040 | One part is answered or none: refused (6) or one part missing (7). 001 needs a fact from a second document. |
| Partial answers (group F) | 8 | 073-080 | Refused (5), or the stated part is given without saying what the documents lack (3). |
| Versions (group E) | 5 | 056-060 | 4 refused. 060 answers by a version not yet in force. |
| One question, a value missing | 5 | 010, 015, 031, 053, 055 | A second required element is missing. |
| Not yet in effect (DEC-044) | 1 | 045 | Refused. |
| Reasoning or a table | 4 | 016, 021, 027, 051 | Refused. Each needs an inference: a yes/no from a rule, a sum, a threshold, or a table lookup. |
| Yes/no not said | 1 | 028 | The "no" is only implied. |
| Grading artefact | 1 | 019 | The answer is right; the grader reads a time repeated from the question as a conflict. The owner decides whether to correct the grader. |

**Facts from the code** that the sections below rely on:

- **The simple path** (the default) retrieves once, with the whole question, and keeps 5 chunks, at most 2 per document (`_simple_answer_draft`).
  - Only the legacy path retrieves per part of a question.
  - `information_need_queries` splits 9 of the 18 failing multi-part items (two questions in one, plus a value missing) into parts, and 19 of the 80 items overall.
- **Claim validation:** the simple path removes the markers before it checks claims (`_simple_claim_text`). Each sentence is checked against all cited sources together, not against its own source.
- **Labels:** `answer_segments` labels every sentence "verified" unless it names an unverified part, whether or not it has a citation.
  - In the dev runs, 2 answers have such an uncited "verified" sentence: 004 and 040. 040's is its wrong value.
- **The model's view of a source:** the source block shows the model a title and a page (`context_builder`), nothing else.
  - Embeddings and keyword search read the chunk text alone.
  - `documents` has a code, version, `effective_from`/`effective_to` and lifecycle, but no issuing unit.
- **Tables:** in ND-IT-001 the backup table behind 039 is extracted one cell per line, header words split too. `find_tables()` on the same page returns clean rows.
  - Row chunks (`DOCUMENT_TABLE_ROW_CHUNKING_ENABLED`, DEC-031/034) exist but leave the page text as it is. They stopped at their retrieval gate (UAT 77 vs 78, `docs/design/table-chunking.md`).
- **The grader** accepts the system's fixed sentence ("Chưa xác minh được từ tài liệu ...") as saying what the documents lack.

## Order of work

Ranked by the corpus v3 dev items each item is expected to save.

- **Targets:** the items whose failure is that item's mechanism.
- **Expected:** a guess. An item counts as saved only when the whole answer becomes correct.

| # | Work | Findings | Targets | Expected | Effort (dev days) | Re-index | Before freeze |
|---|---|---|---|---|---|---|---|
| 1 | Partial answers, and the label of uncited sentences | group F, SEC06-F1, HV4-F2 (negative claims) | 8 + 2 labels | 3-5 | 2.5 | no | yes |
| 2 | Questions in several parts | B 2/11 | 13 (+5) | 3-6 | 3.5 | no | yes |
| - | Answers by version (the [Cao] item in `TASKS.md`, DEC-044) | not in this design | 6 + DEC-044 column | 3-5 | 3 | no | owner |
| 3 | Source metadata in the prompt, and attribution checked on it | HV4-F1, F4, F5 | E + 007, 008, 060 | 0-2 (helps the version item) | 2 | no | yes |
| 4 | Table rows and columns at extraction | HV4-F3 | 8 table items | 1-3 | 2.5 + reprocess + gate | **yes** | after the pilot |
| 5 | Contextual header in retrieval | HV4-F4 | 001, 005, 006, 039 | 0-2 | 1.5 + reprocess | **yes** | after the pilot |
| 6 | Entity and qualifier binding | HV4-F2, F6 | 007, 040, 078, 080 | 0-1 saved; 2-4 wrong answers become refusals or partial answers | 2.5, after 1 and 4 | no | after the pilot |
| 7 | Drafts uploaded as ACTIVE | draft upload | 0 | 0 | 1 | no | yes (warning only) |

- **SEC06-F1** saves no dev item, but it is a wrong "verified" label shown to users. It goes in item 1 because both change the same two functions.
- **Item 6** lowers wrong answers, the first criterion after leaks (DEC-026), more than it raises correct ones.
- **Before the freeze:**
  - 1, 2, 3 and 7 are about 9 days of work, plus about 2 of measurement: more than the 10 days left once Việc 6 is counted.
  - Realistic: 1, 2 and 7, then 3 or the version item, whichever the owner picks.
- Items that change chunk text (4 and 5) need every document reprocessed and a retrieval gate. They come after the pilot, so the pilot runs on a corpus that has already been measured.

## 1. Partial answers and the label of uncited sentences (SEC06-F1, group F, negative claims)

**SEC06-F1, the decision asked for: drop the uncited sentence.** Downgrading the whole answer is the alternative, and is not recommended.

- **A sentence without a marker that makes a claim:**
  - First, it takes the marker of the next sentence in the same paragraph, when that source holds every value and entity of the sentence. Models often put one marker at the end of two sentences.
  - Otherwise it is removed before validation and display.
  - If no claim is left, the answer is NO_ANSWER.
- **A sentence without a marker that states an absence** (below) is kept and labelled "unverified".
- **Each claim is checked against the sources of its own markers**, not against all cited sources together. An uncited sentence no longer passes because some other cited source happens to hold its number.
- **Why not downgrade the whole answer:** the reader could no longer tell which sentence is sourced, and the wrong sentence would still be shown. 040's uncited sentence is exactly its wrong value.

**Negative claims** (HV4-F2):

- **An absence**, "the documents do not give X":
  - carries no marker and is never "verified";
  - names only what the question asked: no number or name that is not in the question (the rule `_names_unverified_part` applies today to numbers);
  - is allowed only next to at least one verified claim on the same question, or alone as NO_ANSWER.
- **The phrases:** absence detection gains the forms the grader already reads ("không ghi", "không nêu", "không đề cập", "không quy định", "chưa có thông tin"). 004's absence sentence is then "unverified", not "verified".
- **A negative statement about the world**, "X is not allowed", is an ordinary claim and needs a source that says it. Validator v2's polarity rules already treat such cues.

**Group F:**

- **Prompt:** when a source covers the subject but not the value asked, give what the source says and name the missing value in the fixed sentence.
- **Validation:**
  - a claim that answers the subject without the value is kept;
  - the claim relevance check (s2) measures it against the question's subject, not against the missing value.
- **First step, before any change:** the diagnostic trace of the simple drafts for the 8 F items. It shows whether the 5 refusals come from the model or from a validator rule, and which rule.
- **Flag:** `RAG_PARTIAL_ANSWERS_ENABLED`, off by default.
- **Result (2026-12-03, DEC-048):** false answers + wrong up on corpus v3 dev (17 → 19) and on the dev sets (16/14 → 20/17); SEC06-F1 not fixed, since marker borrowing kept the HTML/JSON lines. Reduced to the label: `RAG_UNCITED_UNVERIFIED_ENABLED` marks a sentence without a citation "unverified" and changes nothing else.
- **Result of the reduced item (2026-12-04, `docs/eval/runs/dec048-label-version.md`):** answer text equal to base on all 80 corpus v3 dev items; uncited sentences labelled verified 2 → 0 on corpus v3 dev and on `repro_hv4_dev`; no change on the 6 dev sets in both rounds; leaks 0. SEC06-F1 is labelled "unverified", not removed.

## 2. Questions in several parts

- **Parts:** `information_need_queries`, extended to two questions in a row and to "A, and B?" forms. Today it splits 9 of the 18 failing items. The change must not split a single-value question; the single-question items among the 61 it does not split today are the check.
- **Retrieval per part:** the simple path retrieves for the question and for each part, permission-filtered as today. The 5 prompt slots are shared so that each part keeps its best chunk.
- **Coverage check after validation:** each part needs a verified claim that answers it (the s2 similarity per part already exists).
  - A part without one gets one retry that names it.
  - Still without, the part goes into the fixed "Chưa xác minh được ..." sentence, and the answered parts stay (DEC-021's compound partial answer, now in the simple path).
- **Grading:** an item that expects every part stays wrong when one part is missing. The expected saves count only items where both parts can be found.
- **Flag:** `RAG_SIMPLE_PER_PART_ENABLED`, off by default.
- **Result (2026-12-03, DEC-048):** leaks 0, false answers + wrong down on corpus v3 dev (17 → 15) and equal on the dev sets, but false refusals up (20 → 23) and 1 correct answer lost. Kept off; the code is not proposed for merge.

## 3. Source metadata in the prompt, and attribution checked on it (HV4-F1, F4, F5)

- **The source block** gains code, version, effective from/to and lifecycle, read from `documents`. No issuing unit: the department name stands in, and a real field would need a migration (the owner decides).
  - This changes no chunk, needs no re-index, and is what the version item needs too.
- **Attribution is checked on metadata, not on chunk text.**
  - A claim that names a document ("theo ND-HR-005", "theo quy chế X", "phiên bản 2.1") must name the code, title or version of its own citation.
  - Otherwise the attribution words are removed. A retry is the alternative, measured in the same batch.
  - 008 and 060 attribute a value to the wrong document or version today.
- **Several documents of the same kind giving different values for one need:**
  - each value sentence must name its document from metadata, checked as above;
  - otherwise one retry asking for per-document attribution.
  - Asking the user back is a new answer type (and UI), not before the freeze.
- **Flag:** `RAG_SOURCE_METADATA_ENABLED`, off by default.

## 4. Table rows and columns at extraction (HV4-F3)

- **Extraction:** the PDF extractor writes each table found by `find_tables()` into the page text as one line per row, "header: value | header: value", in place of its cells.
  - A table it cannot read keeps today's text.
  - The row chunks of DEC-034 are not needed for this.
- **Existing chunks change only by reprocessing** every document through the pipeline (CLAUDE.md), which re-embeds them.
  - Corpus v3 has 14 documents and the demo 13. Only those with tables change, but the gate compares whole corpora.
- **Gate:** before any LLM run, the retrieval gate of DEC-034 on UAT and the dev sets, 2 jobs (DEC-027). Ties are broken by document code and chunk index, so that a corpus reload does not move items.
- **Flag:** `DOCUMENT_TABLE_ROW_TEXT_ENABLED`, off by default.
- **Order:** this item is the base of the column check in item 6.

## 5. Contextual header in retrieval (HV4-F4)

- **The header:** "code version | title | department | effective from-to | lifecycle". It is prefixed to the embedding input and to the keyword `search_text` of every chunk, never to the text shown or cited.
- **Re-index:** needs reprocessing, as item 4. Done in the same reprocess, it is measured as one more configuration in the same batch.
- **Expected effect:** documents of one family (same title words, different codes or versions) separate in retrieval, and a question naming a code finds it. On corpus v3 that is small; the testers' reproductions (several documents of one kind) are where it should show.
- **Flag:** `RAG_CHUNK_HEADER_ENABLED`, off by default.

## 6. Entity and qualifier binding (HV4-F2, F6)

Each check applies to the sentence's own source, which item 1 provides.

- **Entity:** a claim that names an entity must find it in that source: a code, a zone or unit name, a product, an e-mail address, a capitalised name. Otherwise the sentence is dropped.
- **Qualifier:** a value with a qualifier must come from the row, column or clause that carries the same qualifier, when the source has another value of the same kind next to it:
  - lump sum or ceiling (khoán, trần);
  - minimum or maximum;
  - first response or update interval.
  - With table rows (item 4), the column header above the value is that qualifier. 040 is this case.
- **Reuse:** s4 (`RAG_SIMPLE_SUBJECT_BINDING_ENABLED`) already binds a value to the subject of its sentence or row; this extends it.
  - In 2026-11-17's measurement s4 changed no dev item, because no draft had an unbound value.
  - The corpus v3 and reproduction sets have such drafts.
- **Expected effect:** fewer wrong answers rather than more correct ones. A dropped wrong sentence leaves a partial answer or NO_ANSWER.

## 7. Drafts uploaded as ACTIVE

- **Today:** only `lifecycle_status=DRAFT` keeps a document out of answers (DEC-033/036). It is set by the uploader or an admin.
- **Proposal: a warning, not exclusion.**
  - Ingestion looks for draft markers on the first page and in headers and footers: "DỰ THẢO", "BẢN NHÁP", "DRAFT", "chưa ban hành", "tài liệu mẫu".
  - It records what it found on the document.
  - The admin document list shows a warning on an ACTIVE document with markers.
- **Why not exclude automatically:** a policy can mention "dự thảo" in its own process text. Excluding on a heuristic would hide a valid document without anyone knowing.
- **The owner may choose** `RAG_DRAFT_SUSPECT_POLICY=warn|exclude` (default `warn`).
- **Link to DEC-044:**
  - an ACTIVE document whose `effective_from` is in the future is answered, with a note;
  - a draft never is, whatever its dates.
  - The warning must not fire on a future date alone.
- **O-5:** the owner asked to relate this to O-5. No item O-5 is in the repository. The owner can say where it is written.
- **Note:** recording the markers needs a column (migration) or the existing description field. A column is cleaner.

## Measurement

- **Flags:** each item is behind its own flag, off by default, measured against `base` in the same batch: 2 rounds, interleaved base/flag/base/flag (DEC-011, DEC-027), on `eaka-corpusv3`.
- **Rule, fixed before measuring** (DEC-026):
  - leaks 0 on every set;
  - false answers + wrong values not up on corpus v3 dev, nor on the 7 dev sets (`eval.yml`);
  - then fewer false refusals.
  - UAT is regression only, read by suite totals with the noise list (owner, 2026-11-29).
- **Reproduction set** (`repro_hv4_dev`):
  - **Content:** the testers' self-made documents and steps. At least one item per finding plus a control that must still answer, in their words.
  - **Storage:** like the other dev sets, fingerprinted in `question_fingerprints.json`.
  - **Stack:** its documents load into their own stack, so that corpus v3 stays as measured.
  - **Status:** it needs the testers' files.
- **Items 4 and 5** first pass the retrieval gate with no LLM, then the LLM batch.
- **Dev numbers are optimistic:** the classes above were read from the dev answers, so corpus v3 dev numbers after these changes are dev numbers, not a result to report.

## Held-out v4 and the number to report

- **Why a re-run of v4 overstates:** the team knows the mechanisms of the held-out v4 failures, though not its content. A held-out v4 run after these fixes would be more favourable than the system really is.
- **The number to report:** it comes from a new held-out set, v5, written by the testers after the fixes are in, and run once.
- Held-out v4 can still be run as a regression check, reported as such.

## Questions for the owner

1. SEC06-F1: drop uncited claim sentences (recommended) or downgrade the whole answer's label.
2. Before the freeze: 1, 2 and 7, then 3 or the version item (3-5 expected dev items).
3. Issuing unit: department name for now, or a new field.
4. Drafts: warning only (recommended) or the `exclude` policy; where O-5 is written.
5. DEV3-019: correct the grader so a value the question gives is not a conflict. That is a grader change made after the results, recorded like DEC-045.
6. The testers' reproduction files, for `repro_hv4_dev`.
