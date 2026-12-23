# The same question answered differently, and unrelated questions mixed -- analysis, 2026-12-18

Two findings of the pilot. **Fixed on 2026-12-19 behind `RAG_FOLLOW_UP_STRICT_CUES_ENABLED`** (DEC-063): see "The fix" at the end. Every question here is invented; no pilot content was used. Both go back mostly to one cause: `app/chat/follow_up_resolver.py` takes ordinary Vietnamese words for pronouns.

The conversation history never goes into the prompt (`history_messages=()`). The resolver is therefore the only way an earlier question can reach a later one: it rewrites the question that is retrieved, put in the prompt and validated.

## (b) An unrelated question takes on the previous one

**Cause.** The resolver compares text with its diacritics removed. In a question of at most 12 words, these words then look like pronouns:

| Word in the question | Read as |
|---|---|
| "hồ" (hồ sơ), "hỗ" (hỗ trợ) | "ho" (họ) |
| "hệ" (hệ thống, liên hệ) | "he" |
| "thêm" (làm thêm) | "them" |
| "ít" (ít nhất), "IT" | "it" |
| "nợ" (công nợ) | "no" (nó) |

A question that starts with "Con " or with "When", "If", "Is it", "Are there" also counts as a follow-up.

The previous question's topic then replaces that word, in the middle of a compound word:

| Previous question | Question | What is retrieved |
|---|---|---|
| Phiếu gửi xe là gì? | Nộp hồ sơ thẻ thư viện ở đâu? | Nộp **Phiếu gửi xe** sơ thẻ thư viện ở đâu? |
| Giờ mở cửa căng tin? | Làm thêm ngày lễ tính thế nào? | Làm **Giờ mở cửa căng tin** ngày lễ tính thế nào? |
| Phiếu gửi xe là gì? | When does the library open? | Phiếu gửi xe là gì - When does the library open? |

**When it happens.** The previous question must give a topic: it ends in "là ai", "là gì" or "được quy định như thế nào", or it has at most 6 words. After other questions, a Vietnamese question is read as a follow-up but mostly left unchanged. English ones starting with "When" or "If" are changed after any question.

**Effect on retrieval** (corpus v3, five invented pairs on the real retrieval, first 5 chunks). In 4 of 5 pairs the documents change: an allowance question retrieves the IT policy first, and a password question retrieves HR documents instead of the IT one.

**How common.**
- Of the 67 questions of at most 12 words in eight dev sets, 3 are misread, and each is changed after a previous question with a topic.
- **No dev set has a session of several questions, so no measurement so far could show this fault.** In the pilot, people ask several short questions in one session.

## (a) The same question, asked again in the same session, gets another answer

1. **The same cause.** The second time, the first asking is the previous question. "Hồ sơ mượn phòng là gì?" becomes "Hồ sơ mượn phòng sơ mượn phòng là gì?".
2. **A real follow-up asked again.** "Người đó làm ở phòng nào?" is resolved to the person the first time. The second time its previous question is itself, and it stays unresolved.
3. **The corpus changed in between.** A document that became READY between the two askings changes the prompt. The pilot had 2 such pairs, seen from the prompt's token counts.
4. **The LLM itself.** The same prompt can give another draft (DEC-056). This is not a fault of the session, and no change here removes it.

Causes 1 and 2 are certain for the invented questions. How many of the pilot's repeats each cause explains is not counted, since that needs the text of the pilot's questions.

## Proposal

Behind a flag, default off:

1. **Read "nó" and "họ" with their marks** when the question has any diacritic. In a question typed without them, "no" and "ho" alone are no longer cues. The phrases stay ("nguoi do", "thi sao").
2. **Read English pronouns only in an English question.**
3. **"When", "If", "Is it", "Are there" alone are not cues,** and "con" needs to be "còn" in a question with diacritics.
4. **Resolve a repeated question as the first time,** from the history before its first asking.

A scratch version of these four, on the invented questions:

| | today | proposal |
|---|---|---|
| unrelated questions changed (11 questions after 4 previous ones) | 44 of 44 | **0 of 44** |
| real follow-ups recognised (9 after 4) | 36 of 36 | **36 of 36** |
| a question asked twice that differs | 5 of 5 | **0 of 5** |

The resolver's and the context builder's 23 unit tests pass with it. The questions were chosen to show the fault, so the table says the rules do what they should, not how often users meet it.

**Also seen, not in the proposal:**
- "Nó có mở cuối tuần không?" after "Ai là đội trưởng đội bóng?" still becomes "Ai là đội trưởng đội bóng có mở cuối tuần không?". The topic of a "who" question keeps its question words.
- **With DEC-061:** a question typed without diacritics that takes over a topic with diacritics is no longer restored, since it then has some. Rule 1 removes most of these cases.

## How to measure it

- **Offline, no LLM:** a set of two-question sessions, half unrelated and half real follow-ups, written from the corpus's topics and kept outside the repository like the other dev sets. The resolved question must equal the question itself, or the written one.
- **With the LLM:** a fix only changes questions that follow another. The single-question sets stay as they are, so a few sessions at the next rental are enough.

**Recommendation:** fix before T13. The demo runs in sessions, and one short question after another is enough to trigger it.

## The fix (2026-12-19, DEC-063)

The four rules above are in `app/chat/follow_up_resolver.py`, behind `RAG_FOLLOW_UP_STRICT_CUES_ENABLED`. A word is blanked before the cues are read when it only folds to a pronoun, so the resolver's other steps are unchanged.

**Gate 1, the single-question dev sets** (`scripts/eval/follow_up_gate.py`): all eight sets, and corpus v3 typed without diacritics, resolve identically with the flag on. That is certain by construction: the runners ask each item in a session of its own, and a question with no history is never changed. As information, each question asked right after the item before it changes only DEV3-013 ("hồ"), the fault being fixed.

**Also unchanged:** the 13 turns with history of the acceptance spec `task_034_1_2` (10 follow-ups recognised with the flag off and on), and the 23 tests of the resolver and the context builder.

**Gate 2, sessions written by the test team: passed on 2026-12-18, and the flag is on by default** (DEC-063). On `sessions_v1.yaml`, 20 two-question sessions: 10 of 10 unrelated questions unchanged with the flag on, as with it off (the set does not hold the fault); 8 of 10 follow-ups recognised, the same 8 off and on, each resolved to the same question. The script reads the team's format (`type: independent`, turns with `question`). The command:

```bash
python scripts/eval/follow_up_gate.py --dev C:/dev/eaka-private/corpus-v3-dev/corpus_v3_dev.yaml --sessions C:/dev/eaka-private/follow-up/sessions_v1.yaml
```

**Order with DEC-061.** The resolver runs first, in the context builder; DEC-061 restores the diacritics later, in the simple path, and only in a question with no mark at all.
- A bare unrelated question after a marked one now stays as typed, so DEC-061 still restores it (tested).
- A bare real follow-up ("Con xe dap thi sao?") is merged with the marked topic before it. The merged question has marks, so its bare words stay bare (tested, a known limit). Retrieval still has the topic's words with their marks.

**Known limits, not fixed:**
- "Nó có mở cuối tuần không?" after "Ai là đội trưởng đội bóng?" becomes "Ai là đội trưởng đội bóng có mở cuối tuần không?": the topic of a "who" question keeps "Ai là".
- The bare follow-up above.

**The rental is not affected:** every eval item is asked in a new session, so the flag changes no measured answer. It matters for sessions, such as T13's demo.
