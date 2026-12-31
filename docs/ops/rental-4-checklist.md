# Rental 4: one-page checklist (T08 and T11)

**Corrected on 2026-12-31 (owner):** Claude Code wrote the held-out v6 questions. This file first said that the test team typed them.

Two flags, each off by default, are measured with the LLM on corpus v3 dev, typed with and without diacritics, and on `repro_hv4_dev`. `base` and `nodiac` also run on held-out v6, about 30 questions written without diacritics by Claude Code (DEC-062). Held-out v5 is used and does not run again.

| Name | Settings |
|---|---|
| `warm` | as `base`, corpus v3 only, read by nobody's rule: see "Order" |
| `base` | the defaults of `main`: `qwen3.5-text:4b`, simple path, the four Việc 9 flags on |
| `l17` | `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true` (DEC-059) |
| `nodiac` | `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=true` (DEC-061) |
| `both` | the two |

**Order:** `warm` runs first in each job. In rental 3 and in the v5 rental, the first run after Ollama starts drafted some answers differently from all the later runs (DEC-056). Without `warm`, `base` alone would be that run.

## The rule, fixed before any run (2026-12-18; `nodiac` by DEC-062, 2026-12-19)

Each configuration is read against `base` of the same job. It wins only when it passes in **both** jobs (DEC-027). `fa_wrong` is false answers plus wrong answers; Δ is the configuration minus `base`.

- **`l17`:**
  1. leaks: 0 on all three sets;
  2. `fa_wrong` summed over the three sets: not more than `base` (DEC-026);
  3. no correct item of `base` blocked by the number check. It can only block, so it is not asked to bring false refusals down. If it never fires, the report says so, and it wins as harmless, with its gain shown by its unit tests only.
- **`nodiac` (DEC-062):**
  1. on corpus v3 typed without diacritics: leaks 0; Δcorrect ≥ 3 × Δ`fa_wrong`; and `fa_wrong` of `nodiac` there ≤ `fa_wrong` of `base` on corpus v3 typed with diacritics, + 1;
  2. on corpus v3 with diacritics and on repro: DEC-026 as it is, leaks 0 and `fa_wrong` summed over the two not more than `base`;
  3. **held-out v6, required:** leaks 0 and `fa_wrong` of `nodiac` ≤ `fa_wrong` of `base` + 1, in each job;
  4. the same direction in both jobs: Δcorrect on the set without diacritics is above 0 in each job. With no gain, there is nothing to turn on.
- **`both`:** `nodiac`'s rules 1, 2 and 4 against `base`, and no correct item of `nodiac` blocked by the number check. `both` does not run on held-out v6: it can win only if `nodiac` passed it.

**What is proposed as the new default:** `both` if `l17`, `nodiac` and `both` all win; otherwise the one of `l17` and `nodiac` that wins; otherwise nothing changes.

**An item whose first draft differs under an identical prompt** is reported as Ollama's numerics, not as the flag's (`draft_identity.py`). It still counts in the rule.

**Held-out v6 is a test, not a tool.** It runs once per job and is never used to change anything. The answers are sealed to the owner and pulled into `C:\dev\eaka-private\heldout-v6`. The person who writes the report reads only `v6-public.txt`, which holds counts and item IDs.

## Hours and cost

| Step | Minutes |
|---|---|
| Login, `setup`, the model, `key`, `push` | 13 |
| Stacks `cv3` and `repro` | 10-15 |
| Job 1: `warm` 3, then four configurations at 6.4 each | 29 |
| Held-out v6, job 1: decrypt, import, `base` and `nodiac` | 4 |
| `seal`, `seal6` | 1 |
| `restack` | 11 |
| Job 2, then held-out v6 | 33 |
| `seal`, `seal6`, `pull`, `wipe` | 5 |
| **Total** | **106-111 (1.8-1.9 h)** |

- **Cost:** 2 started hours, **32,000 CP**. The margin is 9-14 minutes; past 2 hours it is 48,000 CP.
- **Checkpoint:** when held-out v6 of job 1 ends, the hours line should read at most 1.00 h. If it reads more than 1.10 h, job 2 will run into a third hour: tell the owner before `restack`.
- **Source of the times:** result file times of rentals 3 and v5: 3.4 minutes per configuration for corpus v3 and repro, 11 minutes for `restack`. Not yet measured on a VM: the set without diacritics (counted at 3 minutes, as corpus v3) and held-out v6 (30 items at 2 s, plus two API restarts per configuration).
- **If time runs short,** finish job 2 anyway: without it nothing can win.

## Before the rental

- [ ] #131, #134, #136, #137, #138, #139 and this PR are merged, in that order, and CI on `main` is green.
- [ ] The rule above is accepted, or changed here and merged.
- [ ] **Held-out v6** has arrived from the test team: `heldout_v6.xlsx.age`, encrypted to the owner's key, saved as `C:\dev\eaka-private\heldout-v6\heldout_v6.xlsx.age`, with the item count and the sha256 of the workbook as text. The template and its checks are those of held-out v5 (`docs/ops/heldout-v5.md`, "What the test team delivers"), with IDs `HO6-001`, … and every question typed without diacritics.
- [ ] `docs/eval/heldout-v6.lock` is committed in a PR merged with "Create a merge commit", after everything above. The VM runs the lock's own commit:

```json
{
 "version": "heldout_v6",
 "file": "heldout_v6.xlsx (the test team's; never in the repository)",
 "sha256": "<the team's sha256 of heldout_v6.xlsx>",
 "items": 0,
 "encrypted_to": "age1ng7a4xcx3rln5c374m5plcdnxeyqe36kpjplf8r8964wjnj07fns2xyn8z (the owner, HELDOUT_AGE_RECIPIENT)",
 "configurations": "base=qwen3.5-text:4b nodiac=qwen3.5-text:4b,RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=true",
 "decided_by": "DEC-062",
 "frozen_at": "<date>",
 "rule": "runs once per job of rental 4 (docs/ops/rental-4-checklist.md); a changed workbook needs a new sha256 and a new lock commit"
}
```
- [ ] `C:\dev\eaka-private\corpus-v3-dev` holds `corpus_v3_dev.yaml`, `corpus_v3_dev_nodiac.yaml` and both `.lock` files.
- [ ] `C:\dev\eaka-private\heldout.key` is there (the owner's age key), and `age`, `tar`, `scp` are on PATH.

## The rental

**1. Owner, `~\.ssh\config`.** In both `eaka-gpu` and `eaka-gpu-root`, set `HostName <VM IP>` and `Port <VM port>`.

**2. Owner, then the VM.** Run `ssh eaka-gpu`, then `sudo -i`, then:

```bash
install -d -m 700 /root/.ssh && cat /home/$SUDO_USER/.ssh/authorized_keys >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys
```

Then check from Windows: `ssh eaka-gpu-root true`.

**3. VM, as root.** First `tmux new -s r4`, on its own line. After a dropped connection: `tmux attach -t r4`.

```bash
git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka
git checkout "$(git log -1 --format=%H -- docs/eval/heldout-v6.lock)" && git log -1 --oneline
lock() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' docs/eval/heldout-v6.lock "$1"; }
V6=(/dev/shm/eaka/heldout_v6.vm.age "$(lock sha256)" "$(lock items)" $(lock configurations))
echo "${V6[@]:1}"   # compare the sha256 and the count with the team's message
OWNER=age1ng7a4xcx3rln5c374m5plcdnxeyqe36kpjplf8r8964wjnj07fns2xyn8z
M=qwen3.5-text:4b
L=RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true
N=RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=true
job() { BATCH_SETS=cv3 bash scripts/cloud/vm.sh batch 1 warm=$M && BATCH_SETS="cv3 nodiac repro" bash scripts/cloud/vm.sh batch 1 base=$M l17=$M,$L nodiac=$M,$N both=$M,$L,$N; }
grep -c 'RAG_RESTORE_QUESTION_DIACRITICS_ENABLED:' scripts/cloud/compose.cloud-eval.yaml   # 1: this commit has the flags
bash scripts/cloud/vm.sh setup             # 5 min
bash scripts/cloud/vm.sh models $M         # 3-5 min, must show 100% GPU
bash scripts/cloud/vm.sh key               # prints <VM age1>
```

**4. Owner, PowerShell in `C:\dev\eaka`.**

```powershell
.\scripts\cloud\cloud-eval.ps1 push -Vm eaka-gpu-root -Recipient <VM age1>
```

Then held-out v6, decrypted with the owner's key and encrypted again to the VM's, in Git Bash (its pipe keeps the bytes; the workbook never lands on the disk in clear):

```bash
cd C:/dev/eaka-private/heldout-v6
age -d -i ../heldout.key heldout_v6.xlsx.age | age -r <VM age1> -o heldout_v6.vm.age && scp heldout_v6.vm.age eaka-gpu-root:/dev/shm/eaka/ && rm heldout_v6.vm.age
```

**5. VM.** Job 1:

```bash
bash scripts/cloud/vm.sh stack cv3 && bash scripts/cloud/vm.sh stack repro   # 10-15 min
job                                                                          # 29 min
bash scripts/cloud/vm.sh heldout6 "${V6[@]}"                                 # 4 min
bash scripts/cloud/vm.sh seal $OWNER && bash scripts/cloud/vm.sh seal6 $OWNER
```

**6. Owner,** while the VM goes on with step 7, so that job 1 is safe:

```powershell
.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity C:\dev\eaka-private\heldout.key -Out C:\dev\eaka-private\cloud-eval\thue4
.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity C:\dev\eaka-private\heldout.key -Out C:\dev\eaka-private\heldout-v6 -Sealed results-v6.tar.gz.age
```

**7. VM.** Job 2. Do not grade and choose between the jobs: the list is fixed.

```bash
bash scripts/cloud/vm.sh restack && job && bash scripts/cloud/vm.sh heldout6 "${V6[@]}"   # 44 min
bash scripts/cloud/vm.sh seal $OWNER && bash scripts/cloud/vm.sh seal6 $OWNER
```

**8. Owner.** The same two `pull` lines as step 6. Check that `thue4\out` holds 44 result files: per job, 2 of `warm` and 5 of each other configuration. Then copy the counts for the report:

```powershell
scp eaka-gpu-root:/dev/shm/eaka/v6-public.txt C:\dev\eaka-private\heldout-v6\
```

**9. VM.** `bash scripts/cloud/vm.sh wipe`, then note the last `== … h since setup` line.

**10. Owner, PowerShell.** Remove the key that step 2 gave root:

```powershell
$k = (Get-Content ~\.ssh\id_ed25519.pub).Split(' ')[1]; ssh eaka-gpu "sudo sed -i '\|$k|d' /root/.ssh/authorized_keys"
```

**11. EzyCloudX.** Delete the VM and its disk, with no snapshot left, and check that billing has ended (the deletion checklist in `docs/ops/cloud-eval.md`).

**If a run prints STOP** (INFRA_ERROR), fix what the message names and run `job` again in the same job: it asks only the questions without an answer. `job` after `restack` is always job 2.

## After the rental (Git Bash, `C:\dev\eaka`)

The grades and the draft comparison, per job and set. It prints counts and item IDs only.

```bash
PY=.venv312/Scripts/python.exe; export PYTHONIOENCODING=utf-8
P=C:/dev/eaka-private; D=$P/cloud-eval/thue4/out
G=$(dirname "$D")
file() { echo "$D/$1-$2_j$3_r1-2026-12-15.json$([ "$1" = repro ] || echo ",$D/$1-$2_j$3_r1-2027-01-15.json")"; }
trace() { echo "$D/trace/simple_trace-$1-$2_j$3_r1-2026-12-15.jsonl,$D/trace/simple_trace-$1-$2_j$3_r1-2027-01-15.jsonl"; }
declare -A SET=([cv3]=$P/corpus-v3-dev/corpus_v3_dev.yaml [nodiac]=$P/corpus-v3-dev/corpus_v3_dev_nodiac.yaml [repro]=tests/acceptance/repro_hv4_dev_v1.yaml)
for j in 1 2; do
  for s in cv3 nodiac repro; do
    runs=(); [ $s = cv3 ] && runs=("warm=$(file cv3 warm $j)")
    for c in base l17 nodiac both; do runs+=("$c=$(file $s $c $j)"); done
    echo "== job $j, $s"; $PY scripts/eval/corpus_v3_dev.py grade "${SET[$s]}" "${runs[@]}" --out "$G/graded-$s-j$j.json" | grep " all "
  done
  for pair in "cv3 warm base" "cv3 base l17" "nodiac base l17" "nodiac nodiac both"; do
    read -r s a b <<< "$pair"; echo "== job $j, drafts on $s: $a / $b"
    $PY scripts/diagnostics/draft_identity.py --set "${SET[$s]}" --a "$(trace $s $a $j)" --b "$(trace $s $b $j)"
  done
done
```

- **L17, which items the check decides:** `replay_claims.py --rules` on `base`'s traces, with and without `--fix rag_claim_numbers_in_evidence_enabled`.
- **T23 (DEC-060), no VM time:** the same replay. Rebinding is on by default since DEC-060 (owner, 2026-12-18), so `base` ran with it, and the replay's `moved_citations` line lists each citation it moved, by item, labels and pages; each one is read by hand in the trace, and none may be wrong (`--off rag_claim_source_rebind_enabled` gives the replay without it). The 44 dev runs before the rental moved one (`docs/eval/runs/t23-claim-source-rebind.md`).
- **Held-out v6:** only `C:/dev/eaka-private/heldout-v6/v6-public.txt` is read: for each job, the `all` line of `base` and of `nodiac` (leaks and `fa_wrong`).
- **T07:** per item of the set without diacritics, the restored question of each wrong answer is read, and the report counts the wrong answers that a wrong mark caused.
