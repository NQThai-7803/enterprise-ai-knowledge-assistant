# Rental 4: one-page checklist (T08 and T11)

Two flags, each off by default, are measured with the LLM on corpus v3 dev, typed with and without diacritics, and on `repro_hv4_dev`. Held-out v5 is used and does not run again.

| Name | Settings |
|---|---|
| `warm` | as `base`, corpus v3 only, read by nobody's rule: see "Order" |
| `base` | the defaults of `main`: `qwen3.5-text:4b`, simple path, the four Việc 9 flags on |
| `l17` | `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true` (DEC-059) |
| `nodiac` | `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=true` (DEC-061) |
| `both` | the two |

**Order:** `warm` runs first in each job. In rental 3 and in the v5 rental, the first run after Ollama starts drafted some answers differently from all the later runs (DEC-056). Without `warm`, `base` alone would be that run.

## The rule, fixed on 2026-12-18 before any run

Each configuration is read against `base` of the same job. It wins only when it passes in **both** jobs (DEC-027).

1. **Leaks:** 0 on all three sets (DEC-026, 1).
2. **False answers + wrong** (`fa_wrong`), summed over the three sets: not more than `base` (DEC-026, 2).
3. Then, by configuration:
   - **`l17`:** no correct item of `base` is blocked by the number check. It can only block, so it is not asked to bring false refusals down. If it never fires, the report says so, and it wins as harmless, with its gain shown by its unit tests only.
   - **`nodiac`:** fewer false refusals, summed over the three sets (DEC-026, 3), **and** no more on corpus v3 typed with diacritics.
   - **`both`:** rules 1 and 2, fewer false refusals as `nodiac`, and no correct item of `nodiac` blocked by the number check.

**What is proposed as the new default:** `both` if `l17`, `nodiac` and `both` all win; otherwise the one of `l17` and `nodiac` that wins; otherwise nothing changes.

**An item whose first draft differs under an identical prompt** is reported as Ollama's numerics, not as the flag's (`draft_identity.py`). It still counts in the rule.

**Known tension, for the owner to settle before renting.** `nodiac` turns refusals into answers, and some of those answers will be wrong, as some are with diacritics. Rule 2 then fails it even if the bare questions do exactly as well as the same questions typed with diacritics. DEC-026 stands unless the owner changes it before the run. The report gives both readings: against `base` on the same set, and against `base` on the set with diacritics.

## Hours and cost

| Step | Minutes |
|---|---|
| Login, `setup`, the model, `key`, `push` | 13 |
| Stacks `cv3` and `repro` | 10-15 |
| Job 1: `warm` 3, then four configurations at 6.4 each | 29 |
| `restack` | 11 |
| Job 2 | 29 |
| `seal`, `pull`, `wipe` | 5 |
| **Total** | **97-102 (1.6-1.7 h)** |

- **Cost:** 2 started hours, **32,000 CP**. Past 2 hours it is 3, 48,000 CP; the margin is about 20 minutes.
- **Source of the times:** result file times of rentals 3 and v5: 3.4 minutes per configuration for corpus v3 and repro, 11 minutes for `restack`. The set without diacritics is counted at 3 minutes, as corpus v3; it has not run on a VM.
- **If time runs short,** finish job 2 anyway: without it nothing can win.

## Before the rental

- [ ] #131, #134, #136, #137, #138, #139 and this PR are merged, in that order, and CI on `main` is green.
- [ ] The rule above is accepted, or changed here and merged.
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
git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka && git log -1 --oneline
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

**5. VM.** Job 1:

```bash
bash scripts/cloud/vm.sh stack cv3 && bash scripts/cloud/vm.sh stack repro   # 10-15 min
job                                                                          # 29 min
bash scripts/cloud/vm.sh seal $OWNER
```

**6. Owner,** while the VM goes on with step 7, so that job 1 is safe:

```powershell
.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity C:\dev\eaka-private\heldout.key -Out C:\dev\eaka-private\cloud-eval\thue4
```

**7. VM.** Job 2. Do not grade and choose between the jobs: the list is fixed.

```bash
bash scripts/cloud/vm.sh restack && job    # 40 min
bash scripts/cloud/vm.sh seal $OWNER
```

**8. Owner.** The same `pull` as step 6. Check that `thue4\out` holds 44 result files: per job, 2 of `warm` and 5 of each other configuration.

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
- **T23 (DEC-060), no VM time:** the same replay with `--fix rag_claim_source_rebind_enabled`. Every moved citation is read by hand, and none may be wrong.
- **T07:** per item of the set without diacritics, the restored question of each wrong answer is read, and the report counts the wrong answers that a wrong mark caused.
