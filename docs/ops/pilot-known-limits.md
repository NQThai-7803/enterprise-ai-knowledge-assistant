# Pilot: known limits (for the pilot report, 2026-12-17 to 23)

The pilot runs DEC-058's configuration: `qwen3.5-text:4b` with the four Việc 9 flags on. The limits below were known before the pilot started. The pilot report lists them so that a wrong answer or a refusal of one of these kinds is not read as a new finding. Item IDs and mechanisms only, never a question, gold or answer.

| ID | Known limit | What a pilot user may see | Evidence | Status in the pilot |
|---|---|---|---|---|
| L17 | **An invented number can pass.** In an answer of two parts, a number that no cited source gives passes when the other part is supported. A number repeated from the question is checked only against the bound in the sentence the claim rests on, not against a bound in another sentence of the source. | An answer that cites a document but has one number that is in no document. | Held-out v5 reported one such item (HO5-039, mechanism only). The invented tests in `tests/unit/test_invented_numbers_blocked.py` reproduce it. | Fix behind `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED`, **off in the pilot built before rental 4**; on by default in `main` since rental 4 (DEC-059). |
| E (L7, L10) | **Versions:** a question about a document with two versions is refused, including the part that is the same in both versions. | A no-answer. | v5 group E: 2 of 6 correct. | Phase B, first. |
| B (L9, L15) | **Several documents:** the answer uses one source, then says the other part "không có" (does not exist) in the documents. | A partial answer that wrongly says a part is missing. | v5 group B: 7 of 11 correct. | Phase B, second. |
| L16 | A percentage threshold is compared wrongly. | A wrong "yes"/"no" or a wrong band for a percentage. | v5 mechanism. | Phase B. |
| Table | Table columns are mixed up. | A value from the wrong column or row. | v5 mechanism; dev DEV3-077, 080, RH-002. | Phase B. |
| Yes/no, person | Lower accuracy on yes/no questions and on questions that ask who. | Refusals or a wrong yes/no. | v5: yes/no 6 of 11 correct (5 of 11 once the conclusions were read, 2026-12-26), person 1 of 4. | Phase B, after E and B. |
| L14 | A value is left out when the question needs several. | An incomplete answer. | Dev DEV3-006, 040, 053. | Phase B. |
| Unit guard | The answer unit guard reads number words without diacritics ("sau ngày" counts as a number of days). Claim validation still runs after it. | Rare: an answer without the number asked for is not retried. | Strict-xfail `test_answer_unit_guard_reads_number_words_with_diacritics`. | After v5, not yet fixed. |
| Latency | One answer at a time (`--concurrency=1`). The first answer after idle or after `up` is slower. | Warm p50 22 s and p95 46 s. About 30 s more after 30 minutes idle. Questions asked together wait in turn. | `docs/ops/pilot-latency.md`. | Unchanged. `pilot-open.ps1` warms up first. |
| Measurement | Held-out v5 ran once, on a rented RTX 5080, not on the pilot machine. Small groups have wide intervals. | n/a | `docs/eval/heldout-v5-report.md`, "Limits". | v5 is spent; the next measurement needs v6. |
| Session | After a "who" question, "Nó …" takes the whole question ("Ai là …") as its topic. A follow-up typed without diacritics after one with them keeps its words without diacritics. | An answer about the wrong thing, or a refusal. | Invented questions (`docs/design/session-context-analysis.md`). | Not fixed by DEC-063. |

## Seen in the T13 rehearsal, 2026-12-21

The owner's rehearsal on the demo build `e2ab621` (T13). Not fixed before the demo: the code is frozen until 2026-12-30. Document, account and mechanism only, never the question or the answer.

| ID | Known limit | What a demo user may see | Evidence | Status |
|---|---|---|---|---|
| Example | **A worked example's result is given for another case.** The source states a rule, then a worked example (one input and its result). Asked "if …, then …" about another input, the answer gives the example's result, wrapped in the rule's own wording. Every value in it is in the cited chunk, so it is labelled verified. L17 checks that a number is in a source, not that it belongs to the question's condition. It also leaves clock times (hh:mm) to other rules, so an invented end time in the same sentence passes as well. | A calculated value (an end time, an amount) that is wrong for the user's case but appears in the document, labelled "Đã xác minh nguồn". The citation's evidence shows the rule's values only, not the example. | Account p01, ND-HR-003 v2.0, section 3.1, p. 2. The follow-up resolver left the question unchanged. Offline replay of the simple path's checks on the recorded draft and the cited chunk: answered; with the right time, answered; with an invented time, answered. | Not fixed (freeze). The family is a right value bound to the wrong condition, as "Table" above; the clock-time gap is L17's. |

**For the committee (owner):**
- Nhãn "Đã xác minh nguồn" nghĩa là câu trả lời bám vào một đoạn có thật của tài liệu được trích. Hệ thống chưa kiểm tra con số trong câu có ứng đúng với điều kiện người hỏi đưa ra hay không, nên ở đây mô hình đã lấy kết quả của ví dụ minh hoạ trong quy định, vốn ứng với một giờ bắt đầu khác.
- Đây là giới hạn đã biết của câu hỏi giả định cần tính toán ("nếu… thì…"). Sau đợt demo, hệ thống sẽ nhận diện loại câu này để trả lời bằng quy định gốc kèm khoảng, hoặc từ chối; thay đổi được đo trên bộ dev trước khi bật.

## Seen in the rehearsal, 2026-12-22: tables

The owner's rehearsal on the demo build `100148f`, account p01, one session of 18 questions: three wrong answers labelled "Đã xác minh nguồn" and one refusal, all four about a table. Not fixed: the code is frozen until 2026-12-30. Document, account and mechanism only, never the question or the answer.

**How a table reaches the model in the demo.** PyMuPDF extracts each PDF page as text, and the page is cut into `TEXT` chunks. `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` is off, so none of the 13 documents has a `TABLE_ROW` chunk. A row that fits on one line stays one line, but its cells are joined by single spaces, with no column names. A cell that wraps puts its second line on a line of its own: in ND-HR-006 section 8, a header and three cells are split this way. The follow-up resolver left all four questions unchanged. For the three wrong answers the answering chunk was in the prompt (hybrid rank 1 or 2), so retrieval was not the cause.

| ID | Known limit | What a demo user may see | Evidence | Status |
|---|---|---|---|---|
| Columns | **A cell is read across columns.** In a five-column table with wrapped cells, two cells of one row that sit side by side in different columns read as one Vietnamese phrase, and a wrapped header no longer sits above its column. The answer states the opposite of the row for the column asked about. A yes/no claim has no number, so L17 does not apply. The polarity check finds the same words near the subject in the cited chunk and passes it. | A wrong yes/no about who is entitled when, labelled verified. | ND-HR-006 v2.0, section 8, p. 4. The answering chunk was in the prompt twice. Offline replay of the simple path's checks on that chunk: the recorded draft and the right answer were answered; a reversed answer was blocked (`_yes_no_semantic_status_from_segments`). With table rows on, this table comes out as one row per benefit, with column names. | Not fixed (freeze). |
| Rows | **A value from another row.** A two-column table (label, rule) keeps one row per line but marks no column. Asked how often, the answer gives a duration from another row of the same table, under the first row's label. Its value is in the cited chunk, so L17 and the number check pass it. s4 (`RAG_SIMPLE_SUBJECT_BINDING_ENABLED`, off) compares only rows with a value of the same unit; no other row has that unit, so it would pass too. No check compares the kind of value asked for (how often) with the kind given (how long). | A value of the wrong kind for the question, labelled verified. | ND-HR-006 v2.0, section 6.1, p. 3. The answering chunk was hybrid rank 1. Replay: the recorded draft and the right answer were answered; an invented frequency was blocked (`_numbers_are_contradicted`). Calling s4 directly: both bound. The table-row extractor does not detect this table. | Not fixed (freeze). |
| Example (2) | **"Example" above, in a table.** The rule row gives an increment per period, and the sentence under the table gives the result for the case asked about. The answer applies the increment once. | A count that is wrong for the user's case, labelled verified. | ND-HR-004 v2.0, section 3.1, p. 2. The answering chunk was hybrid rank 2. Replay: the recorded draft and the right answer were answered; an invented count was blocked by L17. s4 passes it: a common word of the question counts as the row's subject. The table-row extractor does not detect this table. | Not fixed (freeze). |
| Retrieval | **A table row in a mixed chunk is not found.** The answering row is one line of a chunk that also holds the end of the previous section and the version history. Chunks of other documents that repeat the question's role words rank higher: the chunk is not in the hybrid, semantic or diacritics keyword top 20; only the no-diacritics keyword variant ranks it first. No ND-HR-006 chunk reached the prompt, so the answer was the no-answer. | A no-answer to a question the document answers. | ND-HR-006 v2.0, section 10, p. 5. Route trace on the demo stack (stops before the LLM, stores nothing). Replay: a right answer from that chunk would pass; a reversed one is blocked. The table-row extractor does not detect this table. | Not fixed (freeze). |

**How many dev table items this touches.** In `corpus_v3_dev`, 21 of the 80 items carry `table`: 19 expect an answer and 2 a refusal. Rental 4, L17 configuration (the demo's), both jobs agree:
- 16 right;
- 3 false refusals: DEV3-008, 027, 039;
- 2 wrong: DEV3-004, 040. In each, the cited sentence gives one of the two values right, and the other part sits in an uncited sentence labelled unverified (the L14 row above).

No table item had a wrong value labelled verified. The dev set holds none of the three patterns above (a cell read across columns, a value of another kind from another row, an increment applied once). So 0 of 19 does not show that they are rare: the rehearsal met three in one session. All 21 items reach the model as flattened text, since table rows are off. With table rows on, the extractor gives a row that states every required value for 10 of the 19 answerable items, including DEV3-027, 039 and 040 among the 5 that fail.

**After 2026-12-30 (not code yet; each change behind its flag, measured on dev under DEC-026 before any default changes):**
1. Table rows first. Done behind the flag on 2026-12-29 (`docs/design/table-chunking.md`, version 3): sections 3.1, 6.1 and 10 above now give rows. They were missed because the extractor left out two-column tables, not for lack of ruling lines. No row is built from a page region any more. Next, measure `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` with a reprocess. A row with its column names removes "Columns" and gives "Retrieval" a small unit to find.
2. Cut chunks at section headings, and keep an appendix such as the version history out of body chunks. `RAG_CHUNK_CONTEXT_HEADER_ENABLED` alone would not help here: a chunk that starts inside section 9 is headed as section 9.
3. Checks: the kind of value must match the question (how often against how long). s4 should bind a value to its row's label (the first cell), not to any word the question shares. A value worked out from a rule ("Example") is answered with the rule and its worked example, or refused.
4. Add dev items for the three patterns, written from the documents, so that the fixes can be measured. Held-out v6 stays closed.

**For the committee (owner):**
- Ba câu sai và một câu bị từ chối trong buổi tổng duyệt đều liên quan đến bảng trong PDF. Ở bản demo, bảng được trích thành dòng chữ: mỗi hàng vẫn nằm trên một dòng, nhưng mất ranh giới cột và tên cột. Vì vậy mô hình có lúc ghép nhầm hai ô thuộc hai cột khác nhau, hoặc lấy giá trị của hàng bên cạnh.
- Nhãn "Đã xác minh nguồn" hiện chỉ bảo đảm rằng con số hoặc từ ngữ trong câu trả lời có trong đoạn được trích. Nó chưa kiểm tra giá trị đó có thuộc đúng hàng, đúng cột hay đúng loại câu hỏi (tần suất hay thời lượng) hay không.
- Sau đợt demo, nhóm sẽ trích bảng thành từng hàng kèm tên cột (chức năng đã có nhưng đang tắt, vì chưa nhận ra mọi kiểu bảng) và thêm kiểm tra loại giá trị. Mọi thay đổi được đo trên bộ dev trước khi bật.

## Seen in the smoke test, 2026-12-13: for analysis after the pilot

The owner's smoke test on the 10 pilot accounts: 10 of 10 logged in and got answers, 0 leaks. Four answers were wrong. They are **not fixed before the pilot** (owner, 2026-12-13): the same situations are in the pilot script, so pilot users may meet them. The smoke test's chat history was deleted, so there is no trace; after the pilot, ask them again on a dev stack, never on the pilot. Topic and account only, never a question or an answer.

| ID | Topic (document) | Accounts | What the user saw | Group for the analysis |
|---|---|---|---|---|
| SMK-1 | Support for buying ergonomic equipment (ND-HR-006, section 6.3) | p01, p02 | A no-answer. Not permissions (owner): p02 answered another question. | False refusal |
| SMK-2 | Support when a relative dies | p04 | A no-answer. | False refusal |
| SMK-3 | A gift from a customer | p02 | A no-answer. | False refusal |
| SMK-4 | Who approves sharing data | p06 | A general answer that names no approver. | Person (the row "Yes/no, person" above) |
