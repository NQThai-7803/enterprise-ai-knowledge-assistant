# Local backend images: source commits (2026-12-07)

Deleted from this machine with the owner's approval (DEC-050, 2026-12-07). Each can be rebuilt from its commit with `git archive <commit> | docker build --target runtime`.

- **Commit:** the image label `eaka.commit`, or the commit in the tag.
- **Unlabelled images:** the time the image was built, set against `git log`.

## Deleted

| image `eaka-backend:` | id | built | commit |
|---|---|---|---|
| `demo-9c6f83e` | `049acdccbab1` | 2026-12-04 | `9c6f83e` feat(rag): version-aware answers behind RAG_VERSION_AWARE_ENABLED (tag) |
| `smoke-51c1767` | `4a843e206b2f` | 2026-11-21 | `51c1767` merge of PR #55 `feat/ui-br-10-12` (tag) |
| `main-bb60566` | `7ac20ed865a2` | 2026-11-08 | `bb60566` merge of PR #8 `feat/fix-2c-defaults` (label) |
| `fix2c` | `3fa5e7f69a16` | 2026-11-08 | `88067d6` fix(rag): leave Vietnamese question words out of the short-answer check (label) |
| `fix2b` | `acc743a38c45` | 2026-11-07 | `dc3fa38` fix(rag): reject a short answer that its source does not hold (label) |
| `fix2a` | `787c50ea5363` | 2026-11-06 | `3f4f046` feat(rag): count how often reselection of a rejected answer runs (label) |
| `fix2` | `f85b9bf1b109` | 2026-11-06 | `211afff` feat(rag): add a flag that limits moving a rejected answer to another source (label) |
| `fix1` | `37f0370568b1` | 2026-11-05 | `89417e7` feat(rag): add RAG_DETERMINISTIC_ROUTE_MODE and strip internal evidence labels (label) |
| `prompt45` | `dd19bad2bc68` | 2026-11-05 | `dec733a` docs(rag): state that the cross-encoder has not run in verified measurements (label) |
| `prompt3g` | `a6a8b7c6b684` | 2026-10-31 | `181a3be` feat(llm): warn on possibly truncated prompts, optional fail-safe (label) |
| `prompt3f-knn-test` | `d707f06da7ba` | 2026-10-31 | `b7cda4a` (label); not in the repository history |
| `prompt3f-seed` | `e7950edd63ee` | 2026-10-31 | `84f71e7` feat(llm): add LLM_SEED and a reproducible eval configuration (label) |
| `prompt3e-knn-test` | `93ca488b4677` | 2026-10-31 | `71e2c50` (label); not in the repository history |
| `prompt3e-fix` | `37d90c523ed3` | 2026-10-31 | `7631ae9` test(eval): add the UAT Q001-Q100 eval harness with an Ollama warm-up (label) |
| `prompt3d-fix` | `24badf0b7d86` | 2026-10-31 | `4534430` fix(rag): repair mojibake bullet and dong-sign literals (label) |
| `prompt3d-fix-test` | `048e6371b968` | 2026-10-31 | `4534430`, the test target of `prompt3d-fix` (label) |
| `prompt3d-uat` | `cf38303759d5` | 2026-10-30 | `9148a7c` chore(claude): commit project skills and ignore local Claude settings (label) |
| `prompt3c-test` | `22d3338e511f` | 2026-10-30 15:11 | no label: working tree after `ceb3a05`, before the PROMPT 3c commits up to `bd56fed` |
| `prompt3b-test` | `7e8c1a6b51df` | 2026-10-30 13:04 | no label: working tree after `771b687`, before the PROMPT 3b commits up to `ceb3a05` |
| `prompt3-lock-test` | `0d91fd0ac285` | 2026-10-30 12:28 | no label: `030acdf` build: install backend from approved requirements.lock (one minute earlier) |
| `prompt3-lock` | `ca8e08c933c8` | 2026-10-30 12:17 | no label: working tree before `030acdf`; the image `PROJECT_STATUS.md` records under PROMPT 3 (`4fc4f34`) |

## Kept

`baseline-v2` and `heldout-v1` reproduce the figures in the reports. `demo-857183b` was approved for deletion but is still used by the stopped containers of `eaka-corpusv3` and `eaka-repro`, which were not. `fix2a-defaults` was not in the approved list.

| image `eaka-backend:` | id | commit |
|---|---|---|
| `baseline-v2` | `f8847958995e` | `1b4cdfe` feat(retrieval): make exact KNN over permitted chunks the default (label) |
| `heldout-v1` | `4f8152b4fe7c` | `f3cdbf3` docs: record PROMPT 4 item 3 state before the host restart (label) |
| `demo-857183b` | `d9edf4234c9d` | `857183b` merge of `feat/uncited-unverified-label` into `measure/label-version`: the DEC-048 label/version measurement (tag) |
| `fix2a-defaults` | `5d0dc21d2eae` | `0c463f3` feat(rag): turn on the refusal and unit guards by default (label) |
