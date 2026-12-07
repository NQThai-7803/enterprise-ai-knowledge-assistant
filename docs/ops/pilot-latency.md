# Pilot answer latency (2026-12-07)

**Setup:** stack `eaka-pilot` on the laptop.

- **LLM:** Ollama `qwen3.5-text:4b`, 100% on the GPU, `LLM_OLLAMA_KEEP_ALIVE=30m`.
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
- **Offline cold start:** the e5 load asks the Hugging Face Hub, so a cold start depends on the internet link. `EMBEDDING_LOCAL_FILES_ONLY=true` would avoid that; not changed, the owner decides.
