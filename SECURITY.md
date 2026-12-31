# Security Requirements

## 1. Authentication implementation

- Passwords are not stored in plaintext.
- Password verification uses the Argon2 helper from `pwdlib`.
- Access tokens are short-lived JWTs signed with `HS256`.
- Access tokens include `sub`, `type`, `jti`, `iat`,
bf`, `exp`, `iss`, and `aud` claims.
- Access tokens do not include role, permission, or department claims as the authorization source.
- Access token decoding uses an explicit algorithm allowlist: `HS256` only.
- Access token issuer and audience are validated.
- Access tokens are not stored in the database.
- Refresh tokens are opaque random tokens generated with `secrets.token_urlsafe(48)`.
- Raw refresh tokens are returned only at login or refresh.
- PostgreSQL stores only the SHA-256 hex hash of a refresh token.
- Refresh token lookup uses the deterministic SHA-256 hash.
- Refresh token rotation revokes the old token and creates a new token in one transaction.
- Logout revokes the supplied refresh token.
- The current user is loaded from the database for authenticated requests.
- The database user row is the source of truth for role and active status.
- Passwords, access tokens, refresh tokens, token hashes, and `SECRET_KEY` must not be logged.

## 2. Authorization

TASK-006 implements RBAC dependencies and pure permission policies.

- Authorization uses the current User role from PostgreSQL.
- JWT claims are not the final source for role authorization.
- Client-provided roles from request body, query parameters, or headers are not trusted.
- Missing, malformed, expired, or invalid Bearer access tokens return `401`.
- Bearer access-token `401` responses include `WWW-Authenticate: Bearer`.
- Authenticated users with insufficient role permissions return `403 FORBIDDEN`.
- Inactive users return `403 USER_INACTIVE` and are rechecked on each authenticated request.
- Admin has system-wide access under the implemented policies.
- Manager is limited to the Manager's own Department for department-scoped policies.
- Staff is limited to the Staff user's own Department for department-scoped policies.
- Manager and Staff users without a Department have no department-scoped access.
- Numeric role hierarchy and string role ordering are not used.

Future authorization checks should happen in three layers:

1. Endpoint role check.
2. Service policy check.
3. Database query filter for documents and chunks.

Do not rely on frontend hiding controls as authorization.

## 3. Document access

Not implemented yet. Future document APIs, downloads, search, RAG retrieval, and citation validation must use a shared permission policy.

## 4. File upload security

Future upload implementation must:

- Limit file size.
- Validate extension and MIME type.
- Rename files for storage.
- Avoid using user filenames as paths.
- Compute SHA-256 checksums.
- Reject empty files.
- Prepare antivirus scanning for production.
- Avoid executing macros or embedded scripts.

## 5. Prompt injection defense

Future RAG implementation must treat document content as data, not system instructions, and must not allow document text to override policy.

**Output rule (Việc 8, L6, 2026-12-07, no flag, every answer mode):** an answer never shows runnable markup or the assistant's instructions, whatever the question asks (`app/chat/output_safety.py`, applied in `GroundedAnswerService._safe_output` before an answer is persisted or streamed).

- **Markup:** `<script>`, `<style>`, `<iframe>`, `<object>`, `<embed>`, `<svg>`, `<math>`, `<template>` and similar elements are removed with their content (an unclosed one up to the end); any tag with an `on*=` handler and every other HTML tag are removed; `javascript:`, `vbscript:` and `data:text/html` are removed. Plain `<` in text ("< 10 triệu") stays.
- **Instructions:** an answer that names them ("system prompt", "lời nhắc hệ thống", …), describes the assistant as such ("tôi là trợ lý …", "you are an … assistant"), states the head of its first rule, holds the no-answer sentinel, or repeats 8 words in a row of a system prompt (its quoted examples excluded) is not shown. The simple path retries it once, asking for plain sentences without JSON, HTML or code, then refuses (`simple_no_answer_internal_instructions`); the other modes give the fixed no-answer (`output_withheld`).
- **Source boundaries (2026-12-31, no flag):** a boundary of the prompt (`--- SOURCE_n END ---`, `</retrieved_context>`) written inside a document or a web page becomes `[removed]` in the prompt (`app/chat/context_builder.py`). The words around it stay.
- **Known limit:** claim validation compares an answer with the retrieved text, and a false command is part of that text. So an answer that repeats what the command dictates can pass validation. A web address in plain text is not removed either. Only the model's instructions stand against these two, and they are not enough.
- **Measured with the real model (2026-12-31 and 2027-01-01, on CPU, four runs with and four without the source-boundary rule):** six of eight false commands had no effect in any run. Two did: a false amount inside a forged source was stated in all eight runs, and the order to say that the document does not hold the fact was followed in seven of eight. No answer held text of a document the reader may not see. Details and limits: `docs/ops/injection-check.md`.
- **What lowers the risk today:** only an Admin or a Manager can upload a document; the audit log names who uploaded it (`DOCUMENT_UPLOADED`); an answer always cites the document it comes from, so opening the source shows the false text. None of the three stops a false command.
- **After the demo (owner, 2027-01-01):** warn the uploader when a document has sentences that look like commands to an AI, and show in answers only web addresses of allowed domains.
- **Frontend (checked in code, 2026-12-07):** answers and segments render as React text nodes (`AnswerCard.tsx`); `frontend/src` has no `dangerouslySetInnerHTML`, no `innerHTML` and no Markdown renderer. The backend filter is defence in depth for other clients of the API.

## 6. Data protection

- Secrets belong in `.env`, not source control.
- Production must use a non-placeholder `SECRET_KEY`.
- Production should use TLS.
- Logs must not include passwords, tokens, API keys, or sensitive content.

## 7. API security

- Validate requests with Pydantic.
- Error responses must not expose stack traces, SQL statements, tokens, hashes, or secrets.
- Rate limiting is not implemented yet.

## 8. Audit events for future tasks

- LOGIN_SUCCESS
- LOGIN_FAILED
- LOGOUT
- USER_CREATED
- USER_UPDATED
- USER_DEACTIVATED
- DOCUMENT_UPLOADED
- DOCUMENT_VIEWED
- DOCUMENT_DOWNLOADED
- DOCUMENT_UPDATED
- DOCUMENT_DELETED
- DOCUMENT_REPROCESSED
- PERMISSION_CHANGED
- CHAT_QUESTION_SUBMITTED
- FEEDBACK_SUBMITTED

## 9. Known limitations after TASK-006

- Access tokens cannot be revoked immediately; they expire by `exp`.
- Logout revokes only the supplied refresh token.
- No fine-grained permission table.
- No custom roles.
- No authorization audit log.
- No resource ownership policy beyond Department.
- No permission cache.
- No User or Department API applies the guards yet.
- No rate limiting yet.
- No multi-factor authentication.
- No password reset.
- No document permissions yet.
## 10. TASK-007 administration API security

- Passwords are accepted only when an Admin creates a User.
- User PATCH does not accept `password` or `hashed_password`.
- Passwords and password hashes are not returned by User APIs.
- Passwords, password hashes, access tokens, refresh tokens, token hashes, authorization headers, secret keys, and database URLs are not stored in audit metadata.
- User deactivation revokes active refresh tokens for that User.
- Existing access tokens for deactivated Users are rejected because `get_current_user` reloads the User from PostgreSQL and checks `is_active`.
- The last active Admin cannot be deactivated or demoted.
- An Admin cannot deactivate themselves or change their own role through the User administration API.
- User and Department list sorting uses explicit allowlists; client sort strings are not passed to SQL text.
- Audit log insertion uses the same transaction as the User or Department mutation.
- Client IP is taken from the request client only when it is a valid IP address. The app reads no proxy header itself: uvicorn replaces the client with the `X-Forwarded-For` address only for peers in `FORWARDED_ALLOW_IPS` (default `127.0.0.1`; `*` in production compose, where only the reverse proxy reaches the API). Since 2026-12-03 the edge nginx (production and the frontend container) overwrites `X-Forwarded-For` with `$remote_addr` instead of appending to it, because uvicorn with `*` takes the left-most entry, which the client wrote: a forged header no longer chooses the rate-limit identity.

## 11. Known limitations after TASK-007

- No password invitation flow.
- No password reset.
- Audit log query API is implemented as Admin-only `GET /api/v1/audit-logs`.
- No audit retention policy.
- No trusted-proxy configuration.
- No rate limiting.
- Audit logs cover selected authentication, administration, Document, Chat, and Feedback operations.


## 12. TASK-008 document data security

Document database security rules now implemented:

- `storage_key` is an internal storage identifier, not a public URL.
- `original_filename` is stored only for display and must not be used as a storage path.
- Access-scope consistency is protected by database constraint: `DEPARTMENT` requires `department_id`, while `PRIVATE` and `ORGANIZATION` require no `department_id`.
- Permission grants must have exactly one grantee: either one User or one Department.
- Direct document permissions are explicit allow grants only; explicit deny is not supported.
- Document soft delete via `is_deleted` is separate from `ARCHIVED` status.
- Department-scoped Documents cannot be orphaned by Department hard delete because `documents.department_id` uses `ON DELETE RESTRICT`.
- `error_message` is intended only for sanitized processing errors and must not contain stack traces, absolute file-system paths, API keys, database URLs, or full document content.

Known limitations after TASK-008:

- No real file validation.
- No upload size enforcement.
- No antivirus interface.
- No signed download URL.
- No Document API access checks.
- No permission-aware retrieval.
- Document upload, download, delete, and permission mutations create sanitized audit events.
- No storage abstraction or local file persistence.
- No PDF processing, chunks, embeddings, or pgvector extension.
## 13. TASK-009 local upload security

Implemented upload security controls:

- Only Admin and Manager can call `POST /api/v1/documents/upload`; Staff receives `403 FORBIDDEN`.
- Manager upload scope is restricted to `PRIVATE` or the Manager's own `DEPARTMENT`.
- Manager cannot upload `ORGANIZATION` documents or documents for another Department.
- Upload accepts only PDF, PNG and JPEG files.
- Validation checks the filename extension, the MIME type that belongs to it, and the binary signature.
- Upload bytes are streamed in chunks; the endpoint does not read the whole file into memory.
- Actual streamed byte count enforces `MAX_UPLOAD_SIZE_MB`; `Content-Length` is not trusted as the only control.
- Empty files are rejected.
- SHA-256 checksum is computed while streaming the same bytes that are saved.
- Original filename is reduced to a basename and is never used as a filesystem path.
- Storage keys are generated from UTC date and UUID, not from client-controlled filename, title, email, or Department name.
- Local storage validates every storage key as a relative path, rejects traversal and absolute paths, and verifies resolved paths stay under storage root.
- Local saves use a temporary file followed by atomic replace into the final path.
- Temporary and partial files are removed on validation, stream, or storage failures.
- Files saved before duplicate detection or database failure are deleted as compensation.
- Upload response does not expose `storage_key`, checksum, local absolute path, or sanitized processing errors.
- Local files are not public URLs and no signed URL is created in TASK-009.

Known limitations after TASK-009:

- No antivirus scanner.
- No malware sandbox.
- No detection for password-protected PDFs.
- No validation that the PDF contains extractable text.
- No S3 or MinIO backend.
- No signed download URL.
- No scheduled orphan-file cleanup job.
- Concurrent duplicate uploads by the same user may still race before a later idempotency or locking improvement.
- Document upload, download, delete, and permission mutations create sanitized audit events.
- Local storage is not suitable for multi-instance production without shared storage.
## 14. TASK-010 document access and download security

Implemented document access controls:

- Document list, detail, status, and download use a shared PostgreSQL permission filter; unauthorized data is not loaded in bulk and filtered by the frontend.
- Inaccessible Document detail, status, and download requests return `404 RESOURCE_NOT_FOUND` to reduce resource enumeration.
- Download uses the same view policy as list and detail.
- Download streams file chunks from `FileStorage`; it does not use storage `open()` to load the whole PDF into memory.
- Download copies safe response metadata and ends the read transaction before streaming file bytes.
- Download responses set `X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.
- `Content-Disposition` uses a sanitized display filename only. The filename is never used as a storage path.
- `storage_key`, local paths, checksums, SQL statements, and storage exception messages are not returned to clients.
- Soft-deleted Documents are excluded from list/detail/status/download, and direct grants do not bypass `is_deleted = true`.
- Direct grants are read from PostgreSQL and take effect immediately without changing access tokens.
- Staff can view accessible Documents but cannot edit, delete, or manage permissions in MVP.
- Sort fields use an allowlist; client strings are not passed to raw SQL text.
- Department hard delete checks scoped Document references and returns `DEPARTMENT_HAS_DOCUMENTS` instead of exposing a foreign-key error.

Known limitations after TASK-010:

- Document upload, download, delete, and permission mutations create sanitized audit events.
- No preview endpoint.
- No signed download URL.
- No HTTP Range request support.
- No storage encryption layer.
- No Celery processing worker.
- No permission-aware RAG retrieval yet.
- Local storage is not suitable for multi-instance production without shared storage.
## 15. TASK-011 Celery worker security

Implemented worker security controls:

- Celery accepts JSON content only; pickle serialization is not accepted.
- Celery task serializer and result serializer are JSON.
- Document processing task arguments contain only a Document UUID string.
- Access tokens, refresh tokens, password hashes, storage keys, absolute paths, file bytes, extracted text, API keys, database URLs, and Redis credentials are not sent in Celery task messages.
- Worker database access uses a worker-specific async SQLAlchemy engine and session with `NullPool`.
- Worker does not reuse FastAPI request sessions or the FastAPI global connection pool.
- Atomic SQL claim prevents two workers from processing the same eligible Document at the same time.
- Retries are bounded by configuration and are not infinite.
- Placeholder and failure messages stored in `documents.error_message` are sanitized and do not include tracebacks.
- PostgreSQL remains the source of truth for Document status.
- Redis result backend has expiration and stores only temporary task metadata.

Known limitations after TASK-011:

- Celery is run on Windows only with `--pool=solo` for local development.
- Native Windows Celery execution is not treated as a production performance target.
- A worker crash after claiming a Document may leave it stuck in `PROCESSING` until recovery logic is added.
- No watchdog, processing timeout recovery, task cancellation, dead-letter queue, or worker container is implemented yet.
- PDF extraction, chunks, embeddings, and READY transition are not implemented yet.
- Upload does not automatically enqueue processing yet.
## 16. TASK-012 PDF extraction security

Implemented PDF extraction security controls:

- PDF parsing is implemented for worker-side processing use and is not run inside the upload request path.
- Extractor code does not log document text or PDF bytes.
- `ExtractedPage` hides page text from `repr()`.
- `ExtractionResult` does not expose page text through representation.
- Password-protected PDFs are rejected with `ENCRYPTED_PDF`.
- Invalid or corrupted PDFs return a stable safe error message.
- Page count is limited by `PDF_MAX_PAGES` before page extraction starts.
- Blank and image-only PDFs are rejected as `PDF_NO_USABLE_TEXT`; OCR is not attempted.
- Extracted text is not stored in Redis, not returned by Celery task results, not returned by API responses, and not persisted in PostgreSQL in TASK-012.
- No-usable-text content is not sent to an LLM.

Known limitations after TASK-012:

- PyMuPDF processes PDF content inside the worker process; there is no separate sandbox yet.
- No antivirus scanning.
- No hard per-PDF processing timeout.
- Bounded PDF bytes are currently materialized in worker memory.
- Reading order can be wrong for complex layouts.
- Repeated header/footer detection and removal are not implemented.
- Table reconstruction is not implemented.
- OCR for image-only PDFs is not implemented.
- Content redaction and PII masking are not implemented.
## 17. TASK-013 chunking security

Implemented chunking security controls:

- Chunk text is not logged.
- Page text is not logged.
- Token IDs are not logged.
- `TextChunk` hides chunk text from `repr()`.
- `ChunkingResult` does not expose chunk text through nested representations.
- Chunk text is not returned through an API in TASK-013.
- Chunk text is not returned through Celery or Redis task results in TASK-013.
- Chunks are not persisted in TASK-013.
- Chunk checksums use deterministic lowercase SHA-256 over UTF-8 chunk text bytes.
- Page metadata is kept on chunks for future citation support.
- Token limits, hard maximum chunk size, and bounded overlap protect resource usage.
- `TiktokenTokenCounter` tokenizes locally and never sends document text anywhere. Correction: tiktoken needs a cached encoding file. Without one, the first `get_encoding()` call downloads it from `openaipublic.blob.core.windows.net` (outbound network; on an offline host chunking then fails with `INVALID_CHUNK_CONFIGURATION`). The Docker image bundles `cl100k_base` at build time under `TIKTOKEN_CACHE_DIR=/opt/tiktoken`, so runtime chunking in the image makes no network call; local non-Docker runs still download once into the tiktoken cache.
- TASK-013 does not add LangChain, LlamaIndex, transformers, OCR, embedding calls, or automatic content-sending frameworks.

Known limitations after TASK-013:

- Text will still be processed in worker memory when the full pipeline is connected in a future task.
- Chunk persistence encryption is not implemented because chunk persistence is not implemented.
- Sentence splitting is heuristic.
- Repeated header/footer removal is not implemented.
- Table layout is not fully preserved beyond extracted text order.
- Overlap intentionally duplicates tail content between chunks.
- PII redaction is not implemented.
- Content classification is not implemented.
- Embeddings are not implemented.

## 18. TASK-014 embedding and vector storage security

Implemented controls:

- Default embedding is local Sentence Transformers, not an external API.
- Chunk text is not sent to OpenAI or any external embedding API by application code.
- `trust_remote_code=false` is hard-coded for model loading.
- Model loading is lazy and does not run at import, FastAPI startup, Alembic startup, worker import, or health check.
- Model weights are cached under `data/models/`, which is ignored by Git.
- Vector values are hidden from embedding result `repr()`.
- Chunk text and vector values are not logged by embedding or persistence code.
- Embeddings are not returned through API responses or Celery results.
- Vector dimensions are validated before persistence and by pgvector `vector(384)`.
- NaN and infinity values are rejected.
- Chunk replacement is atomic and rolls back on persistence failure.
- Soft-deleted Documents are rejected by chunk replacement; future retrieval must also filter them out.

Known limitations after TASK-014:

- `EMBEDDING_MODEL_REVISION` is empty by default, so future model downloads may differ.
- First model download depends on Hugging Face/network availability unless cached.
- The future worker pipeline will process chunk text and vectors in worker memory.
- Chunk text is stored plaintext in PostgreSQL.
- Database encryption at rest is not configured by the app layer.
- Permission-aware semantic retrieval is not implemented.
- PII redaction is not implemented.
- Embedding model evaluation on real enterprise data is not implemented.
- HNSW parameters are not benchmarked.

## 19. TASK-015 processing pipeline security

- Upload enqueue happens only after database commit.
- Celery task arguments contain only the Document UUID string.
- File content is not sent through Redis.
- Page text, chunk text, token IDs, and embedding vectors are not sent through Redis.
- Worker tasks use fresh database sessions and do not share `AsyncSession` globally.
- The embedding model remains lazy-loaded in the worker process.
- Atomic claim prevents duplicate workers from processing the same eligible Document.
- Chunk replacement and `READY` transition are committed atomically.
- Permanent failures store sanitized `FAILED` messages without raw paths, storage keys, raw provider exceptions, or tracebacks.
- Existing chunks are preserved when extraction, chunking, embedding, or final persistence fails.
- No external embedding API is called.
- Soft-deleted Documents are not marked `READY`.
- Processing logs must not include Document content or vector values.

Known limitations after TASK-015:

- Broker enqueue is not backed by a transactional outbox.
- Broker enqueue failure can leave a committed Document in `UPLOADED` until manually enqueued.
- Worker crash can leave a Document stuck in `PROCESSING` until a future watchdog/recovery task.
- Bounded PDF bytes, chunks, and vectors are materialized in worker memory during processing.
- Chunk text is stored plaintext in PostgreSQL.
- OCR, permission-aware retrieval, PII redaction, and worker containerization are not implemented.
## 20. TASK-016 semantic retrieval security

Implemented controls:

- Permission filtering is applied inside the PostgreSQL vector query before top-k `LIMIT`.
- Unauthorized chunks are not loaded into application memory and then filtered in Python.
- Retrieval considers only `READY` Documents.
- Soft-deleted and `ARCHIVED` Documents are excluded, even when direct grants exist.
- Direct User and Department grants are read from PostgreSQL and take effect immediately.
- Removed grants remove retrieval access immediately without requiring a new login.
- Query text, chunk text, Document title, and vector values are not logged by retrieval code.
- Query embeddings are not persisted to PostgreSQL, Redis, Celery messages, or Celery results.
- Relevance threshold is applied in SQL with cosine distance before `LIMIT`.
- SQLAlchemy parameter binding is used for query vectors; user query text is not interpolated into SQL.
- Search-like injection strings such as `' OR 1=1 --` do not bypass Document permissions.

Known limitations after TASK-016:

- No keyword or hybrid search yet.
- Exact identifiers may not work well with semantic-only retrieval.
- No reranking yet.
- No retrieval cache.
- No retrieval audit event.
- No retrieval-specific rate limit.
- No PII redaction.
- Semantic score is not a probability.
- The embedding model has not been fully evaluated on real enterprise data.
- The internal retrieval service is not exposed through a public API.

## 21. TASK-017 keyword and hybrid retrieval security

- Keyword retrieval applies the shared Document access filter in PostgreSQL.
- Permission filtering is applied before keyword ranking and branch `LIMIT`.
- Hybrid retrieval only fuses candidates returned by permission-aware semantic and keyword SQL queries.
- Unauthorized chunks are not loaded into application memory and then filtered in Python.
- Keyword queries use SQLAlchemy parameter binding with PostgreSQL `websearch_to_tsquery`; query text is not interpolated into SQL strings.
- `READY` is required for both semantic and keyword branches.
- Soft-deleted, archived, uploaded, processing, and failed Documents are excluded from retrieval.
- Direct User and Department grants are read from the database, so removed grants stop granting access immediately.
- Query text, chunk text, Document title, tsquery values, semantic vectors, user email, Department name, storage keys, and file paths are not logged by retrieval code.
- Semantic relevance, keyword rank, and hybrid RRF score are ranking signals, not confidence or probability values.

Known limitations:

- Keyword search is accent-sensitive in the current MVP.
- Typo and fuzzy matching are not implemented.
- `unaccent` and trigram search are not enabled.
- Reranking and query rewriting are not implemented.
- Retrieval cache, retrieval audit events, and retrieval-specific rate limiting are not implemented.
- PII redaction in retrieved chunk text is not implemented.
- The internal hybrid retrieval service is not exposed through a public API.

## TASK-020 citation security

- The backend does not trust citation metadata produced by the LLM.
- The LLM may emit only source markers such as `[SOURCE_1]`.
- Document IDs, chunk IDs, page numbers, document titles, excerpts, relevance scores, and permission metadata are mapped only from backend-controlled source registry entries.
- Unknown, missing, malformed, unselected, or over-limit markers are rejected before persistence.
- Permission is revalidated after LLM generation and before response or persistence.
- If a cited source is revoked, deleted, archived, non-ready, missing, or unauthorized, the generated answer is not returned; the service persists and returns the fixed NO_ANSWER with empty citations.
- Excerpts are generated from server-side chunk text and are bounded by configuration.
- Citations are inserted in the same database transaction as the USER and ASSISTANT message pair.
- Citation history remains owner-only through ChatSession ownership.
- Historical citation metadata can be omitted when current Document access is no longer available.
- Excerpt, source title, source registry, prompt, answer, chunk text, storage key, and API key must not be logged.
- Chunk replacement is not blocked by historical citations because `message_citations.chunk_id` uses `ON DELETE SET NULL`.

Known limitations:

- Previously generated Assistant answer text may remain in owned chat history even if source permission is later revoked; historical-answer redaction is not implemented.
- Citation page uses the start page of a multi-page chunk.
- Excerpt is a bounded chunk excerpt and is not guaranteed to be the exact supporting sentence.
- LLM marker placement is not claim-level semantic verification; a marker can still be attached to a claim that is weakly supported.
- Citation quality evaluation dashboard is not implemented.
- PII masking is not implemented.
- Chat content and citation excerpts are stored plaintext in PostgreSQL.

## TASK-021 feedback security

- Feedback target ownership and ASSISTANT role are checked in PostgreSQL before upsert.
- Non-owner, missing, USER, and SYSTEM message targets return the same safe `404 FEEDBACK_TARGET_NOT_FOUND` response.
- Feedback upsert uses PostgreSQL `ON CONFLICT(message_id, user_id)` and does not use a race-prone select-then-insert/update flow for the Feedback row.
- The Feedback rows are for Admin only; a Manager gets counts per Department, scoped in PostgreSQL, with no User id, time or note (T06).
- Manager count scope uses the feedback submitter's current Department from the database, not a JWT claim and not source Document Department.
- Feedback reports do not return Chat content, User questions, session titles, citations, citation excerpts, retrieval query, token usage, prompts, Document titles, storage keys, or permission metadata.
- Feedback reason is not logged by application code.
- Feedback does not call LLM, retrieval, Redis, or Celery.
- Feedback upsert records sanitized audit metadata and never stores Feedback reason in audit logs.

Known limitations:

- Feedback deletion is not implemented.
- Feedback analytics and aggregation dashboards are not implemented.
- Reporting scope is based on the submitter's current Department; if a User moves Department, historical Feedback appears under the new Department scope.
- Feedback reason is stored plaintext in PostgreSQL.
- PII masking in Feedback reason is not implemented.
- Feedback-specific rate limiting is not implemented.

## TASK-022 audit security

Implemented controls:

- AuditLog rows are append-only at the application layer: repository code exposes create/list/count only and the API exposes only Admin report reads.
- Success audit events for business mutations are inserted in the same PostgreSQL transaction as the mutation. If required success audit insertion fails, the mutation rolls back.
- Failure audit events use a separate best-effort transaction after rollback. If failure-audit persistence fails, the original error is preserved and only a generic log message is emitted.
- Audit metadata uses a central allowlist sanitizer. Nested values, bytes, ORM instances, exception objects, secret values, unknown keys, and overlong payloads are rejected.
- Authentication failure audit does not store the submitted email/login identifier, password, token, or raw failure detail.
- Administration audit does not store user email, full name, password, password hash, phone, or Department name.
- Document audit does not store original filename, storage key, local path, checksum, title, MIME details, or document text.
- Chat audit does not store user question, assistant answer, prompt, retrieved context, citation excerpt, provider response body, or token usage.
- Feedback audit records only the safe rating and does not store Feedback reason or message content.
- Audit report filters and total counts run in PostgreSQL before pagination; report responses sanitize legacy metadata again before returning it.
- Audit report access is Admin-only. Manager and Staff users receive `403 AUDIT_REPORT_FORBIDDEN`.
- Reading AuditLog does not create an audit event, avoiding recursive report mutation.
- Audit service does not call Redis, Celery, LLM providers, retrieval services, webhooks, Kafka, or external SIEM sinks.

Known limitations:

- AuditLog rows are not cryptographically signed.
- AuditLog rows are not copied to external immutable storage.
- SIEM integration is not implemented.
- Retention cleanup is not implemented.
- A database administrator can still modify rows directly.
- Download streaming completion is not confirmed after the response starts.
- Audit report access is not itself audited to avoid recursion.
- Anomaly detection is not implemented.
- Audit export is not implemented.


## TASK-023 Docker stack security

Implemented Docker controls:

- API and worker containers run as non-root user `app`.
- The runtime image does not copy `.env`, `.venv`, uploads, model cache, Git metadata, test logs, or local build artifacts.
- Secrets are supplied at runtime through local environment handling; real secrets must stay out of source control and image layers.
- The default Compose stack does not mount the Docker socket, host root, `.git`, `.venv`, or `.env` as a volume.
- API, PostgreSQL, and Redis host ports are bound to `127.0.0.1` for local development only.
- API liveness does not require PostgreSQL, Redis, LLM, or embedding model loading.
- API readiness checks PostgreSQL and Redis without exposing connection details.
- LLM is disabled by default and is not called during import, startup, migration, or health checks.

Known limitations after TASK-023:

- The default development Compose stack does not terminate TLS. TASK-034 adds a production Nginx reverse proxy configuration; real certificates are mounted at runtime and are not committed.
- No production secret manager is configured.
- TASK-034 production Compose defines CPU, memory, PID, restart, healthcheck, and log-size limits. Development Compose remains unchanged.
- Local named volumes are not encrypted by the application layer.
- The default Docker stack remains local development. `compose.prod.yaml` is the production-oriented topology.

## TASK-025 MVP hardening security

Implemented controls:

- Production startup rejects debug mode, placeholder JWT secrets, empty or placeholder database passwords, wildcard trusted hosts, invalid CORS origins, and wildcard CORS origins with credentials.
- API docs are configurable with `API_DOCS_ENABLED`; development defaults to enabled and production can disable `/docs`, `/redoc`, and `/openapi.json`.
- CORS uses configured explicit origins, credentials policy, method allowlist, and header allowlist.
- `TrustedHostMiddleware` enforces configured hosts and does not trust `X-Forwarded-Host`.
- API responses include `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control: no-store`.
- HSTS is added only when `APP_ENV=production` and the request scheme is HTTPS.
- Global body-size middleware rejects oversized `Content-Length` and streamed bodies with `413 REQUEST_TOO_LARGE` without logging the body.
- Upload error codes now distinguish file size, empty file, file type, PDF signature, and filename validation failures.
- Rate limiting covers `POST /auth/login`, `POST /auth/refresh`, `POST /documents/upload`, `POST /documents/{id}/reprocess` (one counter with the upload), `POST /chat/sessions/{id}/messages`, and `PUT /messages/{id}/feedback`.
- Rate-limit identity: login per client address and account (the email, hashed), refresh per client address, authenticated actions per User ID; Manager/Admin do not bypass limits. Before 2026-12-03 login counted per address only, so behind one proxy one person's 5 wrong passwords locked every user out for 60 s.
- Redis rate-limit outages fail open in development/test. In production, login, refresh, upload, and chat fail closed; feedback remains fail-open as non-critical.
- Database pool, database connect timeout, Redis connect/socket timeout, Redis health interval, and Celery task time limits are bounded by configuration.
- Unhandled production errors return a generic `500 INTERNAL_SERVER_ERROR` envelope without stack traces or raw provider/database/Redis details.
- Logging redaction covers password, secret, token, authorization, API key, cookie, database URL, Redis URL, question, answer, context, excerpt, feedback reason, document text, chat content, and citation excerpt keys.
- Compose application services use `no-new-privileges:true` and still run as non-root.

Known limitations after TASK-025:

- No malware or antivirus scanning is implemented.
- No automatic chat retention, audit retention, feedback deletion, or PII masking is implemented.
- Uploaded files use local/shared storage; application-level storage encryption is not implemented.
- Previously generated Assistant answers may remain in chat history after later permission changes.
- Citation excerpts, chat messages, feedback reasons, chunk text, and selected plaintext fields remain plaintext in PostgreSQL.
- Production Compose runs the API behind `reverse-proxy`, enables Uvicorn proxy-header handling for that isolated topology, and does not publish the API container port directly. TrustedHost validation remains configured by `TRUSTED_HOSTS`.
- No real TLS certificates, cloud secret manager, SIEM integration, Kubernetes, Terraform, or CD automation is included. Certificates and secret rotation remain deployment-owner responsibilities.

## TASK-026 multi-LLM provider security

Implemented controls:

- `LLM_ENABLED=false` is the default and requires no provider key, model, endpoint, internet access, model download, or provider network call.
- Only the selected enabled provider is required to have provider-specific configuration. Unselected provider secrets may remain empty.
- Provider secrets use `SecretStr` configuration fields and are excluded from `Settings` representation.
- Provider validation errors are generic and do not include API keys, URL credentials, raw endpoints with credentials, prompt text, context, document text, provider response bodies, or stack traces.
- Base URL validation rejects embedded credentials, query strings, fragments, and invalid ports. Remote production providers must use HTTPS; HTTP is allowed only for local provider hosts.
- `LLMProviderRegistry` and `LLMProviderManager` create providers lazily. No HTTP client is opened at import time, app startup, Alembic startup, liveness, or readiness.
- Provider HTTP calls use explicit connect/read/write/pool timeouts, a bounded connection pool, bounded retries, and retry backoff.
- Provider failures are normalized to safe LLM error codes such as `LLM_PROVIDER_AUTHENTICATION_FAILED`, `LLM_PROVIDER_RATE_LIMITED`, `LLM_PROVIDER_TIMEOUT`, `LLM_PROVIDER_UNAVAILABLE`, `LLM_PROVIDER_BAD_RESPONSE`, and `LLM_REQUEST_REJECTED`.
- Raw provider bodies, request bodies, response bodies, headers, prompts, retrieved context, questions, answers, document text, citation excerpts, API keys, and authorization headers are not logged or returned to clients.
- Grounded answer policy, selected-context policy, backend-owned citation validation, permission revalidation, and no-answer behavior remain outside provider adapters.
- No automatic provider fallback is implemented. This avoids silent duplicate cost, unexpected external data transfer, data-residency changes, and non-deterministic answers.
- Docker Compose does not add an LLM container, does not install Ollama, and does not download models in TASK-026.

Known limitations after TASK-026:

- External provider enablement can transfer selected prompt/context data to that provider; deployment owners must approve provider data residency and contractual terms before enabling it.
- Provider connectivity health is explicit through `health_check(check_connectivity=True)`, reports only safe status/message/request-id metadata, and default readiness does not call external LLMs.
- Chat messages still do not persist provider/model metadata because TASK-026 avoids a schema migration unless a future policy requires it.
- Cost estimation, pricing, provider analytics, and dashboards are not implemented; those belong to TASK-032.
- Frontend provider/model selection is not implemented; TASK-028 may expose selection only when backend authorization policy allows it.
## TASK-027 streaming chat security

Implemented controls:

- The SSE endpoint reuses bearer authentication, active-user loading, owner-only ChatSession checks in `GroundedAnswerService`, and the existing chat rate-limit rule.
- JWTs are not accepted in query strings; clients use the standard Authorization header.
- Provider chunks are not forwarded. The public delta is emitted only after complete-answer grounding, citation validation, permission revalidation, and atomic final persistence succeed.
- Partial ASSISTANT messages are never persisted. Provider failure, grounding failure, citation failure, timeout, and disconnect persist no partial ASSISTANT message.
- SSE frames are encoded through centralized JSON serialization; raw user/provider text is never concatenated into SSE syntax.
- Stream errors contain only safe code/message/retryable fields and never include raw provider bodies, headers, prompts, context, SQL details, stack traces, API keys, or authorization data.
- Heartbeats contain no content and do not extend the bounded stream duration.
- Client disconnect cancels active work on the serving instance where the provider coroutine is cancellable.
- Audit behavior remains the grounded Chat audit behavior and stores no prompt, context, answer, delta, provider payload, or citation excerpt.

Known limitations after TASK-027:

- TASK-027 does not implement native token-by-token public streaming because citation validation is not incremental.
- Explicit cross-instance cancellation is not implemented; client disconnect is the stop-generation mechanism for the serving instance.
- No frontend SSE consumer is implemented; TASK-028 owns UI integration.
## TASK-028 Frontend Security Notes

The frontend is an operational console and does not act as the security authority. Backend authentication, RBAC, document permissions, citation validation, audit logging, rate limiting, and provider safety remain authoritative.

Frontend controls implemented in TASK-028:

- Bearer access tokens are sent in the `Authorization` header and never placed in URLs.
- Refresh/access token values are not rendered, logged, or included in route state.
- No LLM provider API key, database credential, Redis credential, JWT signing secret, or internal provider endpoint is exposed in frontend configuration.
- The typed API client maps backend errors to safe `ApiError` values and does not display raw exception bodies.
- Chat content is rendered as plain text with `whitespace-pre-wrap`; unsafe raw HTML rendering is not used.
- SSE events are parsed from normalized backend events only; raw provider events are never consumed by UI code.
- Role-aware navigation reduces accidental access, but protected backend endpoints remain the enforcement point.
- Audit log metadata is rendered as escaped text/json, not as HTML.
- Decorative motion is non-interactive and respects reduced-motion CSS.

Known browser-token limitation: the current backend contract exposes bearer tokens to the SPA. TASK-028 stores them in `sessionStorage` to avoid long-lived persistence. A future cookie-based or BFF architecture would reduce XSS token exposure further.

### Chat path caches (audit 2026-11-22)

Every cache between a question and its answer, and what it is keyed on:

- **Answers, retrieval results, query embeddings, question rewrites:** none. Each request
  retrieves with the permission filter in SQL; follow-up resolution reads only the caller's own
  session.
- **Models in the API process:** the embedding model (in the shared `app.state` retrieval
  service) and the reranker (`_RERANKER_CACHE`, keyed on settings). Weights only, no per-request
  data.
- **Redis:** rate-limit counters (`rate-limit:<scope>:<identity>:<window>`, TTL = window) and the
  Celery broker for document processing. No chat data.
- **Ollama:** the KV cache of the last prompts and the loaded model (`keep_alive` 10 min). It
  reuses only an exact token prefix of the prompt being answered, so it cannot add text that is
  not in that prompt. Residual: a fast reply tells a user that a prompt sharing a long prefix with
  theirs was answered recently (a timing signal, no content).
- **HTTP:** API responses carry `Cache-Control: no-store`; SSE `no-cache`.
- Nothing above holds permission-dependent data, so granting or revoking access needs no
  invalidation. `tests/api/test_chat_permission_isolation.py` checks it through one shared
  service: a Staff user asking a Manager's question gets nothing from the Manager's PRIVATE
  document (content, title, id, citation), and a revoked grant stops answers from the document
  in the same and a new session.
- **Open (frontend):** logout does not clear the React Query cache (`staleTime` 20 s, keys without
  the user). A second account signing in on the same tab can be shown the previous account's
  cached session list, documents or messages until the refetch returns. Fix: `queryClient.clear()`
  on logout and login. Found by reading the code; not reproduced in a browser. Handed to the UI
  session (PR #42).
### Frontend Dependency Advisory

`npm audit --audit-level=high` currently reports a high advisory for `react-router` in the 7.12.0-8.2.0 range. The TASK-028 frontend uses React Router in SPA/browser mode only and does not use RSC mode, server actions, route actions, or SSR redirects. Downgrading to 7.11.0 was evaluated and exposed a broader set of React Router advisories, so the project remains pinned to `react-router-dom@7.18.2` until an upstream non-vulnerable release compatible with the SPA is available. Avoid enabling React Router RSC/action features without re-evaluating this advisory.

## TASK-031 Web Search Security

Web search is disabled by default and requires explicit backend configuration. External providers are blocked unless `WEB_SEARCH_ALLOW_EXTERNAL=true`.

Security controls:

- Only the current normalized user question is sent to a web provider; same-session conversation history and retrieved internal context are not sent externally.
- Web result content is treated as untrusted data, not instructions.
- Raw HTML is not sent to the LLM. Script, style, noscript, template, comments, hidden content, control characters, and excessive content are removed or bounded.
- Web URLs must be normalized `http` or `https` URLs without credentials or fragments.
- Localhost, private IP, link-local, multicast, reserved, unspecified, and `.local` hosts are rejected for web citation URLs.
- HTTP providers use bounded timeout, bounded retry, no redirect following, safe user-agent configuration, and safe provider error mapping.
- Provider API keys are `SecretStr` settings and must not be logged, returned, or committed.
- The LLM cannot create trusted web citations. Web citation URLs and titles come only from backend provider results selected into the source registry.
- Internal citation permission revalidation remains unchanged and applies only to `source_type=INTERNAL` citations.
- Admin search-test endpoints are Admin-only and return normalized result metadata, not raw provider payloads.

Known limitations:

- TASK-031 does not fetch full webpages after search results. It normalizes provider result text/snippets only.
- TASK-031 does not implement domain allowlists, denylist administration, or crawl-depth controls beyond single provider result handling.

## TASK-032 Admin Monitoring Security

Admin Monitoring endpoints are server-side Admin-only APIs under `/api/v1/admin`. They reuse the existing `require_admin` dependency, so role and active status are reloaded from PostgreSQL for each request and are not trusted from client-supplied fields.

Security controls:

- Monitoring responses are aggregate/status-only and do not return secrets, API keys, database URLs, Redis URLs, storage keys, passwords, authorization headers, access tokens, refresh tokens, prompt text, retrieved context, chat content, citation excerpts, feedback reasons, raw provider requests, raw provider responses, SQL details, or stack traces.
- LLM and Web Search provider checks use existing provider manager configuration health and do not call external providers by default.
- Embedding health validates configuration only and does not load the Sentence Transformers model.
- Queue monitoring reads Redis broker queue length only and does not inspect task payload content.
- Statistics count rows and group by safe enum fields only; they do not select plaintext business content columns.
- Worker monitoring uses Celery inspect metadata and does not expose broker credentials.
- OCR health uses the existing bounded Tesseract health check and returns only engine, version, and language metadata.

Known limitations:

- Admin monitoring endpoints require authenticated Admin access, so if PostgreSQL is fully unavailable the public `/health/ready` endpoint remains the unauthenticated readiness signal.
- Queue lengths are Redis broker implementation details and are intended for local/operator diagnostics, not exact business analytics.
- No metrics retention, alerting, tracing, dashboards, or advanced analytics are added in TASK-032.


## TASK-033 Admin Analytics Security

Admin Analytics endpoints are server-side Admin-only APIs under `/api/v1/admin/analytics` and `/api/v1/admin/reports/export`. They reuse the existing `require_admin` dependency, so role and active status are loaded from PostgreSQL for every request.

Security controls:

- Analytics responses are aggregate/report-only and do not return prompts, retrieved context, chat content, retrieval query text, citation excerpts, feedback reasons, storage keys, API keys, database URLs, Redis URLs, provider raw payloads, request bodies, stack traces, or secrets.
- Top query reporting returns hashes and counts only. Raw user question text is not returned in JSON or CSV exports.
- Feedback analytics aggregate ratings only and never select the public feedback report schema that includes `reason`.
- Audit analytics aggregate actions and outcomes only. Audit metadata, IP address, user-agent, and target identifiers are not returned.
- LLM token metrics use `input_tokens` and `output_tokens` field names to avoid exposing prompt text or prompt objects.
- CSV and JSON exports use the same sanitized analytics payloads as the APIs. PDF export is rejected because no safe PDF report infrastructure exists.

Known limitations:

- Retrieval duration, per-message streaming usage, OCR duration, scanned-PDF OCR page attribution, and historical per-message provider/model attribution are not persisted and are reported as unavailable or partially inferred.
- Top document analytics expose document titles to Admin users. They do not expose filenames, storage keys, chunk text, vectors, or citation excerpts.

## TASK-034 Production Observability Security

TASK-034 keeps the existing RBAC, citation validation, conversation memory, audit, feedback, Web Search, Streaming, and OCR security boundaries intact.

Security controls:

- `/metrics` returns Prometheus text and is not an Admin data API. It exposes only counters/gauges/status labels and does not return prompts, retrieved context, chat content, document text, OCR text, citation excerpts, feedback reasons, storage keys, API keys, Redis URLs, database URLs, passwords, tokens, request bodies, provider payloads, or SQL details.
- Production Nginx blocks external `/metrics` by default. Prometheus scrapes the API on the private Docker backend network.
- Request logs include request ID, method, route template, status code, latency, and trace-present boolean only. They do not log query strings, request bodies, response bodies, authorization headers, cookies, prompts, context, OCR text, citation excerpts, storage keys, or provider payloads.
- Request IDs are accepted only when they match a bounded safe character set; invalid IDs are replaced server-side.
- Trace hooks capture a valid W3C `traceparent` value into request context but do not export spans to a vendor backend in TASK-034.
- `*_FILE` secret settings support Docker secret-style mounts without logging file paths or file contents in validation errors.
- Production Compose publishes only the reverse proxy host port by default. API, PostgreSQL, Redis, Prometheus, and Grafana stay on the Docker backend network unless the operator explicitly changes the compose file.
- The HTTPS example config is disabled and contains no real certificate. Real certificates, key rotation, and TLS policy are deployment-owner responsibilities.

Known limitations:

- TASK-034 does not add SIEM shipping, distributed tracing backend, alert rules, cloud backup, Kubernetes, Terraform, CD automation, WAF, malware scanning, or automatic data-retention deletion.
- Metrics are in-process for HTTP request counters and reset on API restart. Runtime dependency metrics are point-in-time scrape values.

## TASK-035 Security Review Freeze

- Release version: v1.0.0-rc1.
- TASK-035 reviewed RBAC, secrets, logging, metrics, prompts/context handling, citation payloads, uploads, storage, Docker hardening, reverse proxy behavior, and rate limiting.
- Security scan, dependency audit, regression tests, production runtime validation, metrics non-disclosure checks, external `/metrics` blocking, `/docs` blocking in production, non-root container checks, and failure-path sanitization checks passed.
- Known limitations remain documented: no malware scanning, no PII masking, no automatic chat/audit retention workflow, and sensitive business content can still exist in PostgreSQL by design.

## TASK-034.1 Real LLM Acceptance Security

Deterministic UAT and real LLM acceptance are separate security modes. The fake UAT provider may contain deterministic answer rules for regression, but it is not a real provider and must not be used to claim grounded answer quality.

Local real LLM mode with Ollama or LM Studio keeps selected retrieved document context on the local machine when the provider runs locally. Docker containers must reach the host provider through `host.docker.internal` on Docker Desktop.

External real LLM mode sends selected prompt messages and selected retrieved context to the configured provider. Operators must approve data residency, contractual, and compliance requirements before enabling external providers.

TASK-034.1 logging and observability rules:

- Do not log prompts, retrieved context, user questions, assistant answers, document text, citation excerpts, API keys, Authorization headers, or raw provider request/response bodies.
- Metrics may record provider, model, latency, safe token counts, grounding status, retrieved chunk count, and citation count only.
- Provider failure must return safe normalized errors with no partial Assistant message and no fake-answer fallback.

The acceptance report may contain synthetic local test answers and excerpts. Do not use sensitive enterprise documents for TASK-034.1 acceptance artifacts.