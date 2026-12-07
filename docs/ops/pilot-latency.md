# Pilot answer latency (2026-12-07)

**Setup:** stack `eaka-pilot` on the laptop.

- **LLM:** Ollama `qwen3.5-text:4b`, 100% on the GPU, `LLM_OLLAMA_KEEP_ALIVE=30m` (3h since 2026-12-07, below).
- **Embeddings:** `multilingual-e5-small` on the CPU.
- **Chat worker:** one Celery process, `--concurrency=1`, answers the stream.
- **Timing:** from the stream's POST to `message.completed`.

Measured with `pilot.ps1 warmup` and `pilot.ps1 check -Latency -Matrix <corpus v3 dev yaml>`. The latter asks the first 10 questions of the file, each as the pilot twin of its account.

## Warmed up: 10 different questions

| | seconds |
|---|---|
| p50 | 22.1 |
| p95 (nearest rank) | 45.5 |
| slowest | 45.5 (DEV3-006) |
| fastest | 17.1 |

- 14 LLM calls for 10 answers: the slowest answers make 2.
- No retry and no timeout in the chat worker's log.
- p50 is under 60 s, so nothing was changed.

## Cold starts: the same warmup question (ND-ORG-001)

| state | seconds |
|---|---|
| everything warm | 17.6 |
| Ollama cold (model unloaded with `ollama stop`) | 47.1 |
| chat worker cold (just recreated by `up`), Ollama warm | 75.4 |

What the chat worker does on its first answer:

1. About 22 s with no log line: the forked process imports torch and sentence-transformers.
2. About 18 s loading e5. `EMBEDDING_LOCAL_FILES_ONLY=false`, so it checks the model on the Hugging Face Hub online first.
3. The LLM calls.

## The 118.5 s stream answer of the earlier check

**Cause:** not the LLM (Ollama had just answered the 50 matrix questions), but the chat worker.

- The matrix uses the synchronous route, which runs in the API process.
- The stream check was the chat worker's first answer since `up` recreated it: about 55 s of cold start on top of a 2-call answer.

## Consequences for the sessions

- **`pilot-open.ps1` runs `pilot.ps1 warmup` before opening Funnel:** two answers, which load the chat worker's models and the LLM.
- **Idle time:** after 30 minutes without a question Ollama unloads the model, and the next answer takes about 30 s more.
- **One answer at a time:** with `--concurrency=1`, questions asked at the same moment wait in turn, at about 20 s each.
- **Offline cold start:** the e5 load asked the Hugging Face Hub, so a cold start depended on the internet link. Fixed by the owner's decision below.

## Owner's decisions, 2026-12-07 (applied with `pilot.ps1 up`)

**`EMBEDDING_LOCAL_FILES_ONLY=true`.** e5 loads from the `model_cache` volume only, which api, worker and chat-worker share.

- **Test:** the chat worker was recreated with `huggingface.co`, `hf.co`, `cdn-lfs*.huggingface.co` and `cas-bridge.xethub.hf.co` mapped to 127.0.0.1. Inside it, a request to the Hub was refused.
- **Warmup on that cold worker:** passed, 64.7 s and 19.6 s, with no Hub request and no error in its log. The first cold answer was 75.4 s before the change.
- **Afterwards:** the chat worker was recreated without the block. The api made no Hub request in the following `check -Quick` either.

**One chat worker, `--concurrency=1`:** kept. The sessions run one after another, and the GPU has 4 GB.

**The model stays loaded for 3 h** (`LLM_OLLAMA_KEEP_ALIVE=3h` in the clone's `.env`).

- The API sends this value as `keep_alive` with every request, and Ollama lets it win over the server's own `OLLAMA_KEEP_ALIVE`. So the setting belongs in the `.env`; the host's Ollama is not changed.
- `ollama ps` after a warmup: `3 hours from now`.

Memory with the model loaded, after `check -Quick`:

| | |
|---|---|
| VRAM | 2,977 of 4,096 MiB (GTX 1650): the model, 100% on the GPU |
| Ollama's `llama-server` in RAM | 0.3 GB working set |
| pilot containers | api 0.89 GB and chat-worker 0.97 GB (each with e5), worker 0.16 GB, the rest under 0.1 GB; Docker's VM limit is 3.8 GB |
| host RAM (7.8 GB) | 60 MB available, 95% committed, 4.4 GB in Memory Compression, with this Claude Code session and its shells running too |

Keeping the model costs VRAM, not RAM. The RAM pressure comes from the Docker VM next to everything else on the host. On the session days, close other programs on the host.

## Check through Funnel, 2026-12-07 03:05-03:07 (owner)

- `check -Base <Funnel URL> -Quick`: 32/32. Funnel closed cleanly afterwards (`pilot-close.ps1`).
- **Not yet tested through Funnel: heartbeats.** The stream answer finished in 8.8 s, so no heartbeat (every 15 s) went through Funnel. The first session on 2026-12-17 will be the first real test of long answers through Funnel.

## After the host restarted, 2026-12-07

- **What happened:** the host restarted at 11:00 local time, and Docker Desktop was started again only at 13:45. The pilot containers were left `Exited (255)`: their restart policy is `no`.
- **Restart:** `docker start` on the six long-running containers, without the seed container.
  - All six became healthy, still on the images `demo-bc1d0fe`; the seed container was not run.
  - The locks still hold: `manager.uat` and `staff.uat` 403; `admin.uat` 401 on its demo password, 200 on its own.
- **What `pilot.ps1 up` would have done** (`docker compose --dry-run up`): with the clone on main, the tag `demo-<commit>` differs from the running containers' `demo-bc1d0fe`, so it would recreate api, worker, chat-worker, frontend and the seed. Hence the checklist in DEMO.md ("Trước mỗi buổi chạy thử").
- **Afterwards** (owner):
  - `docker update --restart unless-stopped` on the six long-running containers. `docker inspect` shows `RestartPolicy=unless-stopped`, and their start times did not change, so they were not recreated or restarted. Seed and migration stay `no`.
  - Docker Desktop's `AutoStart` was `false`, which is why nothing came back after the restart. The owner turns on "Start Docker Desktop when you sign in" (DEMO.md).
  - **Not tested:** a real host or Docker restart with the new policy, since the pilot is frozen. The containers come back without compose's `depends_on` order. The checklist still checks that all six are `(healthy)`.
