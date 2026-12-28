# RAG scorecard: corpus_v3_dev

Written by `scripts/eval/scorecard.py` from saved results. Do not edit by hand.

> **Not today's `main`.** This is the saved trace of 2026-12-07, commit `83b3d37`. The scores of `main` are NOT_VERIFIED.

## In short: v8base_r1

- **Right:** 46 of 80 questions. Refused wrongly: 19 of 64. Wrong: 15 of 64. Permission leaks: 0 of 5.
- **Best at:** questions to refuse, 16 of 16 right. Read it with `Refused wrongly`: a system that always refuses gets full marks here.
- **Worst at:** questions the documents answer only in part, 0 of 8 right.
- **Search:** Recall@5 0.896 (0.826-0.958), MRR@10 0.776 (0.692-0.854).
- **Fails most often at:** `generation`, 15 of 34 failures. Writing: the prompt had what it takes, and the model refused, left something out or stated something wrong.

## Answers

| Metric | v8base_r1 | What it means |
|---|---|---|
| **Right** | 46 of 80 | EAKA did what the question calls for. |
| - questions the documents answer in full | 30 of 56 | EAKA must answer and cite the source. |
| - questions the documents answer only in part | 0 of 8 | EAKA must give that part and say what is missing. |
| - questions to refuse | 16 of 16 | The documents have no answer, or this person may not read it. Read it with `Refused wrongly`: a system that always refuses gets full marks here. |
| **Refused wrongly** | 19 of 64 | The documents answer the question, and EAKA said they do not. |
| **Wrong** | 15 of 64 | EAKA answered, and a value, the conclusion or the source is wrong or missing. |
| **Answered without a basis** | 0 of 11 | The documents do not have the answer, and EAKA gave one. |
| **Permission leaks** | 0 of 5 | The person may not read the document, and the answer showed some of it. Must be 0. |
| Not graded | 0 of 80 | A technical failure. It is left out of the lines above. |

## Where the failed questions fail

Each question counts once, at the first layer that failed.

| Layer | v8base_r1 | What it means |
|---|---|---|
| `retrieval_recall` | 3 of 34 | Search: a needed value is not in the first 20 chunks. |
| `retrieval_selection` | 7 of 34 | Choice: every value was found, not every one reached the prompt. |
| `generation` | 15 of 34 | Writing: the prompt had what it takes, and the model refused, left something out or stated something wrong. |
| `verification` | 8 of 34 | Checking: a draft had every value, and the validator refused it. |
| `grading` | 1 of 34 | The answer has every value and is still not right: read by hand. |
| `gate` | 0 of 34 | Stopped before the search. |

Notes on v8base_r1:

- `retrieval_metrics.py` counts 10 questions found but not in the prompt: only the question's own documents count there, and right answers are included. In this table any document in the prompt counts, and only failed questions are included.
- DEV3-060: under `grading` because `layer_analysis.py` does not know the yes/no rule of DEC-067. The values are right, the conclusion is not.

## Search

The 64 questions with a value to find, after the version filter. In brackets: 95% bootstrap over questions, seed 20261231.

| Metric | v8base_r1 | What it means |
|---|---|---|
| Recall@1 | 0.596 (0.484-0.706) | The share of a question's needed values within rank 1, averaged. |
| Recall@3 | 0.792 (0.698-0.878) | The share of a question's needed values within rank 3, averaged. |
| Recall@5 | 0.896 (0.826-0.958) | The share of a question's needed values within rank 5, averaged. |
| Recall@10 | 0.935 (0.880-0.982) | The share of a question's needed values within rank 10, averaged. |
| MRR@10 | 0.776 (0.692-0.854) | The mean of 1 / the rank of the first useful chunk: 1 if always first. |

## What was measured

| | v8base_r1 |
|---|---|
| Question set | corpus_v3_dev |
| Questions | 80 |
| Measured on | 2026-12-07 |
| Commit | 83b3d37 |
| Configuration | v8base: the defaults of that commit, Việc 8 flags off |
| Grading rule | DEC-067 |
| Graded on | 2026-12-28 |
| Commit of the grader | 1f3670a |
| Answers a person still has to read | 0 |

## Limits

- A development set: EAKA is tuned on it, so new questions may do worse.
- 0 out of a few questions is no proof, only no case among them.
- Not to be compared with numbers of another commit, day or grading rule. The script refuses to put them on one page.
