# Environment Variables

## Application

```text
APP_NAME=Enterprise AI Knowledge Assistant
APP_ENV=development
APP_DEBUG=false
DEBUG=false
API_V1_PREFIX=/api/v1
API_DOCS_ENABLED=true
SECRET_KEY=replace-with-a-long-random-secret-key
JWT_ALGORITHM=HS256
JWT_ISSUER=enterprise-ai-knowledge-assistant
JWT_AUDIENCE=enterprise-ai-api
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
```

Generate a local secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit generated secrets. `JWT_ALGORITHM` currently accepts only `HS256`.

## Development Admin

```text
DEV_ADMIN_EMAIL=admin@example.com
DEV_ADMIN_FULL_NAME=Development Admin
DEV_ADMIN_PASSWORD=
```

`DEV_ADMIN_PASSWORD` is intentionally empty in `.env.example`. Set it only in local `.env` or enter it through the hidden prompt when running `python -m app.scripts.seed_admin`.

## Database

```text
DATABASE_URL=postgresql+asyncpg://app_user:app_password@localhost:5432/enterprise_ai
```

## Redis and Celery

```text
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2
CELERY_TASK_DEFAULT_QUEUE=default
CELERY_DOCUMENT_QUEUE=documents
CELERY_CHAT_QUEUE=chat
CHAT_WORKER_CONCURRENCY=1
CHAT_GENERATION_TIMEOUT_SECONDS=300
CHAT_EVENT_STREAM_TTL_SECONDS=3600
CELERY_TASK_TRACK_STARTED=true
CELERY_TASK_ACKS_LATE=true
CELERY_TASK_REJECT_ON_WORKER_LOST=true
CELERY_WORKER_PREFETCH_MULTIPLIER=1
CELERY_TASK_MAX_RETRIES=3
CELERY_TASK_RETRY_BACKOFF_SECONDS=5
CELERY_RESULT_EXPIRES_SECONDS=3600
```

Celery rules:

- Broker and result backend must be Redis URLs and should use different Redis databases.
- Production deployments must not use `localhost` Redis URLs.
- `CELERY_DOCUMENT_QUEUE` routes `documents.process_document` work.
- BR-17 (2026-11-29, ADR 0006): answers of the streaming endpoint run on their own queue and worker.
  - `CELERY_CHAT_QUEUE` (string, default `chat`) routes `chat.generate_answer`; the `chat-worker` compose service consumes only this queue.
  - `CHAT_WORKER_CONCURRENCY` (compose only, default `1`): answers the chat worker runs at once. `1` suits a 4 GB GPU.
  - `CHAT_GENERATION_TIMEOUT_SECONDS` (float, default `300`, at most 3600): how long one answer may run, from `STREAMING`; also how long it may wait in the queue. Past it the answer is `FAILED` (`CHAT_GENERATION_TIMEOUT` / `CHAT_GENERATION_EXPIRED`).
  - `CHAT_EVENT_STREAM_TTL_SECONDS` (int, default `3600`): how long an answer's events stay in Redis after its end, for clients to resume; later they get a `snapshot`.
  - `LLM_STREAM_HEARTBEAT_SECONDS` still sets the heartbeat interval. `LLM_STREAM_MAX_DURATION_SECONDS` no longer bounds the stream (the job's timeout does); it is only reported by the admin monitoring.
- Task serialization is JSON only; pickle is not accepted.
- Retry count is bounded by `CELERY_TASK_MAX_RETRIES`.
- Redis result backend stores temporary task execution metadata, not business source of truth.

## Storage

```text
STORAGE_BACKEND=local
LOCAL_STORAGE_PATH=./data/uploads
MAX_UPLOAD_SIZE_MB=25
UPLOAD_CHUNK_SIZE_BYTES=1048576
```


Storage variable rules:

- `STORAGE_BACKEND` currently accepts only `local`.
- `LOCAL_STORAGE_PATH` must be a non-empty relative or absolute path. The default is relative and does not hard-code a developer machine path.
- `MAX_UPLOAD_SIZE_MB` must be greater than `0`.
- `UPLOAD_CHUNK_SIZE_BYTES` must be greater than `0`; default is 1 MiB.
- The storage root is never stored in the database and must not be logged or returned to clients.
- `data/uploads/` is ignored by Git and must not contain committed uploads.


## PDF Extraction

```text
PDF_MAX_PAGES=500
PDF_MIN_USABLE_CHARACTERS=20
PDF_TEXT_SORT=true
DOCUMENT_TABLE_ROW_CHUNKING_ENABLED=false
```

PDF extraction variable rules:

- `PDF_MAX_PAGES` is an integer greater than `0`.
- `PDF_MIN_USABLE_CHARACTERS` is an integer greater than or equal to `0`.
- `PDF_TEXT_SORT` is a boolean.
- `DOCUMENT_TABLE_ROW_CHUNKING_ENABLED` (boolean, default `false`; added 2026-11-18 by DEC-031, version 2 by DEC-034, version 3 on 2026-12-29): adds one `TABLE_ROW` chunk per body row of each data table, `<table title> | <column>: <cell>; ...`.
  - The page text and its chunks stay exactly as with the flag off.
  - A row chunk's parent is the page's text chunk that holds its table. Hybrid retrieval keeps one hit per text chunk and its rows. A row's keyword text is its cells only.
  - A data table has at least 2 columns and 2 rows. Notes of one cell, tables of contents, running headers and rows cut by a page break give no row chunk.
  - It is read by the worker at ingestion, so it changes a corpus only when documents are processed again through the pipeline.
  - Design and measurement: `docs/design/table-chunking.md`.
- These values are not secrets.
- No PDF password environment variable is supported in MVP.

## OCR and Image Extraction

```text
OCR_ENABLED=true
OCR_LANGUAGES=vie,eng
OCR_MAX_PAGES=100
OCR_RENDER_DPI=200
OCR_MAX_IMAGE_PIXELS=40000000
OCR_MAX_IMAGE_WIDTH=10000
OCR_MAX_IMAGE_HEIGHT=10000
OCR_PAGE_TIMEOUT_SECONDS=30
OCR_DOCUMENT_TIMEOUT_SECONDS=240
OCR_MAX_EXTRACTED_CHARACTERS=2000000
OCR_NATIVE_TEXT_MIN_CHARACTERS_PER_PAGE=40
OCR_NATIVE_TEXT_MIN_ALNUM_RATIO=0.35
OCR_MAX_REPLACEMENT_CHARACTER_RATIO=0.05
OCR_MAX_CONTROL_CHARACTER_RATIO=0.02
```

OCR variable rules:

- `OCR_ENABLED=false` rejects image-only OCR paths and scanned/low-quality PDF OCR fallback with a safe processing error.
- `OCR_LANGUAGES` supports `eng` and `vie`; values are normalized and de-duplicated.
- `OCR_MAX_PAGES` bounds OCR fallback for PDFs independently of the native PDF page limit.
- `OCR_RENDER_DPI` controls PDF-page rasterization before OCR.
- Image width, height, and total pixel limits are independent safety caps.
- `OCR_PAGE_TIMEOUT_SECONDS` bounds each Tesseract page subprocess.
- `OCR_DOCUMENT_TIMEOUT_SECONDS` bounds the whole extraction router call and must be lower than the Celery soft time limit.
- `OCR_MAX_EXTRACTED_CHARACTERS` caps normalized extracted text before chunking.
- OCR thresholds reject low-quality text with too few usable characters, too few alphanumeric characters, too many replacement characters, or too many control characters.
- These values are not secrets and no OCR model download URL is configured.

## Chunking

```text
TOKENIZER_ENCODING_NAME=cl100k_base
CHUNK_TARGET_TOKENS=500
CHUNK_MAX_TOKENS=700
CHUNK_OVERLAP_TOKENS=75
CHUNK_MIN_TOKENS=50
```

Chunking variable rules:

- `TOKENIZER_ENCODING_NAME` is a non-empty string and is not a secret.
- `CHUNK_TARGET_TOKENS` is an integer greater than `0`.
- `CHUNK_MAX_TOKENS` is an integer greater than or equal to `CHUNK_TARGET_TOKENS`.
- `CHUNK_OVERLAP_TOKENS` is an integer greater than or equal to `0` and smaller than `CHUNK_TARGET_TOKENS`.
- `CHUNK_MIN_TOKENS` is an integer greater than or equal to `0` and less than or equal to `CHUNK_TARGET_TOKENS`.
- Tokenizer and chunking settings do not contain secrets.
- Runtime chunking needs no network access only when the tiktoken encoding file is already cached. On first use without a cache, tiktoken downloads the encoding from `openaipublic.blob.core.windows.net`, which fails on offline hosts.
- `TIKTOKEN_CACHE_DIR` is read by tiktoken itself, not by `Settings`. The Docker image sets it to `/opt/tiktoken` and pre-bundles `cl100k_base` at build time. Without it, tiktoken caches under the OS temp directory (`data-gym-cache`), which is lost when a container is recreated.
- If `TOKENIZER_ENCODING_NAME` is changed from `cl100k_base`, bundle that encoding into `TIKTOKEN_CACHE_DIR` as well, or the first chunking run needs network access.
## Embeddings

```text
EMBEDDING_PROVIDER=sentence_transformers
EMBEDDING_MODEL_NAME=intfloat/multilingual-e5-small
EMBEDDING_MODEL_REVISION=
EMBEDDING_DIMENSIONS=384
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=16
EMBEDDING_NORMALIZE=true
EMBEDDING_QUERY_PREFIX="query: "
EMBEDDING_PASSAGE_PREFIX="passage: "
EMBEDDING_LOCAL_FILES_ONLY=false
EMBEDDING_MODEL_CACHE_PATH=./data/models
```

Embedding variable rules:

- `EMBEDDING_PROVIDER` currently accepts only `sentence_transformers`.
- `EMBEDDING_MODEL_NAME` must be non-empty.
- `EMBEDDING_MODEL_REVISION` may be empty in the local MVP.
- `EMBEDDING_DIMENSIONS` must be the integer `384` to match the database schema.
- `EMBEDDING_DEVICE` must be non-empty; default is `cpu`.
- `EMBEDDING_BATCH_SIZE` must be an integer greater than `0`.
- `EMBEDDING_NORMALIZE` is a boolean; default is `true`.
- Query and passage prefixes must be non-empty and different.
- Quote prefix values in `.env` to preserve the trailing space.
- `EMBEDDING_LOCAL_FILES_ONLY=true` prevents model download attempts.
- `EMBEDDING_MODEL_CACHE_PATH` defaults to `./data/models` and must not be committed.
- These values are not secrets.
- If `EMBEDDING_MODEL_REVISION` is empty, a future model download may differ.

## Retrieval

```text
RETRIEVAL_TOP_K=10
RETRIEVAL_MAX_TOP_K=50
MIN_RELEVANCE_SCORE=0.50
RETRIEVAL_MAX_QUERY_CHARACTERS=4000
RERANKER_ENABLED=true
RERANKER_PROVIDER=heuristic
RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RERANKER_MODEL_REVISION=
RERANKER_DEVICE=cpu
RERANKER_BATCH_SIZE=4
RERANKER_TOP_K=6
RERANKER_CANDIDATE_K=24
RERANKER_MAX_LENGTH=512
RERANKER_TIMEOUT_SECONDS=10
RERANKER_LOCAL_FILES_ONLY=true
RERANKER_MODEL_CACHE_PATH=./data/models
CLAIM_VALIDATION_ENABLED=true
RAG_DIAGNOSTICS_ENABLED=false

KEYWORD_RETRIEVAL_TOP_K=20
KEYWORD_RETRIEVAL_MAX_TOP_K=100
KEYWORD_MIN_RANK=0.0

HYBRID_RETRIEVAL_TOP_K=10
HYBRID_RETRIEVAL_MAX_TOP_K=50
HYBRID_CANDIDATE_MULTIPLIER=4
HYBRID_RRF_K=60
HYBRID_SEMANTIC_WEIGHT=1.0
HYBRID_KEYWORD_WEIGHT=1.0
HYBRID_SEMANTIC_MIN_RELEVANCE_SCORE=0.30
RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED=true
RAG_DETERMINISTIC_ROUTE_MODE=strict
RAG_DRAFT_DOCUMENT_POLICY=exclude
RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED=false
RAG_ANSWER_UNIT_GUARD_ENABLED=true
RAG_RESELECT_REQUIRES_STRONG_SUPPORT_ENABLED=false
RAG_PARTIAL_REFUSAL_NO_ANSWER_ENABLED=true
RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED=true
RAG_STRICT_OUTCOME_CUES_EXACT_ENABLED=false
RAG_REFUSAL_PHRASES_EXTENDED_ENABLED=false
RAG_QUESTION_HEAD_IN_EVIDENCE_ENABLED=false
RAG_QUESTION_EVIDENCE_SIMILARITY_ENABLED=false
RAG_QUESTION_EVIDENCE_MIN_SIMILARITY=0.85
RAG_RESPONSIVENESS_CHECK_ENABLED=true
RAG_RESPONSIVENESS_MIN_SIMILARITY=0.80
RAG_RESPONSIVENESS_BLOCK_TERMINAL_ENABLED=true
RAG_CONTENT_BLOCKS_TERMINAL_ENABLED=false
RAG_EXCERPT_FALLBACK_ENABLED=true
RAG_COMPOUND_PARTIAL_ANSWER_ENABLED=false
RAG_ANSWER_MODE=simple
RAG_SIMPLE_ABSENCE_SENTENCES_ENABLED=true
RAG_SIMPLE_SHORT_PROMPT_ENABLED=true
RAG_SIMPLE_RELAXED_RULES_ENABLED=true
RAG_SIMPLE_CLAIM_RELEVANCE_ENABLED=true
RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY=0.78
RAG_SIMPLE_QUESTION_LIST_SEGMENTS_ENABLED=true
RAG_SIMPLE_SUBJECT_BINDING_ENABLED=false
RAG_PROMPT_CHUNK_SELECTION=rrf
RAG_VALIDATOR_V2_ENABLED=false
RAG_ANSWER_PER_PART_ENABLED=false
RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED=false
RAG_POLARITY_TOPIC_SENTENCES_ENABLED=true
RAG_NUMBERS_QUESTION_PREMISE_ENABLED=true
RAG_QUESTION_PERSON_CUES_ENABLED=true
RAG_GROUNDING_WORD_PAIRS_ENABLED=true
RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=true
RAG_CLAIM_SOURCE_REBIND_ENABLED=true
RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=false
RAG_FOLLOW_UP_STRICT_CUES_ENABLED=true
RAG_CLARIFY_SUGGESTIONS_ENABLED=false
RAG_SIMPLE_PROMPT_SOURCES=5
RAG_SIMPLE_CHUNKS_PER_DOCUMENT=2
RAG_SIMPLE_RERANK_ENABLED=false
RAG_SIMPLE_RERANK_CANDIDATES=20
RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED=false
RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED=false
RAG_CHUNK_CONTEXT_HEADER_ENABLED=false
RAG_SIMPLE_CLAIM_CROSS_ENCODER_ENABLED=false
RAG_SIMPLE_CLAIM_CROSS_ENCODER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
RAG_SIMPLE_CLAIM_CROSS_ENCODER_MIN_SCORE=-4.2
RAG_NUMBER_NORMALIZATION_ENABLED=false
RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED=true
RAG_UNCITED_UNVERIFIED_ENABLED=true
RAG_COMPLETENESS_NUMBER_NORMALIZATION_ENABLED=true
RAG_KEEP_VALIDATED_FIRST_ANSWER_ENABLED=false
RAG_RETRY_MUST_KEEP_VALIDATED_VALUES_ENABLED=true
RAG_RESTORE_SOURCE_DIACRITICS_ENABLED=true
RAG_DEDUPE_CLAIM_ANSWERS_ENABLED=true
RAG_VERSION_AWARE_ENABLED=true
RAG_VERSION_COUNTERPART_ENABLED=false
RAG_VERSION_FILTER_IN_QUERY_ENABLED=false
RAG_ENDED_DOCUMENT_NOTE_ENABLED=false
```

Retrieval variable rules:

- `RETRIEVAL_TOP_K` is an integer greater than `0`.
- `RETRIEVAL_MAX_TOP_K` is an integer greater than `0`.
- `RETRIEVAL_TOP_K` must be less than or equal to `RETRIEVAL_MAX_TOP_K`.
- `MIN_RELEVANCE_SCORE` is a finite number in `[0.0, 1.0]`.
- `MIN_RELEVANCE_SCORE` uses cosine similarity derived as `1 - cosine_distance`.
- `RETRIEVAL_MAX_QUERY_CHARACTERS` is an integer greater than `0` and is reused by semantic, keyword, and hybrid retrieval.
  - It is also the longest chat question (SEC06-F2): a longer one gets `422 VALIDATION_ERROR` (`content`, `TOO_LONG`), not a cut search. `CHAT_MESSAGE_MAX_CHARACTERS` (12000) still bounds stored messages.
- `KEYWORD_RETRIEVAL_TOP_K` is an integer greater than `0`.
- `KEYWORD_RETRIEVAL_MAX_TOP_K` is an integer greater than `0`.
- `KEYWORD_RETRIEVAL_TOP_K` must be less than or equal to `KEYWORD_RETRIEVAL_MAX_TOP_K`.
- `KEYWORD_MIN_RANK` is a finite number greater than or equal to `0.0` and is compared to PostgreSQL `ts_rank_cd`.
- `HYBRID_RETRIEVAL_TOP_K` is an integer greater than `0`.
- `HYBRID_RETRIEVAL_MAX_TOP_K` is an integer greater than `0`.
- `HYBRID_RETRIEVAL_TOP_K` must be less than or equal to `HYBRID_RETRIEVAL_MAX_TOP_K`.
- `HYBRID_CANDIDATE_MULTIPLIER` is an integer greater than or equal to `1`.
- `HYBRID_RRF_K` is an integer greater than `0`.
- `HYBRID_SEMANTIC_WEIGHT` and `HYBRID_KEYWORD_WEIGHT` are finite numbers greater than or equal to `0.0`; they cannot both be `0.0`.
- `HYBRID_SEMANTIC_MIN_RELEVANCE_SCORE` is a finite number in `[0.0, 1.0]`.
- `RAG_SEMANTIC_EXACT_PERMITTED_KNN_ENABLED` (boolean, default `true` since PROMPT 3f, added in PROMPT 3e): semantic retrieval ranks every chunk the user may read exactly. Set `false` only to roll back to the statement the planner can serve through the HNSW index; that path applies permission and visibility after `hnsw.ef_search` candidates and can lose permitted chunks. See `docs/design/hnsw-permission-recall.md`, including the latency budget and the cells that are not verified yet.
- `RAG_DRAFT_DOCUMENT_POLICY` (`off` or `exclude`; default `exclude` since DEC-036, the owner's data policy; added 2026-11-18, DEC-033): what answers do with documents whose `lifecycle_status` is `DRAFT` (templates and drafts, set by the uploader or an admin).
  - `exclude`: none of their chunks enters retrieval, the retrieval supplements or the citation lookup. It acts only on documents marked `DRAFT`. A document uploaded before DEC-033 stays `ACTIVE` until an admin marks it.
  - `off`: they rank and answer like `ACTIVE` documents. This is the rollback.
  - Document management and permissions are the same either way.
- `EVAL_AS_OF_DATE` (date `YYYY-MM-DD`, default unset; added 2026-11-28, eval stacks only): the date retrieval ranks document versions by, instead of the database's current date (`app/retrieval/authority.py`).
  - Unset or blank: the system date, as before. The demo and every stack started from `.env.example` leave it unset, and `deploy/demo/check_profile.py` reports it as a difference when set.
  - Production refuses it at startup.
  - `scripts/eval/compose.corpus-v3-eval.yaml` sets it to 2026-12-15 for corpus v3 unless the environment gives another date.
  - `GET /health/ready` reports `retrieval_as_of_date` and `retrieval_as_of_source` (`EVAL_AS_OF_DATE` or `system`), and every eval run records them (`scripts/eval/reranker_check.py`).
  - It does nothing for documents without effective dates, such as corpus V2 and the RBAC fixtures.
  - Design: `docs/design/document-authority.md`.
- `RAG_VERSION_AWARE_ENABLED` (boolean, default `true` since DEC-050; `false` rolls back; DEC-047 version item, DEC-044, DEC-048, 2026-12-04). Simple path only:
  - **Source block:** a source with an effective date, or one of two versions (it supersedes or is superseded), shows its code, version, department (only DEPARTMENT-scoped documents have one), dates, and status on the reference date (`retrieval_as_of`). Any other source has no such line: it would say nothing about a version and only moves the prompt (REL-106, DEC-048).
  - **Two retrieved versions of one document:** only the one that applies stays. Only documents already retrieved for the user are compared.
  - **An answer that cites a document not yet in force** ends with the paragraph "Lưu ý: <mã> chưa có hiệu lực, áp dụng từ <ngày> [n].", where [n] is that document's citation (DEC-048).
  - **Eval:** `EVAL_VERSION_AWARE` in `scripts/eval/compose.uat-eval.yaml`, `true` by default; `false` measures the old behaviour.
- `RAG_VERSION_COUNTERPART_ENABLED` (boolean, default `false`, 2026-12-26; `docs/design/version-retrieval.md`, part 1). Simple path only, and only with `RAG_VERSION_AWARE_ENABLED=true`:
  - **The version that applies is looked up when retrieval missed it:** one more retrieval with the same question and permission filter, limited to that document. Its chunks take the places of the other versions' chunks.
  - **A whole chain is compared,** not only two versions that name each other: with 1.0 and 3.0 retrieved, 1.0 goes even when 2.0 was not retrieved.
  - **A version the user may not read is as if it had never existed:** nothing about it reaches the prompt, the answer, the logs or the metrics.
  - `enterprise_ai_rag_answer_branch_total` counts the lookups as `simple_version_counterpart`.
  - Changes no answer while it is off. Turning it on is a separate decision (DEC-026, DEC-027).
  - **Eval:** `EVAL_VERSION_COUNTERPART` in `scripts/eval/compose.uat-eval.yaml`, `false` by default; `true` measures the lookup.
- `RAG_VERSION_FILTER_IN_QUERY_ENABLED` (boolean, default `false`, 2026-12-31; `docs/design/version-retrieval.md`, part 4). Simple path only, and only with `RAG_VERSION_AWARE_ENABLED=true`:
  - **The versions that do not apply are left out inside both retrieval queries,** next to the permission filter, so they take no place among the candidates. One query before the retrieval reads the chains of versions.
  - **It does not lift a version that applies but ranks low.** `RAG_VERSION_COUNTERPART_ENABLED` has nothing to look up while this is on.
  - **A version the user may not read is as if it had never existed.** What is left out is neither logged nor counted.
  - **When the chains cannot be read,** the question fails as when its retrieval fails.
  - Changes no answer while it is off. Turning it on follows the rule in part 4, written before any measurement.
  - **Eval:** `EVAL_VERSION_FILTER_IN_QUERY` in `scripts/eval/compose.uat-eval.yaml`, `false` by default.
  - **Measured on 2027-01-01:** no question gained its passages, so it fails its rule and stays `false`.
- `RAG_ENDED_DOCUMENT_NOTE_ENABLED` (boolean, default `false`, 2027-01-01; `docs/design/version-retrieval.md`, "The note on a document that has ended"). Simple path only, and only with `RAG_VERSION_AWARE_ENABLED=true`:
  - **An answer that cites a document whose `effective_to` is before the reference date** (`retrieval_as_of`) ends with the sentence "Lưu ý: <mã> đã hết hiệu lực sau ngày <ngày> [n].", where [n] is that document's citation. On the last day itself there is no note.
  - **The backend adds it after the answer is validated.** The prompt is the same with the flag on or off.
  - **It never mentions a newer version,** whether or not the user may read one.
  - Changes no answer while it is off. Turning it on is a separate decision of the owner.
  - **Eval:** `EVAL_ENDED_DOCUMENT_NOTE` in `scripts/eval/compose.uat-eval.yaml`, `false` by default.
- `RAG_DETERMINISTIC_ROUTE_MODE` (`legacy`, `strict` or `off`; default `strict` since FIX 1, DEC-010; set `legacy` to roll back): the condition copier `_structured_condition_value_answer`, before and after the LLM. `strict` matches cues as whole words on text that keeps its diacritics and requires the chosen source span to share the question's topic. `off` removes this branch. The other deterministic branches are not affected.
- `RAG_REPAIR_AFTER_LLM_REFUSAL_ENABLED` (boolean, default `false` since DEC-011; FIX 2 group 1): `true` restores the old behaviour. `false` stops the deterministic repair once the LLM has refused in the request. A repair after the validator rejects an LLM answer still runs.
- `RAG_ANSWER_UNIT_GUARD_ENABLED` (boolean, default `true` since DEC-011; FIX 2 group 2): `false` restores the old behaviour. With `true`, "đồng ý" no longer makes a question a money question, and an answer to "bao nhiêu <unit>" must hold a number with that unit, on every route. An answer saying the documents do not specify the value is exempt.
- `RAG_RESELECT_REQUIRES_STRONG_SUPPORT_ENABLED` (boolean, default `false`; FIX 2 group 4a): when the validator rejects an answer on its cited source, the answer may move to another source only if that source holds it word for word or holds its exact number and unit. `enterprise_ai_rag_answer_branch_total` on `GET /metrics` counts, with the flag on or off, how often reselection ran on a rejected answer (`reselect_after_rejection`) and how often this flag would change its sources (`reselect_guard_would_change`).
- `RAG_PARTIAL_REFUSAL_NO_ANSWER_ENABLED` (boolean, default `true` since 2026-11-08; FIX 2b): `false` restores the old behaviour. On a question with one information need, an answer whose refusal sentence names question words that the rest of the answer does not mention becomes NO_ANSWER, wherever the refusal sits.
- `RAG_SHORT_ANSWER_QUESTION_TERMS_ENABLED` (boolean, default `true` since FIX 2d, DEC-013 batch on Actions; set `false` to roll back; FIX 2b): a short answer that the validator would accept for having little substance is rejected when the 15 words on each side of it cover less than 60% of the question's content words (question words such as "ai", "gì", "nào", "đâu", "bao nhiêu", "mấy", "khi nào", "tên gì", "thế nào", "ra sao", "vì sao" and the "có ... không" frame do not count), or when the answer is not in the source at all, so a rejected answer cannot move to a source that does not hold it. A one-word answer or a question with fewer than two content words outside the answer keeps the old behaviour.
- `RAG_STRICT_OUTCOME_CUES_EXACT_ENABLED` (boolean, default `false`; FIX 2b): in `strict` mode, the outcome cues of `_structured_condition_value_answer` match as whole words on text that keeps its diacritics, so "giám" no longer counts as "giảm".
- `RAG_REFUSAL_PHRASES_EXTENDED_ENABLED` (boolean, default `false`, stays off after its DEC-013 batch; FIX 3a M2): with `RAG_PARTIAL_REFUSAL_NO_ANSWER_ENABLED`, a refusal sentence is also recognised by grammar-built phrases (`không`/`chưa` + optional `được` + a verb of stating such as `nêu`, `đề cập`, `quy định`, `cụ thể hóa`; `không có thông tin`), in accented, generated unaccented and English forms (`not specified`, `does not mention`).
- `RAG_QUESTION_HEAD_IN_EVIDENCE_ENABLED` (boolean, default `false`, stays off: 47 UAT regressions; FIX 3a M1a): on a question with one information need, the most specific words of the phrase the question word attaches to (diacritics kept, classifiers dropped) must occur in the cited evidence; otherwise the answer becomes NO_ANSWER.
- `RAG_QUESTION_EVIDENCE_SIMILARITY_ENABLED` (boolean, default `false`, stays off: 43 UAT regressions; FIX 3a M1b) and `RAG_QUESTION_EVIDENCE_MIN_SIMILARITY` (float 0-1, default `0.85`, calibrated in `docs/eval/runs/fix3a-false-answers.md`): the e5 cosine between the question and the evidence sentence the answer rests on must reach the threshold; otherwise NO_ANSWER. Adds one query and one passage embedding per checked answer.
- `RAG_RESPONSIVENESS_CHECK_ENABLED` (boolean, default `true`) and `RAG_RESPONSIVENESS_MIN_SIMILARITY` (float 0-1, default `0.80`; FIX 4 (ii); on since the phase 1 final batch, 2026-11-15, together with `RAG_RESPONSIVENESS_BLOCK_TERMINAL_ENABLED`; t = 0.80 is the lowest cosine of every LLM draft of the 20 correct LLM-route UAT answers): the M1b check (e5 cosine between the question and the evidence sentence the answer rests on) applied to answers from the LLM path only, with its own threshold, calibrated on the LLM-route part of UAT (`docs/eval/runs/fix4-responsiveness.md`). Server-built answers are not checked. Every computed cosine, from either flag, is counted per 0.01 bucket and per route (`llm` for an LLM draft, `local` for a server-built candidate) as `enterprise_ai_rag_question_evidence_similarity_total{bucket,route}` on `GET /metrics`; the UAT runner records every LLM cosine of a case, intermediate drafts included, as `evidence_similarities`. M1b with `RAG_QUESTION_EVIDENCE_MIN_SIMILARITY=0.0` therefore measures without blocking.
- `RAG_RESPONSIVENESS_BLOCK_TERMINAL_ENABLED` (boolean, default `true` since 2026-11-15; variant (a)) and `RAG_CONTENT_BLOCKS_TERMINAL_ENABLED` (boolean, default `false`; variant (b)): a block on an answer the LLM wrote ends at NO_ANSWER instead of a regeneration or a server-built repair. (a) covers the responsiveness block only; (b) covers every content block: responsiveness, a claim not SUPPORTED (single or compound), a missing requested unit, completeness. Format errors (unparseable output, wrong citation markers, placeholders) are still retried, and a blocked server-built candidate never ends the answer. `terminal_block` on `enterprise_ai_rag_answer_branch_total` counts the stops. The inventory of retry sites is in `docs/design/pipeline-loss-fix-plan.md`.
- `RAG_EXCERPT_FALLBACK_ENABLED` (boolean, default `true` since the (iii) batch of 2026-11-14: one fewer false answer on the compound set, every other set identical; FIX 4 (iii)): the prompt keeps the query-focused excerpt of each chunk (`query_focused_excerpt`), but a source is given whole when its excerpt holds no content word of the question, or, for a compound question, has no evidence block for one of the claims. The validator sees the same text as the LLM. Each fallback is counted as `excerpt_fallback`.
- `RAG_COMPOUND_PARTIAL_ANSWER_ENABLED` (boolean, default `false`; FIX 4 (iv), DEC-021): when some claims of a compound question are validated and the others still fail after repair, the answer gives the validated parts and, for each other part, the fixed sentence "Chưa xác minh được từ tài liệu bạn được phép truy cập: <part>.", instead of refusing the whole question. Citations come only from the validated parts. With `RAG_CONTENT_BLOCKS_TERMINAL_ENABLED`, a part rejected for its content is not regenerated but goes into that sentence. Counted as `compound_partial_answer`. With `RAG_RESPONSIVENESS_CHECK_ENABLED` also on, every kept claim the LLM wrote must pass the responsiveness check against its own part (threshold `RAG_RESPONSIVENESS_MIN_SIMILARITY`); a claim that fails goes into the unverified sentence (`claim_unresponsive`), and when no claim passes the answer ends at NO_ANSWER without a retry.
- `RAG_ANSWER_MODE` (`legacy`, `simple` or `hybrid`; default `simple` since DEC-040, 2026-11-20, before that `legacy`; `legacy` with `LLM_OLLAMA_MODEL=qwen2.5:3b` is the rollback, `DEPLOYMENT.md` 3.3): `legacy` is the full pipeline. `simple` takes the hybrid retrieval (permission-filtered in SQL), the first 5 chunks with at most 2 per document, whole chunks in one prompt (plain text with inline `[SOURCE_n]` markers, "chưa xác minh được…" for missing parts (DEC-021), the question's language), then only citation validation and claim validation with normalized numbers; a failure is retried once with its reason, then NO_ANSWER. It skips the deterministic route, the low-alignment filter, the completeness and responsiveness checks and every repair after the LLM. Counters: `simple_retry`, `simple_no_answer_<reason>` (`docs/design/simple-answer-mode.md`). `hybrid` (kept behind the flag, **not recommended**, DEC-041: the route's false matches outside UAT give wrong values with citations): the legacy pipeline up to its deterministic route, under the same conditions; a question the route does not answer (no source, missing reason evidence, no route, or a route draft that is not ANSWERED) goes to the simple path, with the s1-s3 flags and the configured model. Every persisted answer also counts `answer_route_<route>` (`det_<builder>` before any LLM call, `repair_<builder>` after it, `llm_legacy`, `llm_simple`, `refusal_gate`), and with `RAG_DIAGNOSTICS_ENABLED` every no-answer diagnostic counts `no_answer_<reason>`; the eval runners read both per question.
- Simple-mode fixes s1-s3 (owner decision 2026-11-16; read by the simple path: `RAG_ANSWER_MODE=simple`, or `hybrid` when no route answers; all on by default since DEC-040, off before; `docs/design/simple-answer-mode.md`):
  - `RAG_SIMPLE_ABSENCE_SENTENCES_ENABLED` (boolean, s1): a sentence that names an unverified part ("chưa xác minh được", "không xác minh được", "could not be verified") is never a claim, with or without a marker; its marker is removed, and an answer made only of such sentences is NO_ANSWER. A marker written after a full stop belongs to that sentence. A sentence holding a number the question does not hold stays a claim.
  - `RAG_SIMPLE_SHORT_PROMPT_ENABLED` (boolean, s1): the prompt asks for one short sentence per point asked, each with its marker before the full stop in the first draft, and the unverified part named without a marker.
  - `RAG_SIMPLE_RELAXED_RULES_ENABLED` (boolean, s2): claim validation skips `_explicit_value_answer_is_subject_aligned` and the attendance, annual-leave and bereavement rules; the number/unit, polarity and evidence checks stay.
  - `RAG_SIMPLE_CLAIM_RELEVANCE_ENABLED` (boolean, s2) and `RAG_SIMPLE_CLAIM_RELEVANCE_MIN_SIMILARITY` (float, default `0.78`, calibrated on the dev sets 2026-11-16): each marked claim is compared (e5 cosine) through the source sentence it cites (the one sharing most words with it) with the question and each of its parts; a claim below the threshold is dropped, and none left ends at NO_ANSWER without a retry. Counters `simple_claim_irrelevant`, `simple_no_answer_claim_irrelevant`.
  - `RAG_SIMPLE_QUESTION_LIST_SEGMENTS_ENABLED` (boolean, s3): a whole question-list chunk counts in claim validation by its segments that are neither questions nor non-answer context, as a reference chunk already does.
  - `RAG_SIMPLE_SUBJECT_BINDING_ENABLED` (boolean, s4, 2026-11-16): each value in a claim (a number with the word after it) must sit in a cited sentence or table row that names the subject the question asks about, when another sentence or row with a value of the same kind does; a table row also carries the numbered heading above it, and each part of a two-part question is judged on its own. The answer need not repeat the subject. A failing claim is dropped; none left ends at NO_ANSWER without a retry. Counters `simple_claim_unbound`, `simple_no_answer_claim_unbound`.
  - `RAG_PROMPT_CHUNK_SELECTION` (`rrf` | `per_document_3` | `lexical`, default `rrf`, DEC-042 direction 2, 2026-11-23): which retrieved chunks the simple path puts in its prompt (5, in hybrid order). `rrf` keeps at most 2 per document; `per_document_3` allows 3; `lexical` keeps at most 2 but gives a document's places to its chunks with the most word overlap with the question. Only permission- and DRAFT-filtered hits are chosen from.
  - `RAG_VALIDATOR_V2_ENABLED` (boolean, default `false`, DEC-042 direction 1, 2026-11-23): simple path only. Corrects the claim validator rules that rejected right drafts in the 2026-11-22 diagnosis (passive-action and cue polarity, the scope of "cho người khác", a fixed benefit row, short Vietnamese syllables as grounding, a function word read as a unit), and checks each amount of money, number of days and rate of a claim: it must be in the cited chunk (both written one way), else the claim is rejected. A value of another row of the same chunk is not caught (DEC-042).
  - `RAG_ANSWER_PER_PART_ENABLED` (boolean, default `false`, Việc 8 proposal 1, 2026-12-07): a question that asks two or more things (its "và" clauses, its sentences ending in "?", or comma clauses that each ask) gets them listed after the question in both prompts, each to answer in its own sentence with its marker or to name as "Chưa xác minh được …: <part>". An absence sentence the validator keeps as a claim (it holds a number the question does not) counts as a claim, so the draft is retried for its marker instead of ending as `refusal_text`.
  - `RAG_POLARITY_EVIDENCE_SENTENCE_ENABLED` (boolean, default `false`, Việc 8 proposal 2b, 2026-12-07): the claim validator's polarity rule reads the cited sentence that supports the claim, not the whole chunk (the polarity piece of `RAG_VALIDATOR_V2_ENABLED` alone). Replayed on the recorded drafts, it also accepts a draft that states the value of another table row (`docs/eval/runs/viec8-accuracy.md`).
  - `RAG_POLARITY_TOPIC_SENTENCES_ENABLED` (boolean, default `true` since DEC-058, 2026-12-13; Việc 9, 2026-12-10): the claim validator's polarity rule reads only the evidence sentences that share a content word pair with the claim (a pair made only of polarity cue words and fillers does not count), so a cue about another topic in a wide chunk does not contradict the claim. Replayed offline it releases 3 right drafts per machine and no wrong one (`docs/eval/runs/viec9-verification-replay.md`).
  - `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` (boolean, default `true` since DEC-058, 2026-12-13; Việc 9, 2026-12-10): for a question that is not yes/no, a number with its unit (%, ngày, tháng, năm, giờ) that the claim repeats from the question is left out of the number check only when the question's number meets the condition the document states. The bounds are read from the evidence sentence that supports the claim (the one sharing most words with it), with the words "trên", "vượt", "hơn", "từ", "tối thiểu", "dưới", "tối đa", "không quá", "đến"; the number must meet every bound of its unit there ("trên 10%" lets 15% pass). A sentence with no bound of that unit ("bằng 10%", a bare "10%"), a bound the number does not meet ("tối đa 10%" for 15%), or a bound in another row of the chunk keeps the number checked, so an answer that repeats a false premise of the question is still blocked. A yes/no question keeps every number checked.
  - `RAG_QUESTION_PERSON_CUES_ENABLED` (boolean, default `true` since DEC-058, 2026-12-13; Việc 9, 2026-12-10): `analyze_question` decides whether a question asks for a person with "AI" in capitals read as the acronym (unless the whole question is in capitals) and punctuation read as a space, so a workflow cue right before "?" ("phê duyệt?") counts. Retrieval reads the analysis too, so this needs an end-to-end run before any default changes.
  - `RAG_GROUNDING_WORD_PAIRS_ENABLED` (boolean, default `true` since DEC-058, 2026-12-13; Việc 9, 2026-12-10): the grounded-signal piece of `RAG_VALIDATOR_V2_ENABLED` alone: two word pairs of a claim found in its evidence support it, when the claim negates as its supporting sentence does.
  - `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` (boolean, default `true` since rental 4, 2026-12-18; L17, 2026-12-13; DEC-059, DEC-065): the claim validator fails a claim when any number in it, compared by value with the unit ignored ("03" is 3), is in none of its cited sources. The number check alone fails a claim only when none of its numbers is there, so a supported part let an invented one through. List numbers ("1.", "2)"), citation labels, clock times and dates are not checked. A number the claim repeats from the question passes unless it falls outside the bounds of its unit ("tối đa", "không quá", "đến", "dưới", "trên", "vượt", "hơn", "từ", "tối thiểu", "ít nhất") in every cited sentence that states such bounds and shares a word pair with the question. All cited sentences are read, not only the supporting one. Two sentences are two bands: "đến 20%" and "trên 20%" both pass 25%. A failed claim blocks the whole answer: the claim retry runs, then the fixed no-answer.
  - `RAG_CLAIM_SOURCE_REBIND_ENABLED` (boolean, default `true` since 2026-12-18, after the owner read the moved citations; `false` gives the earlier validator; T23, DEC-060): in the simple path, a claim whose cited sources hold less than half of it (words and word pairs of its best passage) is cited to the retrieved source that holds at least 0.2 more and passes the claim validator alone. Only the citation marker moves. It runs before the relevance check and the claim validator, with no LLM call. Counted as `simple_claim_rebound` in the answer branches. Measured offline only (`docs/eval/runs/t23-claim-source-rebind.md`).
  - `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED` (boolean, default `false`, T07, 2026-12-18; DEC-061): in the simple path, a Vietnamese question typed with no diacritics at all gets them back before it is answered. Each word takes the form that fits best between its neighbours in the chunks the bare question retrieved (permission-filtered) and in a short list of everyday phrases; only marks are added. Retrieval then runs again with that question, and the prompt and the validators read it. The stored question stays as typed. A question with any diacritic, or an English one, is not touched and costs nothing. No LLM call; one more retrieval for a question without diacritics. Counted as `simple_question_diacritics_restored` in the answer branches. Retrieval is measured (`docs/eval/runs/t07-no-diacritics.md`), the answers are not yet.
  - `RAG_FOLLOW_UP_STRICT_CUES_ENABLED` (boolean, default `true` since 2026-12-18, after gate 2; `false` gives the earlier resolver; DEC-063): the follow-up resolver (`app/chat/follow_up_resolver.py`) compares words without their diacritics, so "hồ sơ", "hỗ trợ", "hệ thống", "làm thêm", "ít nhất" and "IT" looked like pronouns, and an unrelated question took the previous one's topic in their place. With the flag: "nó" and "họ" count only with their marks, and not at all in a question typed without diacritics; English pronouns count only in an English question; "When", "If", "Is it", "Are there" alone do not make a follow-up, and "Còn" must have its mark in a question that has diacritics; a question asked again resolves against the history before its first asking. Only questions that follow another in a session can change (`docs/design/session-context-analysis.md`).
  - `RAG_CLARIFY_SUGGESTIONS_ENABLED` (boolean, default `false`, 2026-12-19; T10, DEC-064): when the simple path refuses and retrieval found sections, the ASSISTANT message gets `suggestions`: up to four sections (the first heading of a retrieved chunk, one per document and heading, at most 80 characters) the user may ask about instead, each with the question it sends. Only chunks the permission filter let through are used, and on reload each option's document is checked again. Fewer than two options: none. `grounding_status` stays `NO_ANSWER`; no extra search or LLM call (`docs/design/clarifying-questions.md`).
  - Rental 3 (DEC-055, 2026-12-11): the four Việc 9 flags above are the final configuration for held-out v5, which set them explicitly. v5 ran on 2026-12-13 (DEC-057), and DEC-058 turned their defaults on. A stack that sets none of them, a cloud-eval `base` included, now runs with them; the four set to `false` give the earlier behaviour. Variants a, b and c below, `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` and `RAG_CHUNK_CONTEXT_HEADER_ENABLED` were measured and dropped, and stay off (`docs/ops/cloud-eval.md`, "Rental 3 result").
  - Việc 10, the simple path's retrieval, measured on a rented GPU (`docs/ops/cloud-eval.md`, "Rental 3"); the defaults are today's behaviour:
    - `RAG_SIMPLE_PROMPT_SOURCES` (integer 1-12, default `5`) and `RAG_SIMPLE_CHUNKS_PER_DOCUMENT` (integer 1-12, default `2`): the chunks the simple path puts in its prompt, in order, with at most that many from one document. `RAG_PROMPT_CHUNK_SELECTION=per_document_3` still allows at least 3. Variant (a) is 6 and 3.
    - `RAG_SIMPLE_RERANK_ENABLED` (boolean, default `false`) and `RAG_SIMPLE_RERANK_CANDIDATES` (integer 1-100, default `20`): the first candidates, after the version filter, are put in the order of the configured reranker (`RERANKER_PROVIDER`, `RERANKER_MODEL`: model score plus lexical alignment) before packing; the rest follow as they were. A reranker that fails or times out leaves the retrieval order. A measurement: DEC-025 (no cross-encoder in the pipeline) is unchanged.
    - `RAG_SIMPLE_RETRIEVE_PER_PART_ENABLED` (boolean, default `false`): a question with two or more information needs (`information_need_queries`) also retrieves each need alone, for the same user and so with the same permission filter; the lists are merged by rank (each list's first hit, then each one's second, each chunk once) before the version filter and packing. A need whose retrieval fails is left out.
  - `RAG_SIMPLE_COMPLETENESS_RETRY_ENABLED` (boolean, default `false`, generation layer, 2026-12-10, `docs/eval/runs/generation-layer-rental2.md`): an answer the simple path has accepted is checked, without the LLM, for four gaps (`app/chat/answer_completeness.py`): a question that only asks yes or no whose answer does not open with "Có"/"Không"; a number or time asked for and none given or named as unverified; a part named as unverified that a source shares at least two content words with; a value of the same kind (a time, a number with its unit, a bound such as "dưới 2") left out of the source sentence a stated value comes from. With a gap, the LLM writes one more draft, shown the first and told what may be missing. That draft goes through the same validation and replaces the first only if it passes, still states every number of the first, and adds only numbers a source writes; otherwise, or when the call fails, the first answer stays. At most one more LLM call per question. Branch counters `simple_completeness_retry` and `simple_completeness_used`. Not measured end to end yet.
  - `RAG_CHUNK_CONTEXT_HEADER_ENABLED` (boolean, default `false`, phase C, 2026-12-10, read by the worker at ingestion): each chunk is embedded with a first line "<document code> | <title> | <section>" (`app/document_processing/chunk_headers.py`). The section is the chunk's first line when that is a heading ("Điều 12. …", "Chương II …", "4.3. …" with a capitalized name, at most 80 characters), else the last heading of an earlier chunk; a table row chunk takes its parent's. Only the vector changes: the stored chunk text, keyword search, prompts and citations are unchanged. It applies to documents processed after it is set, so a corpus is measured ingested again (`vm.sh headers`). Known limit: a short numbered list line that starts with a capital counts as a heading.
  - `RAG_SIMPLE_CLAIM_CROSS_ENCODER_ENABLED` (boolean, s5, 2026-11-16, DEC-027), `RAG_SIMPLE_CLAIM_CROSS_ENCODER_MODEL` (string) and `RAG_SIMPLE_CLAIM_CROSS_ENCODER_MIN_SCORE` (float, raw logit, default `-4.2`, calibrated on the dev sets 2026-11-16): the per-claim relevance check scores (question or part, cited sentence) with this cross-encoder instead of e5, and takes its threshold. The model is loaded on first use from `RERANKER_MODEL_CACHE_PATH` with the `RERANKER_DEVICE`, `RERANKER_BATCH_SIZE`, `RERANKER_MAX_LENGTH`, `RERANKER_TIMEOUT_SECONDS` and `RERANKER_LOCAL_FILES_ONLY` settings; a claim it cannot score is kept. The reranker itself stays without a cross-encoder (DEC-025).
- `RAG_NUMBER_NORMALIZATION_ENABLED` (boolean, default `false`, stays off: 0 cases changed in its DEC-013 batch; FIX 3c F): the validator compares numbers once each is written one way: leading zeros dropped (`01` = `1`), thousands separators removed (`1.200.000` = `1200000`), a decimal comma read as a point, scale words applied (`1,2 triệu` = `1.200.000`, `300 nghìn`, `tỷ`, `million`), and `đ`/`đồng`/`VND`/`₫` treated as one unit. A period after the unit (`/năm`, `mỗi năm`) is not compared.
- `RAG_UNITLESS_EVIDENCE_NUMBERS_ENABLED` (boolean, default `true` since 2026-12-03, DEC-045; added 2026-11-29, `docs/design/unitless-evidence-numbers.md`): the simple mode number check (its normalized comparison) as follows.
  - A number's unit is only a real unit (money, %, days, weeks, months, years, hours, minutes, seconds, times, people, kg, tonnes, km, litres), not any word after it.
  - A claim's value is supported when the source writes it with the same unit or with no unit, as in a table whose unit is in its header.
  - It still contradicts when no value of the claim is supported, or when every value the claim gives with a unit is missing from the source.
  - Eval: `EVAL_UNITLESS_NUMBERS` in `scripts/eval/compose.uat-eval.yaml`, `true` by default; `false` measures the old behaviour.
- `RAG_UNCITED_UNVERIFIED_ENABLED` (boolean, default `true` since DEC-050; `false` rolls back; DEC-048 item 1, 2026-12-04, `docs/design/verified-label-and-attribution.md`):
  - In the segments of an answer, a sentence without a citation is "unverified" instead of "verified". A sentence that names an unverified part stays "unverified" as before.
  - Only the label changes: the answer text, its citations and its status do not. A sentence whose marker ends the next sentence ("A. B [1]") is labelled "unverified".
  - Eval: `EVAL_UNCITED_UNVERIFIED` in `scripts/eval/compose.uat-eval.yaml`, `true` by default; `false` measures the old behaviour.
- FIX 4 (i), the retry forced by the completeness checks (all boolean; measured in one batch per set, `docs/eval/runs/fix4-completeness.md`):
  - `RAG_COMPLETENESS_NUMBER_NORMALIZATION_ENABLED` (default `true` since the c1+c3 batch of 2026-11-14: with the retry flag on, it fixes FR2-E01 and changes nothing else): in the numeric-unit check a thousands-grouped number (`2.500 kg`) is one number when the sources hold that value, not `2` and `500`.
  - `RAG_KEEP_VALIDATED_FIRST_ANSWER_ENABLED` (default `false`; adds a false answer on `false_refusal_dev_v1`, FR-A10): when the first answer passed citation and claim validation and was rejected only for its form (yes/no polarity, quantity number, numeric unit), and the retry fails, refuses or is still incomplete, the first answer is returned instead of NO_ANSWER. Content reasons (mismatched rows, missing names, placeholders) are not covered.
  - `RAG_RETRY_MUST_KEEP_VALIDATED_VALUES_ENABLED` (default `true` since the FIX 4 batch: fixes one wrong answer, FR2-L03, worse nowhere): a retry that passes the checks but shares no value with the validated first answer and cites other chunks does not replace it.
- `RAG_RESTORE_SOURCE_DIACRITICS_ENABLED` (boolean, default `true`; D2 display fix): an answer the server builds itself (`local-structured-value-repair`) copies its values from accent-folded source text, so it showed `40 gio/tuan` or `10 ngay lam viec`. With the flag on, every run of unaccented words in that answer that occurs in a cited source is written as the source writes it (`40 giờ/tuần`); a word the sources spell two ways (`năm`, `Nam`) is left as it is. Wording only: status and citations do not change. `false` restores the old output and is the baseline of the D2 batch (`EVAL_SOURCE_DIACRITICS=false`).
- `RAG_DEDUPE_CLAIM_ANSWERS_ENABLED` (boolean, default `true`; D2 display fix): a question split into sub-claims is answered by joining the validated sub-claim answers. When the answer to an earlier sub-claim already covers a later one, the later answer restated it ("…phải tự trả lệ phí 500.000 đồng/lần. Học viên phải tự trả lệ phí 500.000 đồng/lần từ lần thứ hai"). With the flag on, a sub-claim answer of at least 5 words is left out of the text when its citations all appear in an earlier kept answer and each of its clauses is a clause of that answer with words only inserted, never substituted: an inserted run sits between two words the earlier clause has side by side (or before its first / after its last word), holds no number and no negation, and at most one inserted word is new to the earlier answer ("tự trả phí" / "tự trả lệ phí"). Words keep their diacritics, so the same words about another subject ("Phòng Kế toán … 03 ngày" against "phòng Kho … 03 ngày") are kept. DEC-023. The citations stay the union of every sub-claim. `false` is the batch baseline (`EVAL_DEDUPE_CLAIMS=false`).
- Hybrid RRF scores are ranking scores, not probabilities.
- These retrieval values are not secrets.
- `RERANKER_ENABLED` enables the document/chunk reranking layer after hybrid retrieval and before final context packing.
- `RERANKER_PROVIDER` accepts `heuristic` (default since DEC-025: lexical alignment, `reranker_mode=lexical_fallback`, no model loaded) or `sentence_transformers` (the local cross-encoder of ADR 0004 option (a); falls back safely to heuristic alignment if the model is unavailable, and only then logs `RERANKER_FALLBACK_ACTIVE`).
- `RERANKER_MODEL` (used only with `RERANKER_PROVIDER=sentence_transformers`) defaults to `BAAI/bge-reranker-v2-m3`; keep `RERANKER_LOCAL_FILES_ONLY=true` unless the model has been intentionally provisioned.
- `RERANKER_CANDIDATE_K` controls how many hybrid candidates are reranked; `RERANKER_TOP_K` controls the final high-confidence source count. `RERANKER_TIMEOUT_SECONDS` bounds reranker latency before fallback.
- `RERANKER_TIMEOUT_SECONDS`: a rerank over this limit falls back for that request only (`RERANKER_TIMEOUT`). Only a failed model load keeps the fallback on.
- `EVAL_EXPECTED_RERANKER_MODE` (eval scripts only): the `reranker_mode` a run expects. `scripts/eval/reranker_check.py` defaults to `cross_encoder`; `run_uat.sh` and `run_heldout.sh` default to `lexical_fallback`.
- `EVAL_ALLOW_RERANKER_FALLBACK` (eval scripts only): when set, they pass `--allow-reranker-fallback`.
- `RERANKER_TOP_K <= RERANKER_CANDIDATE_K <= HYBRID_RETRIEVAL_MAX_TOP_K`.
- `CLAIM_VALIDATION_ENABLED` enables local claim/evidence consistency checks after citation validation.
- `RAG_DIAGNOSTICS_ENABLED` enables safe development diagnostics without full prompts, full documents, or chat histories; keep disabled in production unless explicitly debugging.


## Web Search

```text
WEB_SEARCH_ENABLED=false
WEB_SEARCH_MODE=internal_only
WEB_SEARCH_PROVIDER=mock
WEB_SEARCH_MAX_RESULTS=3
WEB_SEARCH_TIMEOUT_SECONDS=5
WEB_SEARCH_MAX_CONTENT_LENGTH=2000
WEB_SEARCH_ALLOW_EXTERNAL=false
WEB_SEARCH_USER_AGENT=EnterpriseAIKnowledgeAssistant/1.0
WEB_SEARCH_MAX_RETRIES=1
WEB_SEARCH_RETRY_BACKOFF_SECONDS=0.5
WEB_SEARCH_BING_ENDPOINT=https://api.bing.microsoft.com/v7.0/search
WEB_SEARCH_BING_API_KEY=
WEB_SEARCH_DUCKDUCKGO_ENDPOINT=https://api.duckduckgo.com/
WEB_SEARCH_GOOGLE_ENDPOINT=https://www.googleapis.com/customsearch/v1
WEB_SEARCH_GOOGLE_API_KEY=
WEB_SEARCH_GOOGLE_CX=
```

Web search variable rules:

- `WEB_SEARCH_ENABLED=false` preserves internal-only RAG behavior.
- `WEB_SEARCH_MODE` accepts `internal_only`, `hybrid`, or `web_only`.
- `WEB_SEARCH_PROVIDER` accepts `mock`, `bing`, `duckduckgo`, or `google_custom_search`.
- `WEB_SEARCH_ALLOW_EXTERNAL=false` blocks real external provider calls. The mock provider remains usable for local tests.
- `WEB_SEARCH_MAX_RESULTS`, timeout, retry, backoff, and content-length values are bounded by settings validation.
- Bing and Google Custom Search credentials are required only when their provider is selected, web search is enabled, and external calls are allowed.
- Provider endpoints must be absolute `http` or `https` URLs without credentials, query strings, or fragments. Production remote endpoints must use HTTPS.
- Provider API keys are secrets and must not be committed, logged, or returned by API responses.

## LLM

TASK-026 supports these provider names:

```text
openai_compatible
azure_openai
gemini
anthropic
ollama
lm_studio
openrouter
```

OpenAI-compatible providers share one adapter. This includes OpenAI, OpenRouter, Ollama's OpenAI endpoint, LM Studio's OpenAI endpoint, and custom enterprise gateways. Azure OpenAI, Gemini, and Anthropic use provider-specific adapters.

Common settings:

```text
LLM_ENABLED=false
LLM_PROVIDER=openai_compatible
LLM_MODEL=
LLM_TIMEOUT_SECONDS=30
LLM_STREAM_HEARTBEAT_SECONDS=15
LLM_STREAM_MAX_DURATION_SECONDS=120
LLM_MAX_RETRIES=2
LLM_RETRY_BACKOFF_SECONDS=1
LLM_TEMPERATURE=0.0
LLM_SEED=
LLM_MAX_OUTPUT_TOKENS=1024
LLM_CONTEXT_WINDOW=8192
LLM_PROMPT_TRUNCATION_GUARD_ENABLED=false
LLM_TOKEN_ESTIMATE_RATIO=0.99
LLM_NO_ANSWER_SENTINEL=__NO_ANSWER__
```

OpenAI-compatible:

```text
LLM_OPENAI_BASE_URL=
LLM_OPENAI_API_KEY=
```

`LLM_BASE_URL` and `LLM_API_KEY` remain backward-compatible aliases for the OpenAI-compatible provider.

Use `LLM_MODEL` for the common model setting. `LLM_MODEL_NAME` is not read by the backend settings.

Remote OpenAI-compatible endpoints require `LLM_OPENAI_API_KEY`; local endpoints such as `localhost`, `127.0.0.1`, `::1`, and `host.docker.internal` may leave it empty.

Azure OpenAI:

```text
LLM_AZURE_ENDPOINT=
LLM_AZURE_API_KEY=
LLM_AZURE_DEPLOYMENT=
LLM_AZURE_API_VERSION=
```

Google Gemini:

```text
LLM_GEMINI_API_KEY=
LLM_GEMINI_MODEL=
LLM_GEMINI_BASE_URL=https://generativelanguage.googleapis.com
```

Anthropic Claude:

```text
LLM_ANTHROPIC_API_KEY=
LLM_ANTHROPIC_MODEL=
LLM_ANTHROPIC_VERSION=2023-06-01
LLM_ANTHROPIC_BASE_URL=https://api.anthropic.com
```

Local Ollama:

```text
LLM_PROVIDER=ollama
LLM_OLLAMA_BASE_URL=http://host.docker.internal:11434
LLM_OLLAMA_MODEL=<local-model>
```

The default model is `qwen3.5-text:4b` on an NVIDIA GPU with at least 4 GB VRAM, with `LLM_TIMEOUT_SECONDS=90` (600 on a CPU-only host); `qwen2.5:3b` with `RAG_ANSWER_MODE=legacy` is the rollback (DEC-040, `DEPLOYMENT.md` 3.3).

Local LM Studio:

```text
LLM_PROVIDER=lm_studio
LLM_LM_STUDIO_BASE_URL=http://host.docker.internal:1234/v1
LLM_LM_STUDIO_MODEL=<local-model>
```

OpenRouter:

```text
LLM_PROVIDER=openrouter
LLM_OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
LLM_OPENROUTER_API_KEY=
LLM_OPENROUTER_MODEL=<provider/model>
```

Validation rules:

- `LLM_ENABLED=false` requires no provider key, model, endpoint, or network access.
- Only the selected enabled provider requires its provider-specific configuration.
- Selected remote OpenAI-compatible providers require an API key; selected local OpenAI-compatible providers may omit it.
- Unselected provider settings may remain empty.
- Provider API keys are `SecretStr` values and are hidden from `repr`, logs, and validation errors.
- Base URLs must be absolute `http` or `https` URLs with no embedded credentials, query, fragment, or query-based API key.
- Remote production provider URLs must use `https`; `http` is allowed only for local development providers such as `localhost`, `127.0.0.1`, `::1`, and `host.docker.internal`.
- Provider calls use explicit connect/read/write/pool timeouts, a bounded connection pool, bounded retries, and retry backoff.
- `LLM_SEED` (optional non-negative integer, empty means unset, added in PROMPT 3f) is sent as the OpenAI-compatible `seed` field by the openai_compatible, ollama, lm_studio and openrouter adapters. For Ollama it is also placed in `options.seed`. The Azure, Gemini and Anthropic adapters do not send it. Ollama 0.40.13 honors the top-level `seed` on `/v1/chat/completions` and ignores `options` there (checked 2026-10-31). **Production recommendation:** keep `LLM_TEMPERATURE=0.0` and set a fixed `LLM_SEED`, so answers can be replayed for audits and incident reviews. A seed costs nothing at temperature 0. It does not remove the difference between the first request after a model load and later requests; the eval harness handles that with a warm-up. The code default stays unset so providers that reject the field keep working.
- `LLM_CONTEXT_WINDOW` (integer >= 1024, default 8192, added in PROMPT 3g) is the context length the LLM server really runs with. For Ollama this is `OLLAMA_CONTEXT_LENGTH` on the server. After every grounded-answer LLM call, a response whose `usage.prompt_tokens` is at least `LLM_CONTEXT_WINDOW - LLM_MAX_OUTPUT_TOKENS`, or that has no usage, logs a content-free WARNING `error_code=LLM_PROMPT_POSSIBLY_TRUNCATED`.
- `LLM_PROMPT_TRUNCATION_GUARD_ENABLED` (boolean, default `false`, added in PROMPT 3g, extended in PROMPT 4 item 0b): when `true`, the guard ends the answer with the fixed no-answer and no citations (1) **before sending**, when the estimated prompt plus `LLM_MAX_OUTPUT_TOKENS` exceeds `LLM_CONTEXT_WINDOW` (logged as `LLM_PROMPT_BUDGET_EXCEEDED`; the request is not sent), and (2) after a response with usage at or above `LLM_CONTEXT_WINDOW - LLM_MAX_OUTPUT_TOKENS` or without usage. With the flag off, both cases are logged only. In addition, a response whose `usage.prompt_tokens` is below 0.7 x the estimate logs `LLM_PROMPT_POSSIBLY_TRUNCATED` with `reason=USAGE_BELOW_ESTIMATE`. This is log-only even with the flag on. It is the signature of Ollama 0.40.13 cutting a prompt to about half its context and reporting the shortened count (2050 at 4096, 4098 at 8192), which the usage threshold alone cannot see. All guard logs carry counts only, never prompt or answer text.
- `LLM_TOKEN_ESTIMATE_RATIO` (float, 0 < x <= 4, default `0.99`, added in PROMPT 4 item 0b): estimated provider prompt tokens = ceil(ratio x the sum of the `TOKENIZER_ENCODING_NAME` (tiktoken `cl100k_base`) counts of the message contents). Calibrated on the 36 LLM calls of a UAT Q001-Q100 run against Ollama 0.40.13 `qwen2.5:3b`; all 36 had the same case order and `prompt_tokens` as the PROMPT 3g measurement. Ollama/tiktoken was 0.779 to 0.985 (median 0.897, mean 0.898, stdev 0.053). The default 0.99 is the maximum rounded up, so no measured call is under-estimated. With it the estimate is 0.5% to 27.1% above the real count (mean 10.7%, at most 805 tokens), and the lowest real/estimate share is 0.787, above the 0.7 truncation signal. Recalibrate when the model or tokenizer changes (`scripts/eval/ollama_usage_proxy.py --tiktoken-encoding`).
- `LLM_OLLAMA_NUM_CTX` and `LLM_OLLAMA_KEEP_ALIVE` are sent with every Ollama request. Ollama's `/v1` endpoint ignores `options`, so `num_ctx` has **no effect**. **Server-side requirement:** set `OLLAMA_CONTEXT_LENGTH` on the Ollama server, at least `LLM_CONTEXT_WINDOW`, and restart Ollama (`DEPLOYMENT.md` section 3.1). Without it the server default (4096 on Ollama 0.40.13) applies, and longer prompts lose their beginning, including the system instructions, without any error.
- **Also on the Ollama server:** `LLAMA_ARG_CACHE_RAM=2048` caps llama-server's prompt cache, which otherwise grows to 8 GiB of host RAM (DEC-029, `DEPLOYMENT.md` section 3.2). It is not read by the app.
- Chat SSE uses `LLM_STREAM_HEARTBEAT_SECONDS` for empty heartbeat events and `LLM_STREAM_MAX_DURATION_SECONDS` as the total bounded stream duration. Heartbeats do not extend the maximum duration.
- The app does not call an LLM at import, migration, startup, liveness, or readiness by default.
- The app does not add an Ollama, LM Studio, or other LLM container to Compose in TASK-026.

Privacy and data residency:

- Enabling an external provider sends selected prompt messages and selected retrieved context to that provider.
- Configure providers only after approving data residency, contractual, and compliance requirements.
- Do not log prompts, retrieved context, user questions, provider responses, document text, citation excerpts, API keys, authorization headers, request bodies, or response bodies.
- Cost estimation is not implemented in TASK-026; analytics and cost dashboards belong to TASK-032.

Fallback policy:

- Runtime fallback is not implemented in TASK-026.
- No automatic provider failover occurs by default because it can duplicate cost, change data residency, and produce non-deterministic answers.
- Future fallback must be explicitly enabled and tested before sending data to another provider.

## CORS

```text
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
CORS_ALLOW_CREDENTIALS=true
CORS_ALLOWED_METHODS=GET,POST,PUT,PATCH,DELETE,OPTIONS
CORS_ALLOWED_HEADERS=Authorization,Content-Type,Accept,Origin
```

## Frontend nginx (`deploy/frontend`)

```text
FRONTEND_SERVER_NAMES=
```

- `FRONTEND_SERVER_NAMES` (string, space-separated host names, default empty; 2026-11-28, TC-SEC-08): environment of the frontend container of `deploy/frontend/Dockerfile`.
  - Its nginx answers `localhost`, `127.0.0.1` and these names.
  - Any other `Host` header gets no answer (444).
  - Each name must also be in the API's `TRUSTED_HOSTS`.

## Logging

```text
LOG_LEVEL=INFO
LOG_FORMAT=json
```

## Rules

- `.env.example` contains keys but no real secrets.
- Production must not use placeholder secrets.
- Production must set `APP_DEBUG=false`.
- The application validates required config on startup.
- Do not log `SECRET_KEY`, passwords, access tokens, refresh tokens, or token hashes.

## TASK-015 environment groups

The end-to-end pipeline uses the existing environment variable groups:

- Storage: `STORAGE_BACKEND`, `LOCAL_STORAGE_PATH`, upload size and chunk-size limits.
- Celery: Redis broker/backend URLs, queue names, retry count, backoff, `acks_late`, and worker prefetch settings.
- PDF extraction: page limit, usable-character threshold, and text sorting.
- Chunking: tokenizer encoding, target/max/min tokens, and overlap.
- Embeddings: provider, model name, model revision, dimensions, device, batch size, normalization, prefixes, local-files-only, and model cache path.

TASK-015 adds no new secret variables and no search or LLM variables.

## TASK-029 conversation memory settings

| Variable | Default | Type | Notes |
| --- | --- | --- | --- |
| `CHAT_HISTORY_MAX_MESSAGES` | `10` | integer | Maximum number of recent same-session USER, ASSISTANT, and internal SYSTEM messages selected for conversation memory. `0` disables memory selection. Not a secret. |
| `CHAT_HISTORY_MAX_TOKENS` | `1200` | integer | Maximum estimated token budget for formatted conversation history. `0` disables memory selection. Not a secret. |
| `CHAT_CONTEXT_MAX_TOKENS` | `6000` | positive integer | Total prompt context budget used when selecting retrieved chunks after system prompt, conversation history, and current question are counted. Not a secret. |

Conversation memory is same-session only and does not add a new database table, Redis cache, vector memory, or summary memory. Formatted prompts and formatted conversation history are not persisted.

## TASK-020 citation settings

| Variable | Default | Type | Notes |
| --- | --- | --- | --- |
| `CITATION_EXCERPT_MAX_CHARACTERS` | `500` | positive integer | Maximum length of server-generated citation excerpts. Not a secret. |
| `CITATION_MAX_SOURCES_PER_ANSWER` | `8` | positive integer | Maximum number of source markers/citations accepted for one answer. Must be less than or equal to `CHAT_RETRIEVAL_TOP_K`. Not a secret. |

Validation rules:

- `CITATION_EXCERPT_MAX_CHARACTERS > 0`.
- `CITATION_MAX_SOURCES_PER_ANSWER > 0`.
- `CITATION_MAX_SOURCES_PER_ANSWER <= CHAT_RETRIEVAL_TOP_K`.

## TASK-021 feedback settings

| Variable | Default | Type | Notes |
| --- | --- | --- | --- |
| `FEEDBACK_REASON_MAX_CHARACTERS` | `1000` | integer | Maximum accepted feedback reason length. Must be between `1` and `1000`. Not a secret. |
| `FEEDBACK_REPORT_PAGE_SIZE` | `20` | positive integer | Default page size for `GET /feedback`. Not a secret. |
| `FEEDBACK_REPORT_MAX_PAGE_SIZE` | `100` | positive integer | Maximum page size for `GET /feedback`. Must be greater than or equal to `FEEDBACK_REPORT_PAGE_SIZE`. Not a secret. |

Validation rules:

- `1 <= FEEDBACK_REASON_MAX_CHARACTERS <= 1000`.
- `FEEDBACK_REPORT_PAGE_SIZE > 0`.
- `FEEDBACK_REPORT_MAX_PAGE_SIZE > 0`.
- `FEEDBACK_REPORT_PAGE_SIZE <= FEEDBACK_REPORT_MAX_PAGE_SIZE`.

## TASK-022 audit settings

| Variable | Default | Type | Notes |
| --- | --- | --- | --- |
| `AUDIT_REPORT_PAGE_SIZE` | `50` | positive integer | Default page size for `GET /audit-logs`. Not a secret. |
| `AUDIT_REPORT_MAX_PAGE_SIZE` | `200` | positive integer | Maximum page size for `GET /audit-logs`. Must be greater than or equal to `AUDIT_REPORT_PAGE_SIZE`. Not a secret. |
| `AUDIT_METADATA_MAX_LENGTH` | `2000` | positive integer | Maximum serialized sanitized audit metadata length. Not a secret. |
| `AUDIT_ERROR_CODE_MAX_LENGTH` | `100` | positive integer | Maximum sanitized audit error-code length. Not a secret. |
| `AUDIT_TARGET_TYPE_MAX_LENGTH` | `64` | positive integer | Maximum audit target-type length. Not a secret. |

Validation rules:

- `AUDIT_REPORT_PAGE_SIZE > 0`.
- `AUDIT_REPORT_MAX_PAGE_SIZE > 0`.
- `AUDIT_REPORT_PAGE_SIZE <= AUDIT_REPORT_MAX_PAGE_SIZE`.
- `AUDIT_METADATA_MAX_LENGTH > 0`.
- `AUDIT_ERROR_CODE_MAX_LENGTH > 0`.
- `AUDIT_TARGET_TYPE_MAX_LENGTH > 0`.

TASK-022 does not add SIEM, export, signing, retention, Kafka, Redis, webhook, or Celery audit variables.


## TASK-023 Docker Compose overrides

The host `.env.example` keeps developer-friendly host values such as `localhost:55432` for PostgreSQL and `localhost:6379` for Redis. Compose overrides these inside application containers:

```text
DATABASE_URL=postgresql+asyncpg://<user>:<password>@postgres:5432/<db>
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
LOCAL_STORAGE_PATH=/app/data/uploads
EMBEDDING_MODEL_CACHE_PATH=/app/data/models
HF_HOME=/app/data/models/huggingface
SENTENCE_TRANSFORMERS_HOME=/app/data/models/sentence-transformers
LLM_ENABLED=false
```

Docker variable rules:

- Do not replace container service names with `localhost` inside API, worker, or migration containers.
- Do not put real production secrets in `.env.example`.
- Do not bake `.env`, uploads, or model cache into Docker images.
- API and worker must mount the same upload and model-cache named volumes.
- If a host OpenAI-compatible LLM is used during local development, set `LLM_OPENAI_BASE_URL=http://host.docker.internal:<port>/v1` in `.env` and set `LLM_ENABLED=true`. For Ollama or LM Studio, set `LLM_PROVIDER=ollama` or `LLM_PROVIDER=lm_studio` and use the provider-specific base URL/model variables.
- The default Compose stack does not run or depend on an LLM container.

## TASK-025 hardening settings

```text
TRUSTED_HOSTS=localhost,127.0.0.1
MAX_REQUEST_BODY_BYTES=26214400
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
DB_POOL_TIMEOUT_SECONDS=30
DB_POOL_RECYCLE_SECONDS=1800
DB_CONNECT_TIMEOUT_SECONDS=10
REDIS_CONNECT_TIMEOUT_SECONDS=5
REDIS_SOCKET_TIMEOUT_SECONDS=5
REDIS_HEALTH_CHECK_INTERVAL_SECONDS=30
RATE_LIMIT_ENABLED=true
RATE_LIMIT_LOGIN_REQUESTS=5
RATE_LIMIT_LOGIN_WINDOW_SECONDS=60
RATE_LIMIT_REFRESH_REQUESTS=10
RATE_LIMIT_REFRESH_WINDOW_SECONDS=60
RATE_LIMIT_CHAT_REQUESTS=20
RATE_LIMIT_CHAT_WINDOW_SECONDS=60
RATE_LIMIT_UPLOAD_REQUESTS=10
RATE_LIMIT_UPLOAD_WINDOW_SECONDS=300
RATE_LIMIT_FEEDBACK_REQUESTS=30
RATE_LIMIT_FEEDBACK_WINDOW_SECONDS=60
CELERY_TASK_SOFT_TIME_LIMIT_SECONDS=300
CELERY_TASK_TIME_LIMIT_SECONDS=360
DOCUMENT_STUCK_MARGIN_SECONDS=300
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP=true
```

Production rules:

- `APP_ENV` must be one of `development`, `test`, or `production`.
- Production rejects `APP_DEBUG=true` or `DEBUG=true`.
- Production rejects placeholder `SECRET_KEY` values such as `changeme`, `secret`, `development-secret`, `replace-me`, and `.env.example` placeholders.
- Production `DATABASE_URL` must include a non-placeholder password. Error messages do not print the URL or password.
- Production rejects wildcard trusted hosts and wildcard CORS origins with credentials.
- `CORS_ALLOWED_ORIGINS` entries must be http(s) origins only, without path, query, fragment, or credentials.
- `TRUSTED_HOSTS` entries are hostnames/IPs only; forwarded host headers are not trusted.
- `MAX_REQUEST_BODY_BYTES` is the API's body limit for every request, but never below `MAX_UPLOAD_SIZE_MB` plus 1 MiB (BR-19, 2026-12-19): a multipart body is larger than its file, and a file of exactly the upload limit must reach the upload's own check. Nginx's `client_max_body_size` is 26m for the same reason.
- LLM API key is required only when the selected enabled provider requires one. The local OpenAI-compatible provider may be used without a key.
- `DOCUMENT_STUCK_MARGIN_SECONDS` (at least 60, default 300, 2026-12-25) is added to `CELERY_TASK_TIME_LIMIT_SECONDS`: a document that sits in `UPLOADED` or `PROCESSING` for longer than the sum is stuck, and the worker's sweep recovers it (`DOCUMENT_PROCESSING.md`, "Stuck documents").
- `API_DOCS_ENABLED=false` disables `/docs`, `/redoc`, and `/openapi.json` while health and API routes stay available.



## Frontend

```text
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_APP_NAME=Enterprise AI Knowledge Assistant
FRONTEND_PORT=5173
```

Frontend variable rules:

- `VITE_API_BASE_URL` is the browser-visible API origin and must point to the public API URL reachable from the user's browser.
- `VITE_APP_NAME` is display-only and is not a secret.
- `FRONTEND_PORT` controls the optional Docker Compose frontend host port.
- Do not add LLM API keys, database credentials, Redis credentials, JWT signing secrets, or provider secrets to frontend environment variables.
- Do not use internal Docker service hostnames such as `api:8000` for browser builds unless the browser can resolve that hostname.
## TASK-028 live UAT

These variables are for local UAT only and must not be committed with real values:

```text
UAT_SEED_ENABLED=false
UAT_ADMIN_PASSWORD=
UAT_MANAGER_PASSWORD=
UAT_STAFF_PASSWORD=
E2E_LIVE=false
E2E_API_BASE_URL=http://127.0.0.1:8000
PLAYWRIGHT_BASE_URL=http://localhost:5173
UAT_LLM_PORT=18080
FAKE_LLM_DELAY_MS=250
```

Rules:

- `UAT_SEED_ENABLED=true` is required before `python -m app.scripts.seed_uat_data` creates or updates UAT data.
- UAT passwords are read from environment variables and are not baked into Docker images or the frontend bundle.
- `compose.uat.yaml` provides deterministic local-only defaults for `UAT_ADMIN_PASSWORD`, `UAT_MANAGER_PASSWORD`, and `UAT_STAFF_PASSWORD`, and runs the one-shot `uat-seed` service before API/worker startup.
- The fixed local UAT passwords are test credentials only and must never be reused in production.
- `compose.uat.yaml` enables a local deterministic OpenAI-compatible provider for acceptance testing without external LLM calls or provider API keys.
- The default compose.yaml stack keeps LLM_ENABLED=false and does not start uat-llm.
- The UAT overlay sets API-side `LLM_ENABLED=true`, `LLM_PROVIDER=openai_compatible`, `LLM_MODEL=uat-deterministic-model`, and `LLM_OPENAI_BASE_URL=http://uat-llm:18080/v1`.
- Use `http://localhost:5173` as the browser frontend origin unless CORS is explicitly expanded for another local origin.

## TASK-034 production and observability variables

Production deployment uses `compose.prod.yaml` and should be configured from a private `.env.production` file, injected environment variables, or Docker secret files. `.env.production.example` is documentation only and contains placeholders.

| Variable | Default/example | Validation | Notes |
| --- | --- | --- | --- |
| `SECRET_KEY_FILE` | empty | readable UTF-8 file when set | Overrides `SECRET_KEY`; supports Docker secret-style mounts. |
| `DATABASE_URL_FILE` | empty | readable UTF-8 file with `postgresql+asyncpg://` URL | Overrides `DATABASE_URL`. File contents are never logged. |
| `REDIS_URL_FILE` | empty | readable UTF-8 file with `redis://` or `rediss://` URL | Overrides `REDIS_URL`. |
| `CELERY_BROKER_URL_FILE` | empty | readable UTF-8 Redis URL file | Overrides `CELERY_BROKER_URL`. |
| `CELERY_RESULT_BACKEND_FILE` | empty | readable UTF-8 Redis URL file | Overrides `CELERY_RESULT_BACKEND`. |
| `LLM_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides OpenAI-compatible API key. |
| `LLM_AZURE_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides Azure OpenAI key. |
| `LLM_GEMINI_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides Gemini key. |
| `LLM_ANTHROPIC_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides Anthropic key. |
| `LLM_OPENROUTER_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides OpenRouter key. |
| `WEB_SEARCH_BING_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides Bing Web Search key. |
| `WEB_SEARCH_GOOGLE_API_KEY_FILE` | empty | readable UTF-8 file when set | Overrides Google Custom Search key. |
| `OBSERVABILITY_ENABLED` | `true` | boolean | Enables request ID context, request metrics, and safe request completion logs. |
| `REQUEST_LOG_ENABLED` | `true` | boolean | Logs method, safe route template, status, latency, request ID, and trace-present flag only. |
| `METRICS_ENABLED` | `true` | boolean | Enables `/metrics`. Production reverse proxy blocks external access by default. |
| `METRICS_INCLUDE_SUBSYSTEM_HEALTH` | `true` | boolean | Adds AdminMonitoring-derived runtime gauges to `/metrics`. |
| `TRACING_HOOKS_ENABLED` | `true` | boolean | Captures valid `traceparent` into request context without exporting spans. |
| `REQUEST_ID_HEADER` | `X-Request-ID` | HTTP token name | Response header used for request correlation. |
| `TRACEPARENT_HEADER` | `traceparent` | HTTP token name | Header used for trace hook capture. |
| `FORWARDED_ALLOW_IPS` | `*` in production compose | Uvicorn proxy setting | Safe only because production compose does not publish the API container port directly, and because the edge nginx overwrites `X-Forwarded-For` with `$remote_addr` (2026-12-03): with `*` uvicorn takes the left-most entry. Behind another proxy (a load balancer), list the proxies here instead and let nginx pass the real address on (`real_ip_header`). The login rate limit counts per this address and the account. |
| `PROXY_HTTP_PORT` | `8080` | host port | Local host bind for production reverse proxy verification. |
| `PROXY_SERVER_NAMES` | empty | space-separated host names | 2026-11-28, TC-SEC-08: names the production reverse proxy answers besides `localhost` and `127.0.0.1`; any other `Host` gets no answer (444). Each name must also be in `TRUSTED_HOSTS`. |
| `GRAFANA_ADMIN_PASSWORD` | placeholder | non-empty operator secret | Required only when starting the `observability` profile. |

Production startup rejects placeholder `SECRET_KEY` values and placeholder database passwords, including `replace-with-production-secret-key` and `replace-with-production-postgres-password`.

## TASK-034.1 Real LLM Acceptance Variables

Use existing LLM settings; do not invent new provider variables.

Local Ollama acceptance:

```env
LLM_ENABLED=true
LLM_PROVIDER=ollama
LLM_OLLAMA_BASE_URL=http://host.docker.internal:11434
LLM_OLLAMA_MODEL=qwen3:4b
LLM_OLLAMA_REASONING_EFFORT=none
LLM_TIMEOUT_SECONDS=180
LLM_STREAM_HEARTBEAT_SECONDS=15
LLM_STREAM_MAX_DURATION_SECONDS=300
LLM_TEMPERATURE=0.0
LLM_MAX_OUTPUT_TOKENS=1024
LLM_NO_ANSWER_SENTINEL=__NO_ANSWER__
WEB_SEARCH_ENABLED=false
WEB_SEARCH_MODE=internal_only
```

`LLM_TIMEOUT_SECONDS` is the provider HTTP request timeout. `LLM_STREAM_MAX_DURATION_SECONDS` is the bounded public SSE request budget for the buffer-after-validation wrapper. `LLM_STREAM_HEARTBEAT_SECONDS` only controls heartbeat cadence while the backend waits for validation to finish. Keep these separate.

For Ollama thinking-capable models such as `qwen3:4b`, `LLM_OLLAMA_REASONING_EFFORT=none` sends `reasoning_effort: none` to the OpenAI-compatible endpoint. This keeps enterprise RAG answers focused on cited final content and prevents reasoning traces from being exposed or logged.

Local LM Studio acceptance:

```env
LLM_ENABLED=true
LLM_PROVIDER=lm_studio
LLM_LM_STUDIO_BASE_URL=http://host.docker.internal:1234/v1
LLM_LM_STUDIO_MODEL=<loaded-local-model>
LLM_TEMPERATURE=0.0
LLM_MAX_OUTPUT_TOKENS=1024
WEB_SEARCH_ENABLED=false
WEB_SEARCH_MODE=internal_only
```

Generic OpenAI-compatible local endpoint:

```env
LLM_ENABLED=true
LLM_PROVIDER=openai_compatible
LLM_OPENAI_BASE_URL=http://host.docker.internal:<port>/v1
LLM_OPENAI_API_KEY=
LLM_MODEL=<local-model>
```

External provider mode uses the same existing provider variables documented above. External mode sends selected prompt/context to the provider and must be enabled only after data-transfer approval.

`LLM_MODEL_NAME` is a legacy local value and is not read by current backend settings. Use `LLM_MODEL` or provider-specific model variables.

Manual report validator variables:

```env
RUN_REAL_LLM_ACCEPTANCE=true
REAL_LLM_ACCEPTANCE_REPORT=artifacts/task-034-1/real-llm-acceptance-report.json
```

These validator variables do not configure the application runtime and are intentionally absent from normal CI.

