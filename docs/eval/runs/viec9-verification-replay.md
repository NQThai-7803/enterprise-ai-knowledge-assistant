# Việc 9: the verification layer replayed offline -- 2026-12-10

No LLM, no GPU, no stack. `scripts/diagnostics/replay_claims.py --rules` re-runs simple mode's
checks (`_simple_validate`, in its order) on every saved draft, with its recorded sources and
claim similarities, and grades each draft with `corpus_v3_dev.grade_item`.

- **Data:** the base drafts of two machines, because they differ:
  - local: Việc 8 base, corpus v3 dev (97 drafts) and `repro_hv4_dev` (14);
  - rental 2: the RTX 5080 base, corpus v3 dev (93) and `repro_hv4_dev` (15).
- **The replay is exact:** on all four, every draft gets its recorded outcome, and every item
  gets the category the batch was graded with.
- **A draft is "right"** when the grader would call it correct shown as the answer, and
  **"wrong"** otherwise. A draft with no marker is graded on its content: each claim is cited
  with the first source the claim validator accepts for it alone.
- **Commands:** `--rules --set <set> --trace <traces> --graded <graded.json> --run <name>
  --out <file outside the repo> [--fix <Settings flag>]... [--attach]`.

## 1. Every rule, every item

Right block = the draft was wrong, so blocking it was right. False block = the draft was right.
Counts are drafts (attempt 1 and 2), local / rental 2.

| Rule | Fired | Right block | False block | False blocks |
|---|---|---|---|---|
| `refusal_text` | 24 / 24 | 21 / 21 | 0 / 0 | (3 / 3 either) |
| citation missing | 10 / 7 (+0 / 2 repro) | 7 / 5 (+2 repro) | 3 / 2 | local 014, 018, 060; rental 2 006, 060 (attempt 1) |
| polarity | 9 / 8 | 3 / 2 | 6 / 6 | 003, 034, 043 (both attempts) |
| numbers (unitless path, on by default) | 2 / 2 | 0 / 0 | 2 / 2 | 051 (both attempts) |
| person lookup (`_person_lookup_*`) | 2 / 2 | 0 / 0 | 2 / 2 | 045 (both attempts) |
| claim relevance 0.78 | 1 / 1 | 0 / 0 | 1 / 1 | 059 (0.777) |
| no grounded signal (fallthrough), repro | 4 / 4 | 0 / 0 | 4 / 4 | RH-010, RH-011 (both attempts) |
| `conditional_allowance`, `answer_claims_unspecified`, `internal_instructions` | 4 / 3 | 4 / 3 | 0 / 0 | |
| version-aware (versions dropped before the prompt) | 61 / 65 items | | 0 | no dropped chunk held a value the item needs |
| uncited-unverified (sentences shown unverified) | 5 / 4 | | 0 / 1 sentence | rental 2 040#1 holds a required value; the item is correct anyway |

- **What the false blocks cost:** the citation-missing ones cost no item, because the retry
  answers each of them correctly. Every other false block ends in a false refusal: 8 items of
  corpus v3 (003, 034, 043, 045, 051, 059) and `repro_hv4_dev` (RH-010, RH-011), on both
  machines.
- **The rule names** come from the last rule that returned a status; a check whose True lets
  the claim go on (the yes/no anchor) is no longer named, so RH-011 reads as a fallthrough.

## 2. Why, by mechanism

- **A. A polarity cue about another topic (polarity: 003, 034, 043).** The cited chunk is wide.
  One sentence of it says what is not required or not allowed about something else (a deposit,
  a disciplinary case), and the rule reads the cue anywhere in the chunk against the claim's
  "phải" / "có thể". The claim shares no content word pair with that sentence.
- **B. The question read as asking for a person (045, 051).**
  - The acronym "AI" in a unit's name reads as the question word "ai" (who).
  - The workflow-actor cue ("phê duyệt") is missed right before "?", so a question asking
    which role approves reads as asking for a person's name.
  - Then a person check finds no name and returns INSUFFICIENT.
- **C. A number from the question (numbers: 051).** The claim repeats the question's condition,
  a percentage; the source gives the threshold the condition meets ("trên N%"), not that
  number, so the number check reads the claim's number as contradicted.
- **D. A form field the claim names in short syllables (fallthrough: RH-010, RH-011).** The
  source is a blank form; the claim names the field. The grounded-signal check counts words of
  4+ letters; the field's words are shorter, so nothing supports the claim.
- **E. The claim relevance threshold (059).** One claim at 0.777 against 0.78. Every claim of a
  wrong draft is at 0.809 or more, on both machines. The question is typed without diacritics;
  whether that lowers the e5 similarity is not measured (it needs the model, see below).
- **F. No marker (citation missing).** The model left out the markers; the retry fixes it.

## 3. Fixes, each behind a flag, off by default

Released = drafts the fix lets out, graded. Leaked = a wrong draft let out (must be 0).

| Flag | Mechanism | cv3 local | cv3 rental 2 | repro local | repro rental 2 | Leaked |
|---|---|---|---|---|---|---|
| `RAG_POLARITY_TOPIC_SENTENCES_ENABLED` | A | +3 (003, 034, 043) | +3 | 0 | 0 | 0 |
| `RAG_QUESTION_PERSON_CUES_ENABLED` | B | +1 (045) | +1 | 0 | 0 | 0 |
| `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` | C | 0 alone | 0 alone | 0 | 0 | 0 |
| premise + person cues | B + C | +2 (045, 051) | +2 | 0 | 0 | 0 |
| `RAG_GROUNDING_WORD_PAIRS_ENABLED` | D | 0 | 0 | +2 (RH-010, 011) | +2 | 0 |
| **all four** | | **+5** | **+5** | **+2** | **+2** | **0** |
| for comparison: `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED` (Việc 8, 2b) | A | +3 | +3 | 0 | 0 | **2 / 1** (005, 077 / 005) |
| for comparison: `RAG_VALIDATOR_V2_ENABLED` | | +3, blocks 042, 047 | +3, blocks 042, 047 | +2, blocks RH-001 | +2, blocks RH-001 | **2 / 1** |
| `--attach` (cite a draft with no marker) | F | +3 | +2 | 0 | 0 | **6 / 4**: rejected, not in the app |

- **Item level, all four on:** corpus v3 false refusals 19 → 14 (local) and 18 → 13 (rental 2),
  each item to correct; `repro_hv4_dev` 2 → 0 and 3 → 1. No item changes otherwise.
- **How each fix works:**
  - **A:** the polarity rule reads only the evidence sentences that share a content word pair
    with the claim; a pair made only of cue words and fillers does not count. The 2b
    supporting-sentence scope let 005 and 077 out; topic sentences keep them blocked.
  - **A, its margin** (content word pairs shared with the sentence that carries the opposite
    cue): the right drafts 003, 034, 043, both attempts on both machines, share **0**; the
    wrong drafts 005 (both attempts) and 077 (second attempt) share exactly **1**, so one pair
    is enough to keep a contradiction, and the unit test with exactly one shared pair checks
    it. The margin is one pair wide. 005 is wrong for another reason (a value left out); its
    polarity block is a coincidence.
  - **B:** `analyze_question` reads "AI" in capitals as the acronym, unless the whole question
    is in capitals, and punctuation as a space, so a workflow cue right before "?" counts.
    - "Trung tâm AI có bao nhiêu nhân viên?": a person before, not now.
    - "Ai là giám đốc Trung tâm AI?", "Trung tâm AI do ai phụ trách?" and "AI LÀ TRƯỞNG PHÒNG
      KẾ TOÁN?" still ask for a person.
    - "Ai phê duyệt ngân sách của Trung tâm AI?" is a workflow actor with the flag on or off
      (the existing design), with or without "AI" in the name.
    - Limit: a real "ai" written "AI" in a question that is not all in capitals reads as the
      acronym.
  - **C, the exact rule:** in a question that is not yes/no, a number with its unit (%, ngày,
    tháng, năm, giờ) that the claim repeats from the question is dropped from the number
    check only when it meets the document's condition. The bounds are read from the claim's
    supporting sentence (most words shared with the claim), with "trên", "vượt", "hơn", "từ",
    "tối thiểu", "dưới", "tối đa", "không quá", "đến", and the number must meet every bound of
    its unit there. So 15% passes "trên 10%", and stays checked against "bằng 10%", "tối đa
    10%", a range it is outside, a bare "10%", or a bound in another row of the chunk.
    A number in the question is never exempt just because the question has it.
  - **D:** the word-pair grounded signal of DEC-042 v2 alone: two word pairs of the claim in
    its evidence, and the claim negates as its supporting sentence does.
- **Not fixed:**
  - **E (0.78):** one claim, 0.777. Moving the threshold on one claim is noise. The
    diacritics hypothesis needs the e5 model; it is not loaded here (the host had 1.6 GB free).
  - **F:** citing a draft with no marker lets out 6 / 4 wrong drafts and turns one item from
    false refusal to wrong on each machine (061 local, 076 rental 2), and the retry already
    recovers the right drafts.
- **Not measured offline:** B changes `analyze_question`, which retrieval reads too (the
  answer type). The replay keeps the recorded retrieval, so B needs an end-to-end run before
  any default changes.

## 4. Tests

- `tests/unit/test_viec9_validator_fixes.py` (invented sentences), each flag off by default:
  - A clears a cue about another topic, keeps one on the claim's topic, keeps a negation on
    the same topic that shares exactly one content pair, and ignores a shared pair of cue
    words;
  - D grounds short field names and not a negated claim;
  - C, adversarial: a false premise is blocked when the answer repeats it, against "bằng",
    "tối đa", "từ … đến" and a bare number; of two rows ("đến 20%", "trên 20%") only the row
    the answer names counts; a premise the bound meets passes; a yes/no question and a number
    not from the question stay checked;
  - B: "AI" in a unit's name against a real "ai" question, eight shapes, flag off and on.
- Settings stubs in `test_rag_accuracy_components.py` and `test_grounded_answer_service.py`
  carry the new flags, off.
