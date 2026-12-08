# Eval on a rented GPU (plan, 2026-12-08)

Plan and scripts only: no GPU has been rented. Scripts: `scripts/cloud/vm.sh` (on the VM), `scripts/cloud/cloud-eval.ps1` (the owner's machine), `scripts/cloud/compose.cloud-eval.yaml`.

## Goal

- **(a) Reproduce base:** base with the current model (`qwen3.5-text:4b`) on corpus v3 dev (both dates) and `repro_hv4_dev`. Does a GPU VM give the local 46 / 19 / 15 and 8 / 2 / 1?
  - The first rental runs (a) only: it tries the scripts on a real VM and measures the real time.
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

## Time per configuration (RTX 5080, estimate)

- **Measured locally on a GTX 1650 4 GB:**
  - 52-84 minutes per configuration: corpus v3 dev, 80 items on both dates, plus `repro_hv4_dev`, 11 items. That is 26-37 s per item (median).
  - The LLM takes 20.7 s per question (median) at 100% GPU (`docs/design/s3-q35-candidate.md`).
  - Most of that is reading the prompt of about 2,300 tokens: `qwen3.5` re-reads it on every call.
- **Assumptions for the VM:**
  - Reading the prompt is limited by compute and generating by memory bandwidth. The RTX 5080 has 7.5 times the bandwidth (960 against 128 GB/s) and far more compute, so the LLM part is taken as at least 7.5 times shorter.
  - The CPU part (retrieval, query embedding, validation) takes 2-5 s per item on the Core Ultra 7 270K.
  - A larger model makes only the LLM part longer.

| Model | Per configuration, both sets |
|---|---|
| 4B | 8-15 min |
| 9B | 12-22 min |
| 14B | 15-30 min |

The first rental measures the 4B time. Before (b), correct the table with it: 9B takes about 1.5 times as long, and 14B about 2 times.

## Rental 1: (a) only

Every `vm.sh` step ends with a line such as `== VM up 1.42 h since 2026-12-20 09:05: 2 started hours, 32000 CP at 16000 CP/h`. That line counts from the VM's first boot. EzyCloudX may have started billing a little earlier.

| # | Where | Command | Expected |
|---|---|---|---|
| 1 | EzyCloudX | Rent "DEV – AI" with Ubuntu 24.04 and the NVIDIA driver ≥ 570, SSH key login. No snapshots or backups. | |
| 2 | VM, root | `git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka && git checkout <commit>` | 1 min |
| 3 | VM | `bash scripts/cloud/vm.sh setup` (GPU check first, then Docker, age, Ollama 0.40.15) | 5 min |
| 4 | VM | `bash scripts/cloud/vm.sh models qwen3.5-text:4b` | 3-5 min |
| 5 | VM | `bash scripts/cloud/vm.sh key` prints `age1…` | |
| 6 | owner | `.\scripts\cloud\cloud-eval.ps1 push -Vm root@<ip> -Recipient age1…` | 1 min |
| 7 | VM | `bash scripts/cloud/vm.sh stack cv3`, then `bash scripts/cloud/vm.sh stack repro` | 15-25 min |
| 8 | VM, in `tmux` | `bash scripts/cloud/vm.sh batch 2 base=qwen3.5-text:4b,false,false` | 16-30 min |
| 9 | VM | `bash scripts/cloud/vm.sh seal <owner's age1 key, HELDOUT_AGE_RECIPIENT>` | |
| 10 | owner | `.\scripts\cloud\cloud-eval.ps1 pull -Vm root@<ip> -Identity <owner's age key file>` | 1 min |
| 11 | VM | `bash scripts/cloud/vm.sh wipe` | 2 min |
| 12 | EzyCloudX | the checklist at the end of this page | |
| 13 | owner | `corpus_v3_dev.py grade` on the pulled files, item by item against the local base | |

- **`tmux`:** a dropped SSH connection ends a `batch` that runs outside it. Running the same `batch` again continues with `--resume`.
- **Results go back before anything is fixed:** if a step fails on this first run, seal and pull what exists, wipe, and delete the VM before fixing the scripts. Do not keep the VM idle while a fix is written.

## Rental 2: (b), and rental 3: its second job

- **DEC-027:** a default change rests on two separate jobs, each with its own base, and one run per configuration per job is enough. So (b) is one round on a VM, and its second job is the same round on a new VM.
- **Rental 2:** the same steps as rental 1, with two changes:
  - step 4: `models qwen3.5-text:4b qwen3.5-text:9b qwen3:14b`;
  - step 8: `bash scripts/cloud/vm.sh batch 1 base=qwen3.5-text:4b,false,false q9=qwen3.5-text:9b,false,false q14=qwen3:14b,false,false`.
- **Rental 3:** rental 2 again on a new VM.
- **Pull each rental into its own folder** (`pull -Out C:\dev\eaka-private\cloud-eval\<rental>`): every rental names its files `_r1`.

## What the stack is

The local eval stack, rebuilt on the VM:

- **Compose files:** the same (`compose.yaml`, `compose.uat-corpus-v2.yaml`, `deploy/demo/compose.demo.yaml`), plus `compose.cloud-eval.yaml`. That overlay sets the reference date, the two Việc 8 flags, the model and the `simple_trace` trace.
- **`.env`:** the one `deploy\demo\demo.ps1 init` writes, which the local stack uses: `.env.example` with `LLM_ENABLED=true`, `LLM_PROVIDER=ollama`, `LLM_OLLAMA_KEEP_ALIVE=30m` and `LLM_MAX_OUTPUT_TOKENS=512`. Every secret and password is new and random.
- **Ollama:** 0.40.15, the local and CI version, with the CI server settings.
  - It runs on the host and listens on docker0 only (`172.17.0.1:11434`).
  - `vm.sh stack` checks that the api reaches it.
- **Data:** corpus v3 and the repro documents are loaded by `bootstrap_corpus_v3.py` and `bootstrap_repro_hv4.py`, one stack each (`eaka-cv3`, `eaka-repro`).
- **Runs:** `corpus_v3_dev.py run` in the backend image on the api's network, as locally. A dropped connection is retried with `--resume`.

## Secrets and gold

- **Where they live:** the dev set (questions and gold), the throwaway passwords and `.env`, the VM's age key, the results and the traces are only under `/dev/shm/eaka`, which is tmpfs (RAM). The repo's `.env` is a link to it.
- **How the dev set gets there:**
  - `push` encrypts the set and its lock to a key that `vm.sh key` made on the VM, inside tmpfs.
  - The owner's own key never leaves the owner's machine.
  - `batch` decrypts the set into tmpfs and deletes the ciphertext.
- **Results:** they leave the VM only as age ciphertext to the owner's public key (`seal`); `pull` decrypts them on the owner's machine.
- **On the VM's disk:** the stack's Postgres holds the questions and answers as chat messages.
  - `wipe` removes the stacks with their volumes, every image and tmpfs, and stops Ollama. It refuses to run on a machine that `setup` did not mark.
  - Deleted blocks can still be read from a disk, so **the VM and its disk are deleted at EzyCloudX** right after `wipe`. That deletion is the guarantee.
- **What else stays on the VM until it is deleted:** the public repository and the public models; no secret.
- **Ports:** nothing is published beyond 127.0.0.1 and docker0. Log in with an SSH key only.

## Rules for reading the results

- **(a) is a reproduction check only.** Cloud runs are never compared with local runs for a decision (DEC-016): the GPU and its numerics differ from the local GTX 1650.
  - Compare item by item with the local base. Equal: the cloud reproduces base. Not equal: report the items, and the cloud base is its own baseline.
- **(b) is decided inside each cloud job,** each model against the base of the same VM (DEC-011, DEC-026). A model is chosen only when rentals 2 and 3 agree by the DEC-027 rule.

## Hours and cost (16,000 CP per hour)

- **Assumptions:**
  - billing runs from creation to deletion, idle time included;
  - billing is per started hour; if EzyCloudX bills per minute, the cost is the hours times 16,000 CP;
  - the hours are the estimates above, to be corrected after rental 1.
- **(a) in rental 1** includes up to an hour of fixes, because its first run is also the first run of the scripts on a real VM.

| Rental | Work (hours) | Hours | Billed hours | CP |
|---|---|---|---|---|
| 1: (a) | setup 0.4-0.6, base × 2 rounds 0.3-0.5, seal/pull/wipe 0.1-0.2, fixes 0.5-1.0 | 1.3-2.3 | 2-3 | 32,000-48,000 |
| 2: (b) | setup with 3 models 0.5-0.7, base + 9B + 14B 0.6-1.1, seal/pull/wipe 0.2 | 1.3-2.0 | 2-3 | 32,000-48,000 |
| **(a) + (b)** | rentals 1 and 2 | 2.6-4.3 | 4-6 | **64,000-96,000** |
| 3: second job of (b) | as rental 2, on a new VM (DEC-027) | 1.3-2.0 | 2-3 | 32,000-48,000 |
| **All three** | | 3.9-6.3 | 6-9 | **96,000-144,000** |

## Checklist: delete the VM and its disk at EzyCloudX

After every rental, in this order:

- [ ] `cloud-eval.ps1 pull` printed `results in …`, and the files open on the owner's machine.
- [ ] `vm.sh wipe` printed `wiped`.
- [ ] Note the last `== VM up … h` line for the cost record.
- [ ] On the EzyCloudX page, **delete** the VM. Stopping or powering it off is not enough: a stopped VM can keep its disk and may still be billed.
- [ ] Delete the 1.5 TB disk too, if the page lists it apart from the VM.
- [ ] No snapshot, backup or custom image of this VM is left.
- [ ] The VM is gone from the list, and billing shows it ended.
- [ ] Optional: remove the VM's line from `~/.ssh/known_hosts`.
