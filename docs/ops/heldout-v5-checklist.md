# Held-out v5 rental: one-page checklist

The reasons and the failure cases are in `docs/ops/heldout-v5.md`. The final configuration is DEC-055, and the run order is DEC-056.

**Fill in only these:**
- **The VM:** `<VM IP>` and `<VM port>` from EzyCloudX, and `<VM age1>` printed by `vm.sh key`.
- **The test team, in the lock:** their `age1…`, the workbook's sha256 and the item count.

**Already filled in:**
- The owner's public key: `age1ng7a4xcx3rln5c374m5plcdnxeyqe36kpjplf8r8964wjnj07fns2xyn8z`, the repository variable `HELDOUT_AGE_RECIPIENT`.
- The owner's key file: `C:\dev\eaka-private\heldout.key`.
- The SSH aliases: `eaka-gpu` and `eaka-gpu-root`.

Allow about 50-60 minutes. That is one started hour, or two (32,000 CP) past 60 minutes.

## Before the rental

- [ ] The test team has sent all three: the item count, the workbook's sha256 and their `age1…`.
- [ ] `main` holds the code to run, then `docs/eval/heldout-v5.lock` is committed on top of it.
  - Commit the lock only once all three have arrived. With any one missing, nothing is committed.
  - The VM runs the lock's own commit.
  - The lock holds no question.

```json
{
 "version": "heldout_v5",
 "file": "heldout_v5.xlsx (the test team's; never in the repository)",
 "sha256": "<the team's sha256>",
 "items": 0,
 "team_age_recipient": "<the team's age1…>",
 "configuration": "final=qwen3.5-text:4b,RAG_POLARITY_TOPIC_SENTENCES_ENABLED=true,RAG_QUESTION_PERSON_CUES_ENABLED=true,RAG_NUMBERS_QUESTION_PREMISE_ENABLED=true,RAG_GROUNDING_WORD_PAIRS_ENABLED=true",
 "decided_by": "DEC-055, DEC-056",
 "frozen_at": "<date>",
 "rule": "runs once (docs/ops/heldout-v5.md); a changed workbook needs a new sha256 and a new lock commit"
}
```

## The rental

**1. Owner, `~\.ssh\config`.** In both `eaka-gpu` (User `ezycloudx-admin`) and `eaka-gpu-root` (User `root`), set `HostName <VM IP>` and `Port <VM port>`.

**2. Owner, then the VM.** Run `ssh eaka-gpu`, then `sudo -i`, then:

```bash
install -d -m 700 /root/.ssh && cat /home/$SUDO_USER/.ssh/authorized_keys >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys
```

Then check from Windows: `ssh eaka-gpu-root true`.

**3. VM, as root.** First `tmux new -s v5`, on its own line. Everything from here on the VM runs in that one `tmux` shell, which keeps the variables. After a dropped connection, `tmux attach -t v5`.

```bash
git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka
git checkout "$(git log -1 --format=%H -- docs/eval/heldout-v5.lock)"
L=docs/eval/heldout-v5.lock; lock() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$L" "$1"; }
W=/dev/shm/eaka; M=qwen3.5-text:4b; FINAL=$(lock configuration); TEAM=$(lock team_age_recipient)
OWNER=age1ng7a4xcx3rln5c374m5plcdnxeyqe36kpjplf8r8964wjnj07fns2xyn8z
echo "$FINAL | $TEAM | $(lock sha256) | $(lock items)"   # compare with the team's message
bash scripts/cloud/vm.sh setup             # 5 min
bash scripts/cloud/vm.sh models $M         # 3-5 min
bash scripts/cloud/vm.sh key               # prints <VM age1>
```

**4. Owner, PowerShell in `C:\dev\eaka`.**
- Run `.\scripts\cloud\cloud-eval.ps1 push -Vm eaka-gpu-root -Recipient <VM age1>`.
- Send `<VM age1>` to the test team.
- Save their `heldout_v5.xlsx.age` as `C:\dev\eaka-private\heldout-v5\heldout_v5.xlsx.age`.

**5. VM.** The dev runs, before held-out:

```bash
bash scripts/cloud/vm.sh stack cv3 && bash scripts/cloud/vm.sh stack repro   # 10-15 min
bash scripts/cloud/vm.sh batch 1 "$FINAL" base=$M "final2=${FINAL#*=}"       # about 10 min; final first, with a cold cache (DEC-056)
bash scripts/cloud/vm.sh seal $OWNER
```

**6. Owner.**

```powershell
.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity C:\dev\eaka-private\heldout.key -Out C:\dev\eaka-private\cloud-eval\heldout-v5-dev
```

**7. VM.** `out/` must hold nothing but held-out:

```bash
mv $W/out $W/dev-out && rm $W/results.tar.gz.age
```

**8. Owner.**

```powershell
Push-Location C:\dev\eaka-private\heldout-v5; scp heldout_v5.xlsx.age eaka-gpu-root:/dev/shm/eaka/; Pop-Location
```

**9. VM.** Held-out v5, once:

```bash
bash scripts/cloud/vm.sh heldout $W/heldout_v5.xlsx.age $(lock sha256) $(lock items) $TEAM "$FINAL"
bash scripts/cloud/vm.sh seal $TEAM
```

An INFRA_ERROR stops it. Fix the stack, then run the same `heldout` line again: it asks only what is unanswered.

**10. Owner.** Hand `results.tar.gz.age` to the test team unopened.

```powershell
Push-Location C:\dev\eaka-private\heldout-v5
scp eaka-gpu-root:/dev/shm/eaka/heldout-public.txt .
scp eaka-gpu-root:/dev/shm/eaka/results.tar.gz.age .
Pop-Location
```

**11. VM.** Run `bash scripts/cloud/vm.sh wipe`, then note the last `== … h since setup` line.

**12. Owner, PowerShell.** Remove the key that step 2 gave root:

```powershell
$k = (Get-Content ~\.ssh\id_ed25519.pub).Split(' ')[1]; ssh eaka-gpu "sudo sed -i '\|$k|d' /root/.ssh/authorized_keys"
```

**13. EzyCloudX.** Delete the VM and its disk, with no snapshot left, and check that billing has ended. The full list is the deletion checklist in `docs/ops/cloud-eval.md`.

## After the rental (Git Bash, `C:\dev\eaka`)

Grade the dev runs, then compare the drafts (DEC-056).
- If `final2` matches `final`, the split follows the settings.
- If `final2` matches `base` and not `final`, it follows the place.

DEC-056 says which dev run held-out v5 is read against in each case.

```bash
PY=.venv312/Scripts/python.exe; P=C:/dev/eaka-private; D=$P/cloud-eval/heldout-v5-dev/out
cv3=(); repro=()
for c in final base final2; do
  cv3+=("$c=$D/cv3-${c}_j1_r1-2026-12-15.json,$D/cv3-${c}_j1_r1-2027-01-15.json")
  repro+=("$c=$D/repro-${c}_j1_r1-2026-12-15.json")
done
$PY scripts/eval/corpus_v3_dev.py grade $P/corpus-v3-dev/corpus_v3_dev.yaml "${cv3[@]}" --out $P/cloud-eval/heldout-v5-dev/graded-cv3.json
$PY scripts/eval/corpus_v3_dev.py grade tests/acceptance/repro_hv4_dev_v1.yaml "${repro[@]}" --out $P/cloud-eval/heldout-v5-dev/graded-repro.json
t() { echo "$D/trace/simple_trace-cv3-$1_j1_r1-2026-12-15.jsonl,$D/trace/simple_trace-cv3-$1_j1_r1-2027-01-15.jsonl"; }
$PY scripts/diagnostics/draft_identity.py --set $P/corpus-v3-dev/corpus_v3_dev.yaml --a "$(t final)" --b "$(t final2)"
$PY scripts/diagnostics/draft_identity.py --set $P/corpus-v3-dev/corpus_v3_dev.yaml --a "$(t final2)" --b "$(t base)"
```

Wait for the test team's reading (`docs/ops/heldout-v5.md`, step 12): per item ID, the automatic category, the category after reading and the reason. Then write the report as "The report" there describes, with two columns, automatic and after reading. It contains counts, hardware and item IDs only.
