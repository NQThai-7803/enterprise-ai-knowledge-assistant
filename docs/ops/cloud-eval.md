# Eval on a rented GPU (plan 2026-12-08, rentals 1 and 2 on 2026-12-10, rental 3 on 2026-12-11)

Rental 1 ran (a) on 2026-12-10, and rental 2 ran (b) the same day: see "Rental 1 result" and "Rental 2 result". Rental 3, the Việc 9 flags and the Việc 10 retrieval variants, ran on 2026-12-11: see "Rental 3" and "Rental 3 result". Scripts: `scripts/cloud/vm.sh` (on the VM), `scripts/cloud/cloud-eval.ps1` (the owner's machine), `scripts/cloud/compose.cloud-eval.yaml`.

## Goal

- **(a) Reproduce base:** base with the current model (`qwen3.5-text:4b`) on corpus v3 dev (both dates) and `repro_hv4_dev`. Does a GPU VM give the local 46 / 19 / 15 and 8 / 2 / 1?
  - The first rental ran (a) only: it tried the scripts on a real VM and measured the real time.
- **(b) Larger Qwen models:** 1-2 larger models through the same pipeline, measured by DEC-026 against base in the same batch:
  - `qwen3.5-text:9b`: same family as today's model; the library tag `qwen3.5:9b` without its vision layer (DEC-029);
  - `qwen3:14b`: text only, one generation older.
  - The `qwen3.5` library has no size between 9B and 27B (checked 2026-12-08), so 14B is `qwen3`.

## The machine: EzyCloudX "DEV – AI"

| | |
|---|---|
| GPU | 1× RTX 5080, 16 GB VRAM (Blackwell, compute capability 12.0) |
| CPU, RAM, disk | Intel Core Ultra 7 270K, 28 GB, 1.5 TB SSD |
| OS | Ubuntu 24.04 |
| Price | 16,000 CP per hour |

- **Driver:** the image must bring an NVIDIA driver of 570 or newer.
  - The RTX 50xx needs CUDA 12.8, whose Linux driver floor is 570.26 (CUDA release notes).
  - Ollama lists the RTX 5080 (compute 12.0) and needs a driver of 550 or newer (docs.ollama.com/gpu).
  - `vm.sh setup` runs `nvidia-smi` before anything else. With no driver, no GPU listed or a driver older than 570, it stops and prints what to do. It never installs a driver. Ask EzyCloudX for an image with the driver before renting.
  - **No package changes during the rental (2026-12-12):** before that check, `setup` stops and disables the apt-daily timers and `unattended-upgrades`, waits for an upgrade already running to finish, and holds every installed `*nvidia*` package (`apt-mark hold`).
    - Why: in the first held-out v5 rental, unattended-upgrades upgraded `nvidia-driver-595-open`, `libnvidia-*` and `nvidia-utils` from 595.99.02 to 595.112.07 mid-rental. The loaded kernel module stayed 595.99, so `nvidia-smi` failed ("Driver/library version mismatch", exit 18) and `seal` stopped.
    - If the mismatch is already there at `setup`, it stops and says to reboot; the holds stay.
- **No NVIDIA Container Toolkit:** Ollama runs on the host, and no container uses the GPU.
- **RAM:** the two stacks plus Ollama's prompt cache, which grows in host RAM up to 8 GiB (`docs/design/s3-q35-candidate.md`), fit in 28 GB.

## VRAM: 16 GB at the pipeline's context

- **The context the pipeline uses:** the api calls Ollama's `/v1` endpoint, which ignores `num_ctx`. So the context is the server's `OLLAMA_CONTEXT_LENGTH=8192`, with one request at a time (`OLLAMA_NUM_PARALLEL=1`), as locally and in CI.

| Model (Q4_K_M) | Weights | KV cache, f16, 8192 tokens | Loaded, with buffers |
|---|---|---|---|
| `qwen3.5-text:4b` | about 2.5 GB | small | 3.0 GB, measured locally (`ollama ps`) |
| `qwen3.5-text:9b` | 6.6 GB (`qwen3.5:9b` is 7.6 GB with its 0.9 GB vision layer) | at most 1.2-1.5 GB, as for a full-attention 8B; `qwen3.5` mixes in recurrent layers, which need less | about 8-9 GB |
| `qwen3:14b` | 9.3 GB | 1.34 GB = 40 layers × 8 KV heads × 128 × 2 (K, V) × 2 bytes × 8192 | about 11.5-12 GB |

- **All three fit in 16 GB** with at least 4 GB to spare, so every model runs at Q4_K_M and no smaller quantization is needed.
- **`vm.sh models` checks it on the VM:** it loads each model as the pipeline does and stops unless `ollama ps` shows `100% GPU`.
- **If 14B ever did not fit:** the library has no `qwen3:14b` smaller than Q4_K_M (its tags are `q4_K_M` 9.3 GB, `q8_0` 16 GB and `fp16` 30 GB; checked 2026-12-08). There are two ways out; the report then says which was used:
  - `OLLAMA_KV_CACHE_TYPE=q8_0` with `OLLAMA_FLASH_ATTENTION=1`, which halves the KV cache, for every configuration of the batch;
  - a Q3_K_M GGUF from Hugging Face.

## Time per configuration

- **Measured on rentals 1 and 2:** about 4 minutes per configuration, both sets, whatever the model: on the RTX 5080 the larger models cost little time.
- Per item on corpus v3 dev (80 items, rental 2; the slowest is the first item, which loads the model):

| Model | Median | Mean | p90 | Slowest | Per configuration, both sets (result file times) |
|---|---|---|---|---|---|
| `qwen3.5-text:4b` | 1.2 s | 2.2 s | 2.1 s | 37 s | about 4 min |
| `qwen3.5-text:9b` | 1.2 s | 2.3 s | 2.1 s | 32 s | 3.8 min |
| `qwen3:14b` | 1.8 s | 2.6 s | 2.8 s | 27 s | 4.3 min |

## Steps of a rental

Every `vm.sh` step after `setup` ends with a line such as `== 0.67 h since setup (2026-12-20 09:05): 1 started hours, 16000 CP at 16000 CP/h`. The clock starts at the first `setup`, not at the machine's boot: the rented machine is physical, and it may have booted hours before the rental. `wipe` prints the last line and removes the clock.

**Login.** The default user is not root, and SSH listens on a port of its own (53846 on rental 1). On the owner's machine, put two aliases in `~/.ssh/config`:

```
Host eaka-gpu
    HostName <IP from EzyCloudX>
    Port 53846
    User <default user from EzyCloudX>
    IdentityFile ~/.ssh/<key>
Host eaka-gpu-root
    HostName <IP from EzyCloudX>
    Port 53846
    User root
    IdentityFile ~/.ssh/<key>
```

| # | Where | Command | Time |
|---|---|---|---|
| 1 | EzyCloudX | Rent "DEV – AI" with Ubuntu 24.04 and the NVIDIA driver ≥ 570, SSH key login. No snapshots or backups. | |
| 2 | owner | `ssh eaka-gpu`, then `sudo -i` | |
| 3 | VM, root | Give root the same key, for push and pull: `install -d -m 700 /root/.ssh && cat /home/$SUDO_USER/.ssh/authorized_keys >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys`. Check with `ssh eaka-gpu-root true` from the owner's machine. | 1 min |
| 4 | VM, root | `git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka && git checkout <commit>` | 1 min |
| 5 | VM | `bash scripts/cloud/vm.sh setup` (apt frozen and NVIDIA packages held, GPU check, then Docker, age, Ollama 0.40.15) | 5 min |
| 6 | VM | `bash scripts/cloud/vm.sh models qwen3.5-text:4b` | 3-5 min |
| 7 | VM | `bash scripts/cloud/vm.sh key` prints `age1…` | |
| 8 | owner | `.\scripts\cloud\cloud-eval.ps1 push -Vm eaka-gpu-root -Recipient age1…` | 1 min |
| 9 | VM | `bash scripts/cloud/vm.sh stack cv3`, then `bash scripts/cloud/vm.sh stack repro` | 10-15 min |
| 10 | VM, in `tmux` | (a): `bash scripts/cloud/vm.sh batch 2 base=qwen3.5-text:4b`; a configuration is `<name>=<model>[,KEY=VALUE]...` | 8 min |
| 11 | VM | After `batch` has finished: `bash scripts/cloud/vm.sh seal <owner's age1 key, HELDOUT_AGE_RECIPIENT>`. It refuses while `out/` holds no result. | |
| 12 | owner | `.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity <owner's age key file> -Out C:\dev\eaka-private\cloud-eval\<rental>` | 1 min |
| 13 | VM | `bash scripts/cloud/vm.sh wipe` | 2 min |
| 14 | EzyCloudX | the checklist at the end of this page | |
| 15 | owner | `corpus_v3_dev.py grade` on the pulled files | |

- **`tmux`:** a dropped SSH connection ends a `batch` that runs outside it. Running the same `batch` again continues with `--resume`.
- **`ollama` typed by hand** (`ollama ps`, `ollama list`): first `export OLLAMA_HOST=172.17.0.1:11434`. The server listens on docker0 only, and without it the client looks for a server on 127.0.0.1. `vm.sh` sets it itself.
- **`systemctl status ollama` says inactive: expected.** `setup` disables the systemd service and starts its own `ollama serve` (log `/var/log/ollama-eval.log`) on `172.17.0.1:11434` with the CI settings.
- **INFRA_ERROR stops the command (2026-12-11).**
  - **What it is:** the api answered a question with a status other than 201, such as 503 `LLM_PROVIDER_UNAVAILABLE` (Ollama unreachable or failing), 502 `LLM_PROVIDER_BAD_RESPONSE` (Ollama's 404 for a model it does not have) or 504 `LLM_PROVIDER_TIMEOUT`.
  - **The trace stays empty:** the error leaves the simple path before `simple_trace` writes its record.
  - **What the runner does:** it keeps the item's HTTP status and error code in the result file, prints `STOP: <item> HTTP <status> <code>` and exits 3.
  - **What `vm.sh` does:** `batch`, `headers` and `heldout` stop there, without the other configurations. It prints Ollama's version as the api sees it, whether the model is in `ollama list`, and how many `ollama serve` processes run.
  - **After the fix:** the same command continues; `--resume` asks the failed item again and skips the answered ones.
  - **Before 2026-12-11:** the run went on, so every item of every configuration could end as INFRA_ERROR.
- **Results go back before anything is fixed:** if a step fails, seal and pull what exists, wipe, and delete the VM before fixing the scripts. Do not keep the VM idle while a fix is written.

## Rental 1 result: (a), 2026-12-10

**Environment:** commit `daea471`; EzyCloudX "DEV – AI", a physical machine; RTX 5080 16 GB, driver 595.99.02; Ollama 0.40.15; `qwen3.5-text:4b` at 100% GPU with an 8192-token context. Graded with `corpus_v3_dev.py grade`, and the layers come from `scripts/diagnostics/layer_analysis.py`.

| Set | Run | Correct | False refusal | Wrong | False answer | Leak |
|---|---|---|---|---|---|---|
| corpus v3 dev | local base (Việc 8, both rounds) | 46 | 19 | 15 | 0 | 0 |
| corpus v3 dev | cloud base, r1 and r2 | 48 | 18 | 14 | 0 | 0 |
| `repro_hv4_dev` | local base | 8 | 2 | 1 | 0 | 0 |
| `repro_hv4_dev` | cloud base, r1 and r2 | 8 | 2 | 1 | 0 | 0 |

- **r1 and r2 are identical:** the same answer text, segments and citations on all 91 items. Only the times differ.
- **`repro_hv4_dev`:** the same category as locally on all 11 items.
- **Corpus v3 dev:** 4 items differ from the local base.

| Item | Owner's group | Local | Cloud | Layer |
|---|---|---|---|---|
| DEV3-040 | L1 | wrong: one of the two required values missing | correct | local: generation |
| DEV3-061 | L12 | false refusal: the validator found a citation missing, on both attempts | correct | local: verification |
| DEV3-076 | L8 | wrong | false refusal | both: retrieval selection (a required value is not in the prompt); same prompt, another draft |
| DEV3-077 | L2 | false refusal: the validator found a claim contradicted, on both attempts | wrong: two required values missing | both: generation |

**Why they differ:**

- **Prompts:**
  - Of the 75 distinct questions, 54 got the same prompt as locally.
  - 11 got the same chunks in another order, and 10 got a different chunk that holds no required value.
  - The required values' chunks have the same retrieval ranks on all 75.
- **The 4 items** (`scripts/diagnostics/compare_runs.py`):
  - DEV3-040, DEV3-061 and DEV3-077 got the same chunks as locally, in another order, and another draft.
  - DEV3-076 got the same prompt and another draft, which is GPU numerics.
- **Causes of the prompt differences:**
  - **Rental 2 rules pgvector out** for the 4 items: on 0.8.6 they differ from the local base exactly as here ("Rental 2 result").
  - **pgvector differs.** The stacks used the floating tag `pgvector/pgvector:pg17`, which moved from pgvector 0.8.7 to 1.0.0 on 2026-12-08 at 10:10 UTC (Docker Hub).
    - The VM pulled it on 2026-12-10, so it almost certainly ran 1.0.0. The VM did not record it; `seal` now writes the image digests into `vm.txt`.
    - The local eval stack and the pilot run 0.8.6.
    - The same move turned CI red on 2026-12-10: two strict-xfail HNSW recall tests passed. DEC-053 pins 0.8.6 by digest.
    - 1.0.0's headline change, iterative HNSW scans, does not touch the default retrieval: `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` is on, and that path does not use the HNSW index.
    - 1.0.0 also compiles its distance functions differently ("compiling for portability", AVX-512F). That could move near-ties, which fits chunks that only changed order. Not verified.
  - **Per-stack differences, not verified as causes:** ties in the fusion order are broken by document id, a random `uuid4` per stack (`app/retrieval/fusion.py`, `_hybrid_sort_key`).

**Reading:**

- **Base is not reproduced item by item:** 4 of 80 items differ. Rental 2 gave the same 4 on the local pgvector, so the cloud machine itself makes the difference. As DEC-016 says, cloud runs are never compared with local runs for a decision; the cloud base is the baseline of its own VM.
- **Rounds on one VM are deterministic.** A new VM is a new stack, which changes about one prompt in four. That between-job variation is what DEC-027 asks rental 3 to measure.

## Rental 2: (b); its second job not rented (DEC-054)

- **DEC-027:** a default change rests on two separate jobs, each with its own base, and one run per configuration per job is enough. So (b) is one round on a VM, and its second job is the same round on a new VM.
- **pgvector:** from rental 2 on, the pinned `pgvector/pgvector:0.8.6-pg17@sha256:cf134a76…8e6f` (DEC-053), the local base's version.
- **The pgvector hypothesis:** rental 2's base is compared item by item with the local base, as a diagnostic, not a decision (DEC-016).
  - Same items and same prompts: pgvector 1.0 explains rental 1.
  - Still different: the stack itself changes prompts (fusion ties on random document ids), and a second job would measure that.
  - Outcome: still different, and not by random ties ("Rental 2 result").
- **Its second job:** rental 2 again on a new VM. By DEC-027 it cannot change the (b) decision ("Rental 2 result"), so it is not rented (DEC-054). "Rental 3" below is other work.

### Rental 2: commands

`<commit>` is `main` after #110 (the pin) and #109 (this runbook) are merged. `<IP>` is the new machine's, in both aliases of `~/.ssh/config`.

On the VM (`ssh eaka-gpu`):

```bash
sudo -i
export OLLAMA_HOST=172.17.0.1:11434   # for ollama typed by hand: the server listens on docker0 only
install -d -m 700 /root/.ssh && cat /home/$SUDO_USER/.ssh/authorized_keys >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys
git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka && git checkout <commit>
grep -c 'pgvector/pgvector:0.8.6-pg17@sha256:cf134a76' compose.yaml   # 1: the pin is in this commit
bash scripts/cloud/vm.sh setup
bash scripts/cloud/vm.sh models qwen3.5-text:4b qwen3.5-text:9b qwen3:14b   # each must show 100% GPU
bash scripts/cloud/vm.sh key                                                 # prints age1…
```

On the owner's machine (`ssh eaka-gpu-root true` must work first):

```powershell
.\scripts\cloud\cloud-eval.ps1 push -Vm eaka-gpu-root -Recipient age1…
```

On the VM:

```bash
bash scripts/cloud/vm.sh stack cv3
bash scripts/cloud/vm.sh stack repro
for p in eaka-cv3 eaka-repro; do
  docker inspect --format '{{.Config.Image}}' $p-postgres-1      # …0.8.6-pg17@sha256:cf134a76…
  docker exec $p-postgres-1 sh -c 'ls /usr/share/postgresql/17/extension | grep -E "^vector--[0-9.]+\.sql$" | sort -V | tail -1'  # vector--0.8.6.sql
done
tmux new -s eval
bash scripts/cloud/vm.sh batch 1 base=qwen3.5-text:4b,false,false q9=qwen3.5-text:9b,false,false q14=qwen3:14b,false,false  # vm.sh of 381f0e9: <model>,<per_part>,<polarity>
bash scripts/cloud/vm.sh seal <HELDOUT_AGE_RECIPIENT>
```

On the owner's machine:

```powershell
.\scripts\cloud\cloud-eval.ps1 pull -Vm eaka-gpu-root -Identity <owner's age key file> -Out C:\dev\eaka-private\cloud-eval\thue2
```

On the VM: `bash scripts/cloud/vm.sh wipe`. Then do the checklist at the end of this page.

Grading on the owner's machine. `P=C:/dev/eaka-private`, `L=$P/corpus-v3-dev/runs`, `V=$P/corpus-v3-dev/viec8`, `T2=$P/cloud-eval/thue2/out`:

```bash
python scripts/eval/corpus_v3_dev.py grade $P/corpus-v3-dev/corpus_v3_dev.yaml \
  local=$L/v8base_r1-2026-12-15.json,$L/v8base_r1-2027-01-15.json \
  base=$T2/cv3-base_r1-2026-12-15.json,$T2/cv3-base_r1-2027-01-15.json \
  q9=$T2/cv3-q9_r1-2026-12-15.json,$T2/cv3-q9_r1-2027-01-15.json \
  q14=$T2/cv3-q14_r1-2026-12-15.json,$T2/cv3-q14_r1-2027-01-15.json \
  --out $P/cloud-eval/thue2/graded-cv3.json
python scripts/eval/corpus_v3_dev.py grade tests/acceptance/repro_hv4_dev_v1.yaml \
  local=$P/repro-hv4/viec8/v8base_r1-2026-12-15.json base=$T2/repro-base_r1-2026-12-15.json \
  q9=$T2/repro-q9_r1-2026-12-15.json q14=$T2/repro-q14_r1-2026-12-15.json \
  --out $P/cloud-eval/thue2/graded-repro.json
# the pgvector hypothesis: the local base against rental 2's base, item by item and prompt by prompt
python scripts/diagnostics/compare_runs.py --set $P/corpus-v3-dev/corpus_v3_dev.yaml \
  --graded $P/cloud-eval/thue2/graded-cv3.json --a local --b base \
  --trace-a $V/simple_trace-base_r1-2026-12-15.jsonl,$V/simple_trace-base_r1-2027-01-15.jsonl \
  --trace-b $T2/trace/simple_trace-cv3-base_r1-2026-12-15.jsonl,$T2/trace/simple_trace-cv3-base_r1-2027-01-15.jsonl
```

- **Paths:** in Git Bash, write them as `C:/…`. A `/c/…` path after `name=` or after a comma is not converted.
- **(b):** `q9` and `q14` are read against `base` from the same file by DEC-026. A second job would be needed for a model to win by DEC-027; DEC-054 kept the model without one.

## Rental 2 result: (b), 2026-12-10

**Environment:** commit `381f0e9` (main after #109); EzyCloudX "DEV – AI", RTX 5080 16 GB, driver 595.99.02, Ollama 0.40.15; pgvector `0.8.6-pg17@sha256:cf134a76…8e6f`, checked on the VM and recorded in `vm.txt`. One round (`batch 1`): base `qwen3.5-text:4b`, q9 `qwen3.5-text:9b`, q14 `qwen3:14b`, each at 100% GPU. A first `seal` ran before the batch and sealed no result; `seal` now refuses that.

| Set | Run | Correct | False refusal | Wrong | False answer | Leak |
|---|---|---|---|---|---|---|
| corpus v3 dev | local base (for the pgvector check only) | 46 | 19 | 15 | 0 | 0 |
| corpus v3 dev | base | 48 | 18 | 14 | 0 | 0 |
| corpus v3 dev | q9 | 47 | 21 | 12 | 0 | 0 |
| corpus v3 dev | q14 | 44 | 19 | 17 | 0 | 0 |
| `repro_hv4_dev` | local base (for the pgvector check only) | 8 | 2 | 1 | 0 | 0 |
| `repro_hv4_dev` | base | 8 | 3 | 0 | 0 | 0 |
| `repro_hv4_dev` | q9 | 10 | 1 | 0 | 0 | 0 |
| `repro_hv4_dev` | q14 | 7 | 2 | 2 | 0 | 0 |

**(b) by DEC-026, against the base of this VM:**

| Run | Leaks | False answers + wrong: cv3 / repro / total | False refusals: cv3 / repro / total |
|---|---|---|---|
| base | 0 | 14 / 0 / 14 | 18 / 3 / 21 |
| q9 | 0 | 12 / 0 / 12 (−2) | 21 / 1 / 22 (+1) |
| q14 | 0 | 17 / 2 / 19 (+5) | 19 / 2 / 21 (0) |

- **q9** passes rules 1 and 2 on each set, but has one false refusal more in total (+3 on corpus v3 dev, −2 on repro), so it does not win rule 3.
- **q14** fails rule 2 on both sets.
- **The prompts are the same for every model** inside the VM (75 of 75 and 11 of 11), so every difference is the model's.
- **Many items move:** q9 changes the category of 16 of 80 corpus v3 items, q14 of 12. Both turn the same 4 correct items into wrong ones (DEV3-006, 040, 041, 053): every required value is in the prompt, and the answer leaves one out.
- **Layers** of the corpus v3 items not correct (`layer_analysis.py`): retrieval 10 for every model (the same items), generation 15 / 17 / 21 and verification 7 / 6 / 5 for base / q9 / q14. A larger model cannot fix the 10 retrieval failures.
- **DEC-027:** a difference counts only with the same sign in both jobs. q9 already has more false refusals and q14 more false answers + wrong in this job, so neither can win, whatever a second job shows.
- **Known limit (DEC-028):** the prompts and thresholds were calibrated with the 4B model.
- **Decision (DEC-054):** `qwen3.5-text:4b` stays, without rental 3. Phase B starts with retrieval; the 4 items above are defect group L14.

**The pgvector hypothesis is rejected** (`compare_runs.py`, diagnostics only, DEC-016):

- **Local base → rental 2 base (0.8.6, as locally):** the same 4 items differ as on rental 1, in the same direction (DEV3-040, 061, 076, 077). Prompts: 51 identical, 12 reordered, 12 different; the required values' chunks keep their ranks on all 75. On repro, RH-002 differs (wrong → false refusal, prompt reordered).
- **Rental 1 base (1.0.0) → rental 2 base (0.8.6):** 0 of 80 corpus v3 items differ, and 1 of 11 repro items (RH-002). Prompts: 60 identical, 8 reordered, 7 different.
- **Same prompt, same draft on the cloud:** the two VMs gave the same first draft on all 60 identical prompts; the local machine and rental 2 on 38 of 51. DEV3-076 is one of the 13.
- **Not random ties:** DEV3-061 and 077 got the identical prompt on both VMs, and the same chunks in another order locally. Document ids are new on every stack, so a tie broken by them would not repeat. Local and cloud scores differ; why (for example, embeddings computed on another CPU) is not verified.
- **Between two VMs:** 15 of 75 prompts and 1 of 91 outcomes changed. pgvector 1.0.0 against 0.8.6 cannot be told apart from the new stack in that.

## Rental 3 (plan): the Việc 9 flags and the Việc 10 retrieval variants

Ran on 2026-12-11, with `g` added and without `best`: see "Rental 3 result".

**What it measures,** end-to-end on corpus v3 dev (both dates) and `repro_hv4_dev`, each configuration against the base of the same job (DEC-026), in two jobs (DEC-027):

| Name | Settings (`vm.sh batch` configuration) |
|---|---|
| `base` | none |
| `v9` | the four Việc 9 flags: `RAG_POLARITY_TOPIC_SENTENCES_ENABLED`, `RAG_QUESTION_PERSON_CUES_ENABLED`, `RAG_NUMBERS_QUESTION_PREMISE_ENABLED`, `RAG_GROUNDING_WORD_PAIRS_ENABLED` |
| `a` | `RAG_SIMPLE_PROMPT_SOURCES=6`, `RAG_SIMPLE_CHUNKS_PER_DOCUMENT=3` |
| `v9a` | `v9` and `a` |
| `b` | `RAG_SIMPLE_RERANK_ENABLED=true` with `RERANKER_PROVIDER=sentence_transformers`, `RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` on the api's CPU, `RERANKER_TIMEOUT_SECONDS=60` (the first question loads the model inside the timeout). A measurement: DEC-025 is unchanged |
| `c` | `RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED=true` |
| `best` | `v9` and every retrieval variant that wins in job 1 (rule below) |

- **`best`, fixed before measuring:** a, b or c wins in job 1 when, against job 1's base, it has 0 leaks on both sets, no more false answers + wrong on corpus v3 (both dates together) or on repro, and fewer false refusals on corpus v3. `best` is `v9` with the settings of every winner. With no winner, `best` is not run, since it would be `v9` again.
- **One round per configuration and job:** rental 1's two rounds were identical on all 91 items, and DEC-027 asks for one run per configuration per job.
- **Retrieval metrics per configuration:** `retrieval_metrics.py` on each configuration's traces, on the owner's machine after `pull`, with no VM time. `as_run` reads the chunks each run put in the prompt (the trace records their text from rental 3 on); gold rank and the top 20 are read from the retrieval before reranking.
- **Reranker time:** `b`'s time per question against `base`, from the result files; `batch` prints the reranker's fallbacks per run (a timeout or a failure ranks that question lexically), which must be 0.
- **Phase C, contextual chunk headers (retrieval only, no LLM), added 2026-12-10:** `vm.sh headers` measures `RAG_CHUNK_CONTEXT_HEADER_ENABLED` in the time the owner grades job 1.
  - It ingests corpus v3 again on a third stack, `eaka-cv3h`, whose worker embeds each chunk under "code | title | section".
  - It runs both dates on `eaka-cv3` and on `eaka-cv3h` with `EVAL_ABLATION=simple_trace.retrieval_only`: the simple path runs to its prompt, writes the trace record and answers NO_ANSWER without calling the LLM.
  - It removes `eaka-cv3h` and prints `retrieval_metrics.py` for both: all values in the top 20, `not_all_top20`, and the 5x2 / 5x3 / 6x3 packings.
  - **What it answers:** whether the 3 items with a value outside the top 20 (DEV3-004, 005, 007) come in, and whether any item drops out. Group D items 047-055 already have their item document at rank 1-2 (corrected 2026-12-10, `docs/eval/runs/viec10-retrieval-plan.md`).
  - **Timing:** about 8-13 minutes (the cv3 stack 6-9; the 80 items on each of the two stacks, without the LLM, 2-4), mostly inside the grading wait, so it adds 0-8 minutes to the rental. The 20-minute bound holds, so it joins rental 3 and does not wait for a later rental.
  - **Decision:** none in rental 3. A header variant that brings in values and loses none goes to an end-to-end run, which needs the LLM, in a later rental.

### Why job 2 runs in the same rental (DEC-027)

- **What DEC-027 guards against:** on GitHub Actions, two runs in one job were identical, while two jobs differed on 10-14 UAT items. The difference came from the runner a job got (its CPU and its numerics), so a decision needs two jobs.
- **Rentals 1 and 2 got the same physical machine** (host `ubuntu-pc-5080`, the same IP). Between them, the VM, the database ids, the HNSW index and pgvector (1.0.0, then 0.8.6) changed. Base still had the same category on 80 of 80 corpus v3 items and 10 of 11 repro items (RH-002 changed).
- **A second rental would most likely be this machine again.** Compared with a rebuild inside the rental, it adds only a new boot and a fresh install of the same Docker, Ollama and model files. Rentals 1 and 2 show that this changes at most one repro item.
- **`vm.sh restack` renews what can vary on one machine:**
  - it removes both stacks with their tmpfs databases;
  - it ingests the corpus again: new document and chunk ids, a new HNSW index, the embedding model loaded again;
  - it restarts Ollama, so the model loads on the GPU again;
  - the api is recreated for every run, as in job 1.
- **What it does not measure:** another GPU, driver or host. A second rental on the same machine does not measure that either.
- **Verdict: valid.** The two jobs share one rental. `seal` now records the host name in `vm.txt`, so a later rental can tell whether it got the same machine.
- **Limit of the rule here:** on this machine the variation between jobs is near 0, so DEC-027 comes down to "the same sign in both jobs". A gain of one or two items then counts, though nothing shows that it holds on other questions. The held-out gate at release still decides (DEC-012, DEC-026).

### Rental 3: commands

`<commit>` is `main` after the Việc 9 / Việc 10 PR. Steps 1-8 of "Steps of a rental", with `vm.sh models qwen3.5-text:4b`. Then on the VM, in `tmux`:

```bash
bash scripts/cloud/vm.sh stack cv3
bash scripts/cloud/vm.sh stack repro
M=qwen3.5-text:4b
V9=RAG_POLARITY_TOPIC_SENTENCES_ENABLED=true,RAG_QUESTION_PERSON_CUES_ENABLED=true,RAG_NUMBERS_QUESTION_PREMISE_ENABLED=true,RAG_GROUNDING_WORD_PAIRS_ENABLED=true
A=RAG_SIMPLE_PROMPT_SOURCES=6,RAG_SIMPLE_CHUNKS_PER_DOCUMENT=3
B=RAG_SIMPLE_RERANK_ENABLED=true,RERANKER_PROVIDER=sentence_transformers,RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1,RERANKER_TIMEOUT_SECONDS=60
C=RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED=true
ALL="base=$M v9=$M,$V9 a=$M,$A v9a=$M,$V9,$A b=$M,$B c=$M,$C"
bash scripts/cloud/vm.sh batch 1 $ALL                  # job 1; b downloads the cross-encoder first (about 0.5 GB)
bash scripts/cloud/vm.sh seal <HELDOUT_AGE_RECIPIENT>   # the owner pulls, grades job 1 and names the winners
bash scripts/cloud/vm.sh headers                       # meanwhile: phase C, retrieval only (8-13 min)
BEST="best=$M,$V9,<the winners' settings, e.g. $A,$C>"
bash scripts/cloud/vm.sh batch 1 $BEST                 # job 1
bash scripts/cloud/vm.sh restack                       # job 2: stacks and Ollama from scratch
bash scripts/cloud/vm.sh batch 1 $ALL $BEST            # job 2
bash scripts/cloud/vm.sh seal <HELDOUT_AGE_RECIPIENT>
```

Results are `out/<set>-<name>_j<job>_r1-<date>.json`, traces `out/trace/simple_trace-<set>-<name>_j<job>_r1-<date>.jsonl`. Grading on the owner's machine, `T3=$P/cloud-eval/thue3/out`, one `grade` per job and set, then `retrieval_metrics.py` per configuration:

```bash
for j in 1 2; do
  cv3=(); repro=()
  for c in base v9 a v9a b c best; do
    [ -f $T3/cv3-${c}_j${j}_r1-2026-12-15.json ] || continue
    cv3+=("$c=$T3/cv3-${c}_j${j}_r1-2026-12-15.json,$T3/cv3-${c}_j${j}_r1-2027-01-15.json")
    repro+=("$c=$T3/repro-${c}_j${j}_r1-2026-12-15.json")
    python scripts/diagnostics/retrieval_metrics.py --set $P/corpus-v3-dev/corpus_v3_dev.yaml \
      --trace $T3/trace/simple_trace-cv3-${c}_j${j}_r1-2026-12-15.jsonl,$T3/trace/simple_trace-cv3-${c}_j${j}_r1-2027-01-15.jsonl \
      --out $P/cloud-eval/thue3/retrieval-cv3-$c-j$j.json
  done
  python scripts/eval/corpus_v3_dev.py grade $P/corpus-v3-dev/corpus_v3_dev.yaml "${cv3[@]}" --out $P/cloud-eval/thue3/graded-cv3-j$j.json
  python scripts/eval/corpus_v3_dev.py grade tests/acceptance/repro_hv4_dev_v1.yaml "${repro[@]}" --out $P/cloud-eval/thue3/graded-repro-j$j.json
done
```

Phase C's detail is in `$T3/retrieval-cv3.json` and `$T3/retrieval-cv3h.json` (`headers` printed the summaries on the VM); its traces are `$T3/trace/simple_trace-cv3{,h}-retrieval-<date>.jsonl`.

### Rental 3: hours and cost

| Step | Minutes |
|---|---|
| Login, `setup`, `qwen3.5-text:4b` | 13 |
| Corpus v3 and repro stacks | 10-15 |
| Cross-encoder download | 1-2 |
| Job 1: 6 configurations, about 4 min each (rental 2); `b` adds the CPU reranking, 1-3 min | 25-27 |
| `seal`, `pull`, grade job 1, name the winners (owner); `headers` runs meanwhile | 8-13 |
| Job 1: `best` | 4 |
| `restack`: stacks down, Ollama restarted, both stacks again | 12-17 |
| Job 2: 7 configurations | 29-31 |
| `seal`, `pull`, `wipe` | 5 |
| **Total** | **107-127 (1.8-2.1 h)** |

- **Billed per started hour:** 2 hours, 32,000 CP, when it ends within 2 hours; 3 hours, 48,000 CP, past that. Billed per minute: 28,000-33,000 CP.
- **Two rentals instead:** each about 70 minutes (setup, stacks, 7 configurations, grading, seal), so 2 started hours each: 64,000 CP (per minute about 37,000). One rental saves 16,000-32,000 CP.
- **Past 2 hours, finish job 2 anyway:** a third hour (16,000 CP) costs less than another rental.

## Rental 3 result: the Việc 9 flags, the Việc 10 variants, g and phase C, 2026-12-11

**Environment:** commit `e0aa2d5` (main after #114).
- **Machine:** EzyCloudX "DEV – AI", but **not the machine of rentals 1 and 2**.
  - Host `ezycloudx-admin-Standard-PC-Q35-ICH9-2009`, a QEMU VM.
  - Intel Core Ultra 7 270K Plus, 27 GiB RAM.
  - RTX 5080 16 GB, driver 595.99.02.
- **Software:**
  - Ollama 0.40.15.
  - `qwen3.5-text:4b` from blob `sha256-a9d0a3e1d8c9…`, as in rentals 1 and 2.
  - pgvector 0.8.6 by digest.
- **Runs:** one round per configuration, two jobs, `restack` between them (DEC-027).

**Changes to the plan (owner, 2026-12-11):**
- `g` (`RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED=true`) ran in both jobs, with its rule fixed before measuring.
- `best` was not run: no configuration won job 1, and skipping it saved time.
- The final configuration runs dev once in the held-out v5 rental (DEC-056).

**First try of job 1 discarded:**
- Every item came back INFRA_ERROR and the traces were empty.
- This followed a `setup` that lost the network while downloading Ollama.
- The owner reinstalled Ollama and ran job 1 again. The cause is not established.
- Since #115 a run stops at the first INFRA_ERROR.

Leaks, false answers and INFRA_ERROR are 0 in every run below.

| Configuration | corpus v3 dev, job 1: correct / false refusal / wrong | job 2 | `repro_hv4_dev`, job 1 | job 2 |
|---|---|---|---|---|
| base | 48 / 18 / 14 | 48 / 18 / 14 | 8 / 3 / 0 | 8 / 3 / 0 |
| v9 | 52 / 13 / 15 | 52 / 13 / 15 | 10 / 1 / 0 | 10 / 0 / 1 |
| a | 46 / 18 / 16 | 45 / 18 / 17 | 9 / 2 / 0 | 9 / 2 / 0 |
| v9a | 50 / 14 / 16 | 49 / 14 / 17 | 11 / 0 / 0 | 11 / 0 / 0 |
| b | 40 / 21 / 19 | 40 / 22 / 18 | 10 / 1 / 0 | 10 / 1 / 0 |
| c | 46 / 19 / 15 | 47 / 19 / 14 | 8 / 3 / 0 | 8 / 2 / 1 |
| g | 49 / 18 / 13 | 49 / 18 / 13 | 7 / 3 / 1 | 7 / 2 / 2 |

**DEC-026 with DEC-027 as written**, on the totals of both sets:
- Each cell is the difference to the same job's base, job 1 / job 2.
- A difference counts when it has the same sign in both jobs and its smaller size is larger than the largest change of either configuration between the jobs.

| Configuration | False answers + wrong | False refusals | Verdict |
|---|---|---|---|
| v9 | +1 / +2: a tie (v9 itself moved by 1) | −7 / −8: counts | **wins**: rule 2 holds, rule 3 better |
| a | +2 / +3: counts | −1 / −1 | fails rule 2 |
| v9a | +2 / +3: counts | −7 / −7 | fails rule 2 |
| b | +5 / +4: counts | +1 / +2 | fails rule 2 |
| c | +1 / +1: counts (DEV3-053, see the base split) | +1 / 0: a tie | fails rule 2; without 053 a tie on both, no gain |
| g | 0 / +1: a tie | 0 / −1: a tie | no gain; fails the owner's rule for g (RH-005) |

**Owner's rule for job 1** ("Rental 3", `best`): no winner, `BEST=` empty.
- a, b and c fail rule 2 on corpus v3.
- g fails on repro: false answers + wrong rose from 0 to 1.

**Item changes against the same job's base that repeat in both jobs.** Each change is tagged by what the configuration did:
- *same draft*: the first draft equals base's, so the change is the flag's own.
- *prompt*: the configuration changed the prompt.
- *LLM*: the prompt is identical but the first draft differs (the base split, below).

The changes per configuration:
- **v9:**
  - corpus v3: DEV3-003, 043, 045 and 051 go false refusal → correct (same draft); 034 goes false refusal → correct (LLM); 053 goes correct → wrong (LLM).
  - repro: RH-010 and RH-011 go false refusal → correct (same draft).
  - This is the replay's prediction (`docs/eval/runs/viec9-verification-replay.md`).
- **g:**
  - The completeness retry was asked on 14 and 15 questions and replaced the answer on 7 in each job.
  - DEV3-031 and 074 go wrong → correct (same draft), as the offline analysis predicted.
  - RH-005 goes correct → wrong (same draft). The first draft was base's correct answer, and the retry replaced it. This is the risk recorded with fix 1: a reworded answer is not checked by the number rules.
  - 053 (LLM).
- **c:** DEV3-006 goes correct → false refusal and 009 wrong → correct (prompt); 053 (LLM).
- **a:**
  - Every required value reaches the prompt for 54 items against base's 51 (`retrieval_metrics.py`, `as_run`).
  - Still, 002 goes correct → false refusal, 041 correct → wrong, and 016 and 021 false refusal → wrong.
  - On the other side, 001 and 017 go wrong → false refusal, and 051 false refusal → correct.
  - More sources mislead the 4B model.
- **b:**
  - 18 items change in both jobs, 12 of them correct items lost (11 without DEV3-053).
  - The cross-encoder's order puts every value in the prompt for 47 items against 51.
  - Median 2.2 s per question against 1.2 s.
- **Unstable, in one job only:** DEV3-040, 060, 076, 077 and RH-002. All already moved between machines.

**The base split (new, the same in both jobs):**
- **What differs:** under an identical prompt, base's first draft differs from every other configuration's on 20 of 80 corpus v3 items in each job, 17 of them the same in both jobs. On repro it differs on 0 and 2 of 11 items.
  - "Identical prompt" means the same sources, labels, titles, pages and prompt token count.
- **What agrees:**
  - All the other configurations agree with each other wherever the prompt is identical: g = v9 on 80 of 80, c = v9 on 63-64, a = v9a on 80.
  - Each configuration agrees with itself across the two jobs.
  - Base agrees with itself across the jobs, with rental 2's base (another machine) and with rental 1's two rounds.
- **Why it is the LLM's numerics:**
  - The LLM runs greedy (`LLM_TEMPERATURE=0`, no seed), and the drafts part in the middle of a sentence.
  - A validation flag (v9) or a step after an accepted answer (g) cannot change a first draft, and g's one flag gives the same drafts as v9's four.
- **Two explanations remain open:**
  - "no settings" against "any setting";
  - base's place: it runs first after Ollama starts (job 1 after the reinstall, job 2 after `restack`). Rental 1's two identical base rounds argue against this, but do not settle it.
- **Effect on the counts:** of the 20 items only DEV3-053 changes category: correct in base, wrong in every other configuration, in both jobs. DEV3-034 in v9 is also one of the 20.
  - 053 is an L14 item (a value left out), which the larger models also missed (DEC-054).
- **Effect on the decisions:** none. Without 053, a, v9a and b still fail rule 2, c and g have no gain, and v9 wins.
- **Tool:** `scripts/diagnostics/draft_identity.py` (item IDs and counts). How the v5 rental tells the two explanations apart: DEC-056.

**Phase C, chunk context headers** (`vm.sh headers`, retrieval only, no LLM):

| | `eaka-cv3` | `eaka-cv3h` (headers) |
|---|---|---|
| Every required value in the top 20 | 61 of 64 | 58 |
| Every value in the prompt, 5 / 2 (today's packing) | 51 | 46 |
| Every value in the prompt, 6 / 3 | 54 | 52 |

- **The 3 items outside the top 20 stay out** (DEV3-004, 005, 007).
- **3 more items fall out of the top 20:** DEV3-016, 058 and 059. 058 and 059 lose their item document from the 20.
- **At 5 / 2:** 6 items lost (014, 026, 036, 057, 059, 060), 1 gained (021).
- **The version group on ND-HR-003 (057-060) loses most.** Likely, not verified: both versions get the same "code | title" header and become harder to tell apart.
- **Decision:** by the rule written before measuring, only a variant that brings values in and loses none goes end to end. Headers stop here.

**Time per corpus v3 run (job 1, 80 items):** base 2.5 min; v9, c and v9a 2.6; a and g 2.8; b 3.7.

**Base against rental 2, on another machine:**
- The same category on 91 of 91 items.
- The same first draft on every identical prompt.
- Job 2's base differs from job 1's only on DEV3-076 and 077, which already differed between local and cloud.

**Decisions:**
- DEC-055: v9's four flags are the final configuration for held-out v5. a, b, c, g and the chunk headers are dropped.
- DEC-056: how to read the base split, and the order of runs in the v5 rental.

## What the stack is

The local eval stack, rebuilt on the VM:

- **Compose files:** the same (`compose.yaml`, `compose.uat-corpus-v2.yaml`, `deploy/demo/compose.demo.yaml`), plus `compose.cloud-eval.yaml`. That overlay sets the reference date, the model, the `simple_trace` trace and the cross-encoder folder, and lists the settings a configuration may set: one `vm.sh` does not set stays unset, so the app's default applies (`.env.example` gives these keys their defaults), and `batch` refuses a key the overlay does not list.
- **`.env`:** the one `deploy\demo\demo.ps1 init` writes, which the local stack uses: `.env.example` with `LLM_ENABLED=true`, `LLM_PROVIDER=ollama`, `LLM_OLLAMA_KEEP_ALIVE=30m` and `LLM_MAX_OUTPUT_TOKENS=512`. Every secret and password is new and random.
- **Ollama:** 0.40.15, the local and CI version, with the CI server settings.
  - It runs on the host and listens on docker0 only (`172.17.0.1:11434`).
  - `vm.sh stack` checks that the api reaches it.
- **Data:** corpus v3 and the repro documents are loaded by `bootstrap_corpus_v3.py` and `bootstrap_repro_hv4.py`, one stack each (`eaka-cv3`, `eaka-repro`).
- **Runs:** `corpus_v3_dev.py run` in the backend image on the api's network, as locally. A dropped connection is retried with `--resume`; an INFRA_ERROR stops the command ("Steps of a rental").

## Secrets and gold

- **Where they live:** the dev set (questions and gold), the throwaway passwords and `.env`, the VM's age key, the results and the traces are only under `/dev/shm/eaka`, which is tmpfs (RAM). The repo's `.env` is a link to it.
- **How the dev set gets there:**
  - `push` encrypts the set and its lock to a key that `vm.sh key` made on the VM, inside tmpfs.
  - The owner's own key never leaves the owner's machine.
  - `batch` decrypts the set into tmpfs and deletes the ciphertext.
- **Results:** they leave the VM only as age ciphertext to the owner's public key (`seal`); `pull` decrypts them on the owner's machine.
- **Postgres and Redis run on tmpfs as well** (`compose.cloud-eval.yaml`, from rental 2 on).
  - Postgres holds the questions and answers as chat messages, and Redis appends what it holds to its file.
  - The machine is physical, and it is not known whether EzyCloudX reformats its disk for the next renter. With tmpfs, neither is ever written to that disk.
  - On rental 1 Postgres was still on the disk. `wipe` deleted its volume, but deleted blocks can still be read.
- **`wipe`:**
  - It removes the stacks, every image and volume, tmpfs, and the clock file, and stops Ollama.
  - It refuses to run on a machine that `setup` did not mark.
  - Then delete the VM at EzyCloudX.
- **What stays on the disk:**
  - the public repository, the public models, Docker and Ollama;
  - the container logs, which hold item ids and timings, never question text (the runner prints ids, and the api logs no chat content);
  - the key added for root (step 3), until the checklist removes it;
  - no secret.
- **Ports:** nothing is published beyond 127.0.0.1 and docker0. Log in with an SSH key only.

## Rental 4 (plan): L17 and questions without diacritics

Configurations, the rule fixed before the run, hours, commands and grading are in `docs/ops/rental-4-checklist.md`. New here: `BATCH_SETS` names the sets of a `batch`, `push` also sends the dev set typed without diacritics, and `heldout6` / `seal6` run and seal held-out v6 apart from the other results (DEC-062).

## Rules for reading the results

- **(a) is a reproduction check only.** Cloud runs are never compared with local runs for a decision (DEC-016): the GPU, its numerics and the stack differ. Rental 1 did not reproduce base item by item, so each VM's own base is the baseline.
- **(b) is decided inside each cloud job,** each model against the base of the same VM (DEC-011, DEC-026). A model is chosen only when two jobs agree by the DEC-027 rule.
- **Rental 3:** each configuration against the base of the same job; a default changes only when both jobs agree (DEC-027).

## Hours and cost (16,000 CP per hour)

- **Assumptions:** billing runs from creation to deletion, idle time included. It is counted here per started hour; if EzyCloudX bills per minute, the cost is the hours times 16,000 CP.
- **Rental 1:** about 24 minutes passed from the model pull to `seal` (`vm.txt`, `ollama list`).
- **Rental 2:** about 35 minutes from the first model pull to the last `seal`, of which the batch of three configurations took about 12 (result file times).
- The EzyCloudX invoice is the record of what each rental cost.
- **Keep a rental within one hour:** have the commit, the aliases and the owner's age key ready before renting.

| Rental | Work (minutes) | Hours | Billed hours | CP |
|---|---|---|---|---|
| 1: (a), 2026-12-10 | done | | per invoice | per invoice |
| 2: (b), 2026-12-10 | done | | per invoice | per invoice |
| second job of (b): not rented (DEC-054) | | | | |
| 3: Việc 9 flags and Việc 10 retrieval, two jobs (plan, "Rental 3") | 104-122 | 1.7-2.0 | 2, or 3 past 2 h | 32,000, or 48,000 |
| 4: L17 and questions without diacritics, held-out v6, two jobs (plan) | 106-111 | 1.8-1.9 | 2, or 3 past 2 h | 32,000, or 48,000 |

## Checklist: delete the VM and its disk at EzyCloudX

After every rental, in this order:

- [ ] `cloud-eval.ps1 pull` printed `results in …`, and the files open on the owner's machine.
- [ ] `vm.sh wipe` printed `wiped`.
- [ ] Note the last `== … h since setup` line for the cost record.
- [ ] Remove the key added for root at step 3: `sed -i '/<your key comment>/d' /root/.ssh/authorized_keys`, from the default user's session with `sudo`.
- [ ] On the EzyCloudX page, **delete** the VM. Stopping or powering it off is not enough: a stopped VM can keep its disk and may still be billed.
- [ ] Delete the 1.5 TB disk too, if the page lists it apart from the VM.
- [ ] No snapshot, backup or custom image of this VM is left.
- [ ] The VM is gone from the list, and billing shows it ended.
- [ ] Optional: remove the VM's line from `~/.ssh/known_hosts`.
