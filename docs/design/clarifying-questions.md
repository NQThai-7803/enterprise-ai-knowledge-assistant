# T10: clarifying questions -- design, 2026-12-18

**Status:** design only. Code waits for items 1-8 of the after-pilot list and for the owner's choices at the end. All example questions are invented.

**Goal:** when a question is too vague to answer, offer 3-4 sections of the documents the user may read, and let them pick one, instead of only refusing.

## When a question counts as vague

| Trigger | When | Effect on a right answer |
|---|---|---|
| **A. After a refusal** | the simple path ends in NO_ANSWER and retrieval found sections | none: the answer was already refused |
| **B. Topic only** | the question names a topic and asks nothing: "Thẻ thư viện", "Mượn phòng họp" | would stop the question before the LLM |

**A first, B later.** A topic-only question that is refused already gets options through A. B is worth adding only if the LLM is seen to answer such questions badly.

**Rejected: "retrieval found many sections, so the question is vague".** On corpus v3 dev (80 items, recorded top 20 of the v5 rental's `final2`), every question has at least 3 different sections, the 36 answered correctly included. The signal would fire on all of them.

**The rule for B, if it is built:** at most 6 words, and no word that asks ("bao nhiêu", "ai", "nào", "ở đâu", "không", "what", "how"…). It fires on 0 of the 210 questions of eight dev sets, which are all complete questions. It must compare with diacritics where the question has them: without them, "xe máy" looks like "mấy". The follow-up resolver has the same fault (`session-context-analysis.md`).

## Where the options come from

1. **The chunks already retrieved** for this question, at most 20, after the permission filter. No new search and no LLM call.
2. **Each chunk's first heading,** with the rule that exists (`chunk_headers._headings`: "Điều 12. …", "4.3 …"). 1,395 of 1,600 recorded chunks have one. A chunk without a heading gives no option. Nothing is reprocessed.
3. **One option per document and heading, in retrieval order, at most 4.** A heading found in three or more of the retrieved documents is dropped: it is a form heading such as "Phạm vi áp dụng".
4. **Fewer than 2 options:** none are shown, and the refusal stays as today.

**Label:** the heading without its number, then the document's title: "Gia hạn thẻ · Nội quy thư viện".

**Picking one** sends a normal question, shown in the chat: the user's question, then the heading ("Thẻ thư viện: Gia hạn thẻ"). It goes through the same retrieval, citations and checks as any other. Nothing is answered from the option itself.

**What A would have shown on corpus v3 dev:**

| Items | n | With 3 options or more | One of the first 4 is from a document the item names |
|---|---|---|---|
| refused wrongly | 14 | 14 | **14** |
| refused rightly | 16 | 16 | 5 |

- For the 14, the right document is on offer. Whether the right **section** is, and whether picking it gives an answer, is not measured.
- **The cost is the 16:** the user is offered sections for something the documents do not answer. The text must not promise an answer.

## Permission

- Options come only from chunks the permission filter let through, so a title or heading the user may not read never appears.
- The text never says that other documents exist: "Mình chưa tìm thấy câu trả lời. Bạn có muốn hỏi về một trong các mục này không?". It is the same whether the subject is missing or not permitted.
- **On reload,** each option's document is checked again, as citations are, and dropped when the user may no longer read it.
- Headings are untrusted document text: shown as plain text and cut at 80 characters.

## API, storage and interface

- **`grounding_status` stays `NO_ANSWER`.** Reports and DEC-026 count as before.
- **New optional field on the ASSISTANT message:** `suggestions: [{ label, document_title, question }]`, `null` otherwise.
- **Storage:** one nullable JSONB column on `chat_messages` with the label, the question and the `document_id`. It needs a migration.
- **Flag:** `RAG_CLARIFY_SUGGESTIONS_ENABLED`, default `false`.
- **Interface (UI session):** up to 4 buttons under the refusal. One press sends the option's `question`.

## Depends on

**The follow-up resolver must be fixed first.** An option is a second question in the same session. Today a heading with "hồ sơ" or "hỗ trợ" would be mixed with the question before it.

## How to measure

A needs a new dev set, kept outside the repository: 24 vague questions on corpus v3, each with the sections that would satisfy the person asking, plus 8 questions the corpus does not answer. Written before the code, and not by the code's author if possible.

| Measure | LLM | Pass |
|---|---|---|
| Options from a document the account may not read, over all accounts | no | **0** |
| An accepted section is among the options (24 vague questions) | no | at least 17 (70%) |
| Dev questions stopped before the LLM (trigger B only) | no | 0 |
| After picking the accepted option: correct | yes | more than when the vague question is asked alone |
| After picking: false answers + wrong (DEC-026) | yes | reported apart; 0 leaks |
| Added time per refusal | no | under 20 ms |

In use: how often an option is picked after a refusal, and the rating of the next answer.

## For the owner

1. **A alone first?** Recommended: it cannot spoil a right answer.
2. **Options under a right refusal:** accept them, or show options only when the question is close enough to a heading? The second needs a threshold, which the new set would calibrate.
3. **Who writes the 32 questions,** and is 70% the right bar?
