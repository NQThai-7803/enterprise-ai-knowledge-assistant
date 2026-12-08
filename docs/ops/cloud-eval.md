# Eval on a rented GPU (plan, 2026-12-08)

Plan and scripts only: no GPU has been rented. Scripts: `scripts/cloud/vm.sh` (on the VM), `scripts/cloud/cloud-eval.ps1` (the owner's machine), `scripts/cloud/compose.cloud-eval.yaml`.

## Goal

- **(a) Reproduce base:** base with the current model (`qwen3.5-text:4b`) on corpus v3 dev (both dates) and `repro_hv4_dev`. Does a GPU VM give the local 46 / 19 / 15 and 8 / 2 / 1?
- **(b) Larger Qwen models:** 1-2 larger models through the same pipeline, measured by DEC-026 against base in the same batch:
  - `qwen3.5-text:9b`: same family as today's model; the library tag `qwen3.5:9b` without its vision layer (DEC-029), 6.6 GB;
  - `qwen3:14b`: text only, 9.3 GB, one generation older.
  - The `qwen3.5` library has no size between 9B and 27B (checked 2026-12-08), so 14B is `qwen3`.

## What runs where

| Step | Where | Command |
|---|---|---|
| 1. Rent the VM | provider | Ubuntu 22.04 or 24.04 with the NVIDIA driver, 24 GB VRAM (L4, A10G, RTX 4090 class), 32 GB RAM, 100 GB disk, SSH key login. On-demand, not spot; no snapshots or backups. |
| 2. Clone | VM, root | `git clone https://github.com/NQThai-7803/enterprise-ai-knowledge-assistant eaka && cd eaka && git checkout <commit>` |
| 3. Docker, age, Ollama | VM | `bash scripts/cloud/vm.sh setup` |
| 4. Models | VM | `bash scripts/cloud/vm.sh models qwen3.5-text:4b` (+ `qwen3.5-text:9b qwen3:14b` for b) |
| 5. VM key | VM | `bash scripts/cloud/vm.sh key` prints `age1…` |
| 6. Dev set to the VM | owner | `.\scripts\cloud\cloud-eval.ps1 push -Vm root@<ip> -Recipient age1…` |
| 7. Stacks | VM | `bash scripts/cloud/vm.sh stack cv3` and `bash scripts/cloud/vm.sh stack repro` |
| 8. Runs | VM | (a) `bash scripts/cloud/vm.sh batch 2 base=qwen3.5-text:4b,false,false` |
| | | (b) `bash scripts/cloud/vm.sh batch 2 b4=qwen3.5-text:4b,false,false q9=qwen3.5-text:9b,false,false q14=qwen3:14b,false,false`. Base is named `b4`, not `base`: with `--resume`, a name that already has results is skipped, so `base` would reuse the (a) runs instead of running between the models. |
| 9. Seal | VM | `bash scripts/cloud/vm.sh seal <owner's age1 key, HELDOUT_AGE_RECIPIENT>` |
| 10. Results back | owner | `.\scripts\cloud\cloud-eval.ps1 pull -Vm root@<ip> -Identity <owner's age key file>` |
| 11. Wipe | VM | `bash scripts/cloud/vm.sh wipe`, then delete the VM and its disks at the provider |
| 12. Grade | owner | `corpus_v3_dev.py grade` on the pulled files, as for local runs |

`batch` runs in a long SSH session; use `tmux`, because a dropped connection ends the runs. A rerun of the same `batch` continues with `--resume`.

## What the stack is

The local eval stack, rebuilt on the VM:

- **Compose files:** the same (`compose.yaml`, `compose.uat-corpus-v2.yaml`, `deploy/demo/compose.demo.yaml`), plus `compose.cloud-eval.yaml`. That overlay sets the reference date, the two Việc 8 flags, the model and the `simple_trace` trace.
- **`.env`:** the one `deploy\demo\demo.ps1 init` writes, which the local stack uses: `.env.example` with `LLM_ENABLED=true`, `LLM_PROVIDER=ollama`, `LLM_OLLAMA_KEEP_ALIVE=30m` and `LLM_MAX_OUTPUT_TOKENS=512`. Every secret and password is new and random.
- **Ollama:** 0.40.15, the local and CI version, with the CI server settings (`OLLAMA_CONTEXT_LENGTH=8192`, one request and one model at a time).
  - It runs on the host, not in a container, so the NVIDIA Container Toolkit is not needed. No container uses the GPU.
  - It listens on docker0 only (`172.17.0.1:11434`). `vm.sh stack` checks that the api reaches it.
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
  - Deleted blocks can still be read from a disk, so **the VM and its disks are deleted at the provider** right after `wipe`. That deletion is the guarantee.
- **What else stays on the VM until it is deleted:** the public repository and the public models; no secret.
- **Ports:** nothing is published beyond 127.0.0.1 and docker0. Log in with an SSH key only.

## Rules for reading the results

- **(a) is a reproduction check only.** Cloud runs are never compared with local runs for a decision (DEC-016): the GPU and its numerics differ from the local GTX 1650.
  - Compare item by item with the local base. Equal: the cloud reproduces base. Not equal: report the items, and the cloud base is its own baseline.
- **(b) is decided inside the cloud batch,** base interleaved with each model in each round (DEC-011, DEC-026).
  - A default change needs two separate jobs (DEC-027): run (b) on two separate VMs, which doubles its hours.
  - Two rounds on one VM are likely identical, as locally.

## GPU hours (estimate)

**Local, measured on a GTX 1650 4 GB:** one configuration takes 49-81 minutes on corpus v3 dev (80 items, median 26-37 s per item) and about 3 minutes on `repro_hv4_dev`.

**VM, assumed, not measured:** a 24 GB GPU of the L4 / A10G class.

| Model | Time per configuration (both sets) |
|---|---|
| 4B | 15-25 min |
| 9B | 25-40 min |
| 14B | 40-60 min |

- The retrieval, embedding and validation steps run on the CPU and do not get faster.
- The first round of (a) measures the real time; correct the table with it before (b).

| Work | Hours |
|---|---|
| Setup (Docker, Ollama, models, image build, 2 corpus loads) | about 1.0 |
| (a) base, 2 rounds | 0.5-0.8 |
| (b) base + 9B + 14B, 2 interleaved rounds | 2.7-4.2 |
| (b) with one model (9B), 2 rounds | 1.3-2.2 |
| Seal, pull, wipe | 0.2 |

- **(a) alone:** about 2 GPU hours.
- **(a) then (b) with both models on the same VM:** 4.5-6.5 GPU hours. Budget 8 hours for retries.
- **(b) on a second VM for DEC-027:** 4-5.5 hours more, including its own setup.
