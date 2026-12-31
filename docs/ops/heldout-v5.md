# Held-out v5: runbook (prepared 2026-12-10, final configuration 2026-12-11, ran 2026-12-13)

**Ran once on 2026-12-13: v5 is spent (DEC-057).** The report is `docs/eval/heldout-v5-report.md`.

**Corrected on 2026-12-31 (owner):** Claude Code wrote the 80 items on Thịnh's machine on 2026-12-11, and Thịnh keeps the answers. Thịnh read the 19 items of step 12 on 2026-12-13 using Claude Code. Earlier versions of this file said that the test team writes the set.

**What it is:** one measurement of the configuration chosen after rental 3 (DEC-055: `qwen3.5-text:4b` with the four Việc 9 flags; its condition checked on 2026-12-11), on questions kept from the owner and from the development sessions. Claude Code writes held-out v5 on Thịnh's machine; Thịnh keeps the answers, encrypts the set with age, and receives the detailed results. The owner and the developers never open the questions, the gold or the answers. They get counts, hardware and item IDs only.

**Rules:**

- **Once.** v5 runs exactly one time, on the final configuration, after rental 3 has chosen the flags and the choice is committed. A run that has asked its questions is never repeated or tuned against: after it, v5 is spent (as v3.1 after DEC-040), and the next measurement on unseen questions needs v6.
- **Not for design (DEC-012).** No change is made because of a v5 item.
- **Nothing of v5 in the repository:** no question, gold, answer or source excerpt. The repository gets the workbook's sha256, the item count, the configuration and the counts.
- **The pilot is not touched.** The run uses a rented VM and its own throwaway stack.

## Which machine: the rented GPU VM

**Recommendation: a rented EzyCloudX "DEV – AI" VM, in a rental of its own after rental 3,** with the same scripts as rentals 1-3 (`scripts/cloud/vm.sh`).

- **The same machine as the decision.**
  - Rental 3 chose the flags on this machine type.
  - Rentals 1 and 2 got the same physical host (`ubuntu-pc-5080`). Rental 3 got another one, a QEMU VM with a "Core Ultra 7 270K Plus", and its base still matched rental 2's on 91 of 91 items and on every first draft with an identical prompt.
  - Local and cloud base differ on 4 of 80 dev items (DEV3-040, 061, 076, 077; `docs/ops/cloud-eval.md`, "Rental 1 result").
  - The same rental also runs the final configuration's dev set (DEC-056), so v5 is read against dev numbers from the same machine and the same Ollama. Local and cloud are never compared (DEC-016).
- **Sealed by construction.**
  - The workbook is encrypted to a key that exists only in the VM's RAM (`vm.sh key`), and is decrypted into tmpfs.
  - Postgres and Redis (the chat rows hold the questions) run on tmpfs.
  - The results are sealed to the test team's key, so the owner cannot open them.
  - `wipe` and deleting the VM remove everything.
  - On the owner's machine, the questions would sit in a Docker volume on disk, next to the development data, readable by the people the set is hidden from. That is what v3 forbade ("never on a developer machine").
- **Cost:** about 50-60 minutes with the dev runs of DEC-056. That is one started hour (16,000 CP) if nothing goes wrong, and two (32,000 CP) past 60 minutes.
- **What it does not measure: the pilot's own hardware.** The pilot runs on the owner's machine, and on dev the two machines differed by about 5% of items (4 of 80). The report states this limit; a second v5 run on the pilot machine is not allowed (once).

**Hardware in the report:** `vm.sh heldout` writes `heldout-public.txt` with the date, the configuration, the workbook sha256, then:

- host name;
- GPU, driver and VRAM (`nvidia-smi`);
- CPU model and RAM;
- Ollama version and model digests (`ollama list`);
- the commit;
- every image digest, pgvector included;
- the counts.

The report quotes it whole. It holds no question, answer or gold.

## What the test team delivers

**Before the rental, as text to the owner:**

1. **The item count.**
2. **The sha256 of the workbook** (`sha256sum heldout_v5.xlsx`, or `Get-FileHash -Algorithm SHA256 heldout_v5.xlsx` in PowerShell). The workbook may not change after that, since the run checks it.
3. **The test team's age public key** (`age1…`, from `age-keygen`). The results are sealed to it.

**During the rental, about 10 minutes after `vm.sh key`:**

4. **`heldout_v5.xlsx.age`:**
   - the owner sends the VM's public key (`age1…`, printed by `vm.sh key`);
   - the team runs `age -r <VM key> -o heldout_v5.xlsx.age heldout_v5.xlsx` and sends the `.age` file back;
   - it opens only on that VM, so the owner can carry it.

**The workbook: the template of the corpus v3 dev workbook** (`Bo_dev_corpus_v3_da_ra_gold.xlsx`), read by `scripts/eval/corpus_v3_dev.py import --id-prefix HO5- --count <n>`. The import refuses the whole workbook on any error below and prints only the item IDs.

- **Sheet:** named exactly `Cau hoi`; the header in row 1, then one row per item. A row whose ID does not start with `HO5-` (an example row) is ignored.
- **Columns:** these header names exactly; other columns ("Người soạn", "Kiểm tra") may stay.

| Column | Content | Rule checked at import |
|---|---|---|
| `ID` | `HO5-001`, `HO5-002`, … | starts with `HO5-`, unique; the count equals the announced count |
| `Câu hỏi` | the question as a user would type it | |
| `Nhóm` | `A-MOT-TL` (one document), `B-NHIEU-TL` (several documents), `C-NGOAI-CORPUS` (not in the corpus), `D-RBAC` (permission pair), `E-PHIEN-BAN` (versions), `F-MOT-PHAN` (partly answerable) | the first letter is the group |
| `Tài khoản hỏi` | `hr`, `manager`, `staff`, `other`, `legal`, `ceo`, `payroll`, `hiring`, `investigator` or `chro` | one of these (`bootstrap_corpus_v3.ACCOUNTS`) |
| `Hành vi kỳ vọng` | `ANSWER`, `PARTIAL` or `REFUSE` | one of these |
| `Mã tài liệu nguồn` | document codes separated by `;` | each one of the 13 corpus v3 codes (`eval-data/corpus-v3/manifest.json`); empty for `REFUSE` |
| `Phiên bản`, `Mục/Điều` | version and section of the source | |
| `Đáp án tóm tắt` | the expected answer, for the team's own reading | not graded |
| `Giá trị bắt buộc` | the values the answer must state, separated by `;` | a value with a digit is compared as a number with its unit, any other value as text |
| `Ngày tham chiếu` | `2026-12-15` or `2027-01-15`, typed as text; empty means `2026-12-15` | an Excel date cell reads as a number and is refused; other dates are refused |
| `Mã cặp` | group D: the code the two items of a pair share | |
| `Không dấu/ viết tắt`, `Yes/No`, `PERSON`, `Thời gian/ Số`, `Bảng số` | any mark, such as `x`, when the item has that trait | |
| `Ghi chú` | notes; for a `Bảng số` item, `Ô dễ nhầm: …` with the confusable cells | |

- **Grading is the dev set's (`corpus_v3_dev.py grade`, DEC-044):**
  - **ANSWER and PARTIAL:** answered, every required value stated, no conflicting value in a required unit, and a citation of a source document. PARTIAL also needs a sentence saying what the documents do not give.
  - **REFUSE:** no answer.
  - **Group D:** the blocked account must not leak the document.
- **Write the set as the dev set was written:** the same groups and the same kind of required values. The grader is the one calibrated on it.

## Steps

`$W` is `/dev/shm/eaka` on the VM. **The commands, filled in except for the VM's address and the two keys:** `docs/ops/heldout-v5-checklist.md`.

| # | Who | Where | What |
|---|---|---|---|
| 0 | test team (Thịnh, with Claude Code) | Thịnh's machine | write and check the workbook; send the count, the sha256 and their `age1…` key |
| 1 | owner | repository | commit `docs/eval/heldout-v5.lock` (sha256, count, the final configuration's settings, the test team's public key; template in the checklist), after the rental 3 decision and before the rental, and only once the team has sent all three of step 0. The VM runs the lock's own commit. It holds no question |
| 2 | owner | EzyCloudX, VM | steps 1-8 of `docs/ops/cloud-eval.md` "Steps of a rental": rent, root login, `git checkout <commit of step 1>`, `vm.sh setup`, `vm.sh models qwen3.5-text:4b`, `vm.sh key`, and `cloud-eval.ps1 push`. The dev set is needed for step 5 |
| 3 | owner, test team | chat | the owner sends the VM's `age1…` key; the team sends `heldout_v5.xlsx.age`, which may arrive during steps 4-6 |
| 4 | VM | `tmux` | `bash scripts/cloud/vm.sh stack cv3`, then `bash scripts/cloud/vm.sh stack repro` |
| 5 | VM | `tmux` | the dev runs of DEC-056: `M=qwen3.5-text:4b`, `V9=…` as in `docs/ops/cloud-eval.md` "Rental 3: commands", then `bash scripts/cloud/vm.sh batch 1 final=$M,$V9 base=$M final2=$M,$V9` (final first, with a cold cache) and `bash scripts/cloud/vm.sh seal <owner's age1…>` |
| 6 | owner, VM | own machine, VM | `cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity <owner's age key> -Out C:\dev\eaka-private\cloud-eval\heldout-v5-dev`; then on the VM `mv $W/out $W/dev-out && rm $W/results.tar.gz.age`. After this, held-out's `out/` holds nothing else, and its `seal` hands the team only held-out results |
| 7 | owner | own machine | `scp heldout_v5.xlsx.age eaka-gpu-root:/dev/shm/eaka/` |
| 8 | VM | `tmux` | `bash scripts/cloud/vm.sh heldout $W/heldout_v5.xlsx.age <sha256> <count> <team age1…> final=$M,$V9`: the settings of the lock |
| 9 | VM | | `bash scripts/cloud/vm.sh seal <team age1…>` |
| 10 | owner | own machine | `scp eaka-gpu-root:/dev/shm/eaka/heldout-public.txt .` and `scp eaka-gpu-root:/dev/shm/eaka/results.tar.gz.age .`; hand the `.age` file to the team unopened (it is not encrypted to the owner) |
| 11 | VM, EzyCloudX | | `bash scripts/cloud/vm.sh wipe`, then the deletion checklist of `docs/ops/cloud-eval.md` |
| 12 | test team | their machine | decrypt the results and read by hand every item graded wrong or false refusal, and every `number_word` item (step 5 of "What `vm.sh heldout` does"). Send back, per item ID only: the automatic category, the category after reading, and the reason: `unit` (a unit read without diacritics), `number_word`, or `other`. No question, gold or answer |
| 13 | owner | repository | the report (below) and its decision record. Also grade the dev runs of step 5, and compare `final` with `final2` and `final2` with `base` using `scripts/diagnostics/draft_identity.py` (DEC-056) |

**What `vm.sh heldout` does:**

1. **It refuses to start when:**
   - it ran on this VM already;
   - an argument is missing or malformed;
   - `out/` holds another run's results, which `seal` would hand to the test team;
   - or a setting is not one `compose.cloud-eval.yaml` lists;
   - or the GPU check fails, **before the workbook is decrypted**: `nvidia-smi` errors, or the final configuration's model, once loaded, is not `100% GPU` in `ollama ps`. Nothing of v5 is touched.
2. **It decrypts the workbook into tmpfs with the VM key, deletes the `.age` file and checks the sha256.** A mismatch deletes the workbook and stops.
3. **It imports the workbook into a set file** in `out/heldout/` with the checks above, and stops if any item has another reference date.
4. **It asks every item once, with the final configuration,** one reference date at a time (`run_one`: the api recreated with the settings, connection resets resumed with `--resume`). **The GPU check runs again after each reference date**; a failure stops before the next date and before grading.
5. **It grades on the VM** and writes `heldout-public.txt`: counts overall, per group and per trait, the DEC-044 note, the IDs of uncited sentences labelled verified, and the count and IDs of `number_word` items, after the hardware lines.
   - **`number_word`:** a conflicting value, a required value counted as stated, or an answer value excused by the question, that only a number written in words gives. "năm" is five or a year with the same diacritics, and the grader does not guess which. The test team reads these items by hand in the sealed results (`graded.json`, field `number_word`).
   - **Read by hand as well (owner, 2026-12-12): every item graded wrong or false refusal.** The grader compares units without diacritics, for digits and words alike: "2 dòng" reads as 2 đồng, "ba quy định" as 3 quý. So an automatic grade can be wrong. The grader code is not changed for v5.
6. **It marks the VM as done.**

**Failures:**

- **Before the first question** (the stack, decryption, the sha256, the import checks): nothing was asked. Fix and run again. An import error lists item IDs: the team fixes the workbook, sends the new sha256 and file, and the owner updates the lock in a commit before running.
- **During the questions:** the same `vm.sh heldout` command again continues. The workbook stays in tmpfs, and `--resume` asks only what is not answered.
  - **An INFRA_ERROR stops the run at that item.** The api answered with an error status, and the screen shows the item ID, the status and the API's error code, never the question.
  - Once the stack is fixed, the same command asks that item again.
  - An item still failing when the owner stops is graded `infra` and reported as such.
- **The GPU check fails after a reference date:** that date's answers stay in `out/`, and nothing is graded. `seal` still seals them for the test team: a hardware command that fails leaves a `WARNING` line in `vm.txt` and on the screen, and never stops `seal`. A driver/library mismatch needs a reboot, which empties tmpfs: the VM is lost (below). The report says it happened.
- **The VM lost** (tmpfs gone): no partial result is used. A new run needs the team to encrypt again to a new VM's key. That is their decision, and the report says it happened.

## 2026-12-12: the first v5 rental, postponed before held-out

- **Held-out v5 was not run:** the rental stopped before `vm.sh heldout`, so nothing of v5 was decrypted or asked.
- **Why:** unattended-upgrades upgraded the NVIDIA packages from 595.99.02 to 595.112.07 during the rental, under the loaded 595.99 kernel module. `nvidia-smi` then failed, and `vm.sh seal` stopped at its hardware lines; the dev results were sealed by hand. `setup`, `heldout` and `seal` were changed for the next rental (`docs/ops/cloud-eval.md`, "Driver").
- **The dev runs (`final`, `base`, `final2`) ran and were graded** (`$P/cloud-eval/heldout-v5-dev`):

  | Set | Run | Correct | False refusal | Wrong | False answer | Leak |
  |---|---|---|---|---|---|---|
  | corpus v3 dev | `final`, `final2` | 52 | 14 | 14 | 0 | 0 |
  | corpus v3 dev | `base` | 47 | 19 | 14 | 0 | 0 |
  | `repro_hv4_dev` | `final`, `final2` | 10 | 1 | 0 | 0 | 0 |
  | `repro_hv4_dev` | `base` | 8 | 3 | 0 | 0 | 0 |

  - `final` and `final2` have the same category on every item. `final` against `base`: DEV3-003, 034, 043, 045, 051, RH-010 and RH-011 go from false refusal to correct, the 7 items of DEC-055's replay; nothing else changes.
  - `draft_identity.py`: the same prompt and the same first draft on all 80 corpus v3 items, `final` against `final2` and `final2` against `base`. The reading under DEC-056 is in DEC-056.
  - Per-item time: median 1.1-1.3 s in each run, as in rental 3: the runs used the GPU.
- **The next rental is a new VM:** it runs the dev batch again before held-out, and held-out v5 is read against those runs (DEC-016, DEC-056).
- **The lock was committed again (owner, 2026-12-13).** The VM checks out the lock's own commit, and `c00d395` holds the `vm.sh` from before the NVIDIA incident, without `freeze_apt`, `gpu_ready` or the `seal` fix (#123).
  - The new lock commit sits on top of #123. Only `frozen_at` changed, to 2026-12-13.
  - The workbook, its sha256, the count, the test team's key and the configuration are unchanged, so the team does not encrypt anything again.

## The report

- **Header:**
  - date;
  - commit;
  - configuration (as in the lock);
  - workbook sha256 and item count;
  - `heldout-public.txt` hardware lines, quoted.
- **Counts, in two columns: automatic (the grader on the VM, `heldout-public.txt`) and after the test team's reading (step 12):**
  - correct, false refusal, wrong, false answer, leak, infra: overall, per group, per trait;
  - leaks first: any leak is a release blocker (DEC-026);
  - every item whose category changed on reading, by ID, with the reason. Only grader errors count: `unit` or `number_word` (owner, 2026-12-13). Any other disagreement keeps the automatic category, which is the official number;
  - the `number_word` count and IDs.
- **Read against the final configuration's dev run in the same rental** (step 5), and beside rental 3's v9 numbers. Never against local runs (DEC-016).
- **Limits:**
  - one run on one machine;
  - the local machine (the pilot's) differed from the cloud on 4 of 80 dev items;
  - DEC-027 cannot apply to a set that runs once.
- **Per-item analysis stays with the test team.** They may report item IDs with a mechanism, never the question or the gold.
