# T07: questions typed without diacritics -- 2026-12-18

In the pilot, questions typed without Vietnamese diacritics were refused and the same questions with them were answered. This finds the layer at fault, on the corpus v3 dev set only, and adds a fix behind a flag. No pilot content was used.

## The set

`scripts/eval/no_diacritics_set.py` takes the marks off the questions of the corpus v3 dev set and keeps everything else. 72 of the 80 questions change; 8 had no diacritics already. The set is private, like its source (`corpus_v3_dev_nodiac.yaml` and its lock, outside the repository).

## The layer at fault: retrieval

Retrieval alone, no LLM, current defaults, the 64 items that have required values. One run per row, since retrieval is deterministic.

| Question | A gold chunk in the top 20 | All values in the top 20 | All values in the prompt | Gold chunk first |
|---|---|---|---|---|
| with diacritics | 64 | 61 | **51** | 43 |
| without | 51 | 46 | **33** | 26 |

- **Retrieval:** 18 items fewer reach the LLM with all their values. The embedding model reads the bare text as another text. The keyword search already compares without diacritics, and it carries what is left.
- **Verification:** almost nothing.
  - The 178 recorded drafts of rental 3 (`v9`, both jobs) were judged again as if their questions had been typed bare. No item's outcome changes.
  - The relevance check (0.78), measured again with e5 in job 1: 2 of 72 claims fall below it, against 1 with diacritics. The median similarity drops from 0.866 to 0.826.
- **Generation:** not measured. A short local run was stopped, since it took the machine below 1 GB of free memory. It is in the next GPU rental.

## Options

| Option | All values in the prompt (of 64) | Cost per bare question | Notes |
|---|---|---|---|
| nothing | 33 | 0 | |
| embed the chunks without diacritics as well | 38 | one more vector search | a second vector column, a migration, every chunk embedded again (0.8 s per chunk on the laptop) |
| lean on the keyword search (semantic weight 0.05) | 44 | 0 | the LLM and the validators still read the bare question |
| restore with the answer LLM | not run | 1.5 s median, 2.8 s p90 (laptop GPU) | it changed, added or dropped words in 28 of 72 questions, and gave the exact question in 24 |
| **restore from the retrieved chunks** | **50** | **about 0.1 s** | chosen; gold chunk first in 44 items, in the top 20 in 62 |

Times on the laptop, median of 20: one retrieval with diacritics 274 ms; retrieve bare, restore, retrieve again 380 ms, of which the restoring step is 11 ms. A question typed with diacritics costs nothing more.

## The fix, behind `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED` (default `false`, DEC-061)

1. The bare question is retrieved as today, with the permission filter.
2. Each word takes the form that fits best between its neighbours in those chunks and in a short list of everyday phrases (question words, pronouns, function words): a bigram model and Viterbi (`app/retrieval/diacritics.py`).
3. Retrieval runs again with the restored question, and the prompt and the validators read it. The stored question stays as typed.

- Only marks are added: words, order, numbers and case stay. A word seen nowhere stays bare.
- A question with any diacritic is left alone. So is one where fewer than half of the words have a marked form: none of the 84 English questions in the repository's tests is changed.
- The marks come only from chunks the user may read.

**How right the restored questions are:** 90.5% of the words, and 21 of 72 questions exactly. Of the 117 words that differ, 30 stay bare and 87 get a wrong mark, in 47 questions ("mới" as "mỗi", "có" as "cổ").

## Limits

- **A wrong mark can change what is asked.** The LLM reads the restored question, so a wrong answer is possible where today there is a refusal. Only a run with the LLM shows how often. That decides the flag (DEC-061).
- **The phrase list and its weight were set while looking at the same 72 questions.** The share of right words hardly moves with the weight (89.4% to 90.3% for weights 2 to 12), but the result on new questions may be lower.
- **The questions were stripped by a program.** Real ones also have abbreviations and typing errors.
- Two items with all values in the prompt when typed with diacritics still lose one (DEV3-006, DEV3-036). DEV3-001 reaches the prompt bare and not restored. DEV3-058, typed without diacritics in the dev set itself, gains.
- Only the simple answer path is changed.
