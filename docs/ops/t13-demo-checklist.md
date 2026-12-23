# T13: the final demo build from `main` (2026-12-26)

The pilot stack `eaka-pilot`, in its own clone `C:\dev\eaka-pilot`, moves from the pilot's build to `main`. Same data, same 10 accounts. Written on 2026-12-18 and **not run**: nothing here has been built or brought up yet.

**What changes since the pilot clone's commit** (`25cc1e3`, 2026-12-13; its last migration is `20261129_0015`):

- **Migrations:**
  - `20261218_0016` (chunk page offsets, T23a);
  - `20261219_0017` (chat message suggestions, T10);
  - `20261219_0018` (document error code, BR-7).
  The pilot needs all three, not only 0017 and 0018. `up` runs them through the `migration` container.
- **Documents:** the stored chunks have no page offsets, so a citation shows the old page until the documents are reprocessed (T23a).
- **Flags whose default is now `true`:**
  - `RAG_CLAIM_SOURCE_REBIND_ENABLED` (DEC-060);
  - `RAG_FOLLOW_UP_STRICT_CUES_ENABLED` (DEC-063);
  - `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` (DEC-059, once its PR is merged).
- **Flags that stay `false`:** `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED` (DEC-061, DEC-062) and `RAG_CLARIFY_SUGGESTIONS_ENABLED` (DEC-064).
- **Restart policy:** compose now sets `unless-stopped` for the six long-running containers and `no` for the migration and the seed (T09).
- **Other changes:** a 25 MB upload limit, also in nginx (BR-19), and feedback counts only for a Manager (T06).

Never on this stack: `docker compose down -v`, `demo.ps1 reset`, a Start of the whole project in Docker Desktop (DEMO.md, "Trước mỗi buổi chạy thử"). PowerShell (not Administrator) in `C:\dev\eaka-pilot`, unless a step says otherwise. Every file this checklist writes goes to a directory outside the repository, written `$T13` below:

```powershell
$T13 = 'C:\dev\eaka-private\t13'; New-Item -ItemType Directory -Force $T13 | Out-Null
$py = "from app.core.config import get_settings as g; s = g(); print(chr(10).join(f'{k.upper()}={getattr(s, k)}' for k in sorted(type(s).model_fields) if k.startswith('rag_')))"
$want = @(  # the owner's table (step 6), as $py prints it
    'RAG_POLARITY_TOPIC_SENTENCES_ENABLED=True', 'RAG_QUESTION_PERSON_CUES_ENABLED=True',
    'RAG_NUMBERS_QUESTION_PREMISE_ENABLED=True', 'RAG_GROUNDING_WORD_PAIRS_ENABLED=True',
    'RAG_CLAIM_SOURCE_REBIND_ENABLED=True', 'RAG_FOLLOW_UP_STRICT_CUES_ENABLED=True',
    'RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED=True',
    'RAG_RESTORE_QUESTION_DIACRITICS_ENABLED=False', 'RAG_CLARIFY_SUGGESTIONS_ENABLED=False')
```

`$py` prints every `RAG_*` setting as the process sees it (its environment, then `.env`, then the code's default). It prints no other setting, so no secret.

## Before T13

- [ ] The PRs meant for the demo are merged, and CI on `main` is green. Note the commit: `git ls-remote origin refs/heads/main`. That commit is the one the demo runs.
- [ ] **The UI follows T06:** the feedback page asks `GET /api/v1/feedback/summary` for a Manager (`docs/ui/backend-requests.md`). Without it, a Manager sees an error there.
- [ ] **The 10 pilot accounts:** if `pilot.ps1 lock` ran after 23/12, they cannot log in. Step 9 runs `pilot.ps1 unlock` before the smoke test.
- [ ] The machine: no other stack running (`docker ps --format '{{.Names}}'` shows only `eaka-pilot-*`), at least 1 GB of RAM free, and Funnel closed (`deploy\pilot\pilot-close.ps1`, Administrator).

## 1. The state before

```powershell
git log -1 --format='%h %ci'                                   # 25cc1e3, unless it moved
docker ps --format '{{.Names}} {{.Image}} {{.Status}}' | Set-Content -Encoding UTF8 "$T13\before-containers.txt"
docker exec eaka-pilot-api-1 alembic current                   # 20261129_0015 (head)
docker exec eaka-pilot-api-1 python -c $py | Set-Content -Encoding UTF8 "$T13\before-rag.txt"
```

- [ ] Note the two image tags the api and the frontend run, from `before-containers.txt`, and keep both images: they are the way back.
  - They may not be `demo-25cc1e3`: the clone was moved after the last build (DEMO.md, "Trong 17-23/12").
  - The commit in their tag is the one to go back to.

## 2. Backup

The database, the uploads volume and the `.env`, all outside the repository:

```powershell
docker exec eaka-pilot-postgres-1 sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/pre-t13.dump'
docker cp eaka-pilot-postgres-1:/tmp/pre-t13.dump "$T13\pre-t13.dump"; docker exec eaka-pilot-postgres-1 rm /tmp/pre-t13.dump
docker run --rm -v eaka-pilot_uploads_data:/data:ro -v "${T13}:/backup" alpine tar czf /backup/pre-t13-uploads.tgz -C /data .
Copy-Item .env "$T13\pre-t13.env"
```

- [ ] `pre-t13.dump` and `pre-t13-uploads.tgz` are not empty.
- [ ] `pre-t13.env` holds secrets: it stays in `C:\dev\eaka-private`.

## 3. Code and images

```powershell
git fetch origin; git switch main; git pull --ff-only
git rev-parse --short HEAD                                     # the commit noted before T13
.\deploy\demo\demo.ps1 build                                   # eaka-backend:demo-<commit>, eaka-frontend:demo-<commit>
```

Build with nothing else running: the machine is short of RAM.

## 4. The flags, decided before `up`

The `.env` of the clone is never rewritten (`demo.ps1 init` keeps it), and it came from the `.env.example` of its day. A `RAG_*` line in it overrides `main`'s default. So compare, before `up`, what the new image would run with this `.env` against what it runs with `main`'s `.env.example`:

```powershell
$img = "eaka-backend:demo-$(git rev-parse --short HEAD)"
$expected = docker run --rm -v "${PWD}\.env.example:/app/.env:ro" --entrypoint python $img -c $py
$pilot = docker run --rm -v "${PWD}\.env:/app/.env:ro" --entrypoint python $img -c $py
Compare-Object $expected $pilot                                # nothing, or only lines the owner wants
$want | Where-Object { $_ -notin $pilot }                      # nothing: the table of step 6
```

- [ ] Each difference is a `RAG_*` line of `.env`. Remove it unless the owner wants it on the demo, then compare again. Edit `.env` in an editor that saves UTF-8 (DEMO.md: `CHAT_NO_ANSWER_MESSAGE` is Vietnamese).
- [ ] **No row of step 6's table differs in `$pilot`.** If one does, fix `.env` and compare again; do not run `up` until none does.

## 5. Up, and the migrations

```powershell
.\deploy\pilot\pilot.ps1 up                                    # demo.ps1 up, then the 11 pilot passwords
docker inspect eaka-pilot-migration-1 --format '{{.State.ExitCode}}'   # 0
docker exec eaka-pilot-api-1 alembic current                   # 20261219_0018 (head)
```

- [ ] `up` ends with `demo up: http://127.0.0.1:18480` and `apply: 11 passwords set, 2 accounts locked`.
- [ ] The migration container exited with 0, and the database is at `20261219_0018 (head)`.

## 6. The flags the stack runs

The same print in the three containers that read the settings:

```powershell
foreach ($c in 'api', 'worker', 'chat-worker') {
    docker exec "eaka-pilot-$c-1" python -c $py | Set-Content -Encoding UTF8 "$T13\rag-$c.txt"
}
Compare-Object (Get-Content "$T13\rag-api.txt") (Get-Content "$T13\rag-worker.txt")        # nothing
Compare-Object (Get-Content "$T13\rag-api.txt") (Get-Content "$T13\rag-chat-worker.txt")   # nothing
Compare-Object (Get-Content "$T13\rag-api.txt") ($pilot -replace '^RAG_DIAGNOSTICS_ENABLED=True$', 'RAG_DIAGNOSTICS_ENABLED=False')
```

**Expected after `up`,** in each of the three:

| Flag | Value | Decided by |
|---|---|---|
| `RAG_POLARITY_TOPIC_SENTENCES_ENABLED` | `True` | Việc 9 |
| `RAG_QUESTION_PERSON_CUES_ENABLED` | `True` | Việc 9 |
| `RAG_NUMBERS_QUESTION_PREMISE_ENABLED` | `True` | Việc 9 |
| `RAG_GROUNDING_WORD_PAIRS_ENABLED` | `True` | Việc 9 |
| `RAG_CLAIM_SOURCE_REBIND_ENABLED` | `True` | DEC-060 |
| `RAG_FOLLOW_UP_STRICT_CUES_ENABLED` | `True` | DEC-063 |
| `RAG_CLAIM_NUMBERS_IN_EVIDENCE_ENABLED` | `True` | DEC-059, DEC-065 |
| `RAG_RESTORE_QUESTION_DIACRITICS_ENABLED` | `False` | DEC-061, DEC-062 |
| `RAG_CLARIFY_SUGGESTIONS_ENABLED` | `False` | DEC-064 |

```powershell
foreach ($c in 'api', 'worker', 'chat-worker') {
    $off = $want | Where-Object { $_ -notin (Get-Content "$T13\rag-$c.txt") }
    if ($off) { "STOP ${c}: $($off -join ', ')" } else { "${c}: the 9 flags as expected" }
}
```

- [ ] **Any row that differs, in any of the three: stop.** Go no further (no reprocessing, no smoke test) and tell the owner. The way back is at the end.
- [ ] The three containers print the same lines, the same as `$pilot` in step 4. `RAG_ANSWER_MODE=simple` (DEC-040) and `RAG_DIAGNOSTICS_ENABLED=False` (set by `deploy/demo/compose.demo.yaml`) are among them.
- [ ] `rag-api.txt` goes in the T13 report, as the record of what the demo runs.

## 7. Reprocess the documents (T23a)

```powershell
docker exec eaka-pilot-api-1 python -m app.scripts.reprocess_documents            # the list: <n> document(s)
docker exec eaka-pilot-api-1 python -m app.scripts.reprocess_documents --apply    # each line "queued"; exit 0
```

The worker processes them again: UPLOADED, then READY. Run the list again every minute or two, until it prints `0 document(s)`.

- [ ] `0 document(s)`. Every document is READY again: the check in step 9 lists each account's documents.
- [ ] A document left FAILED: note its `error_code` (BR-7) and stop before step 9.

## 8. Restart policy

```powershell
docker ps -a --filter name=eaka-pilot- --format '{{.Names}}' | ForEach-Object { docker inspect $_ --format '{{.Name}} {{.HostConfig.RestartPolicy.Name}}' }
```

- [ ] `unless-stopped` for postgres, redis, api, worker, chat-worker and frontend.
- [ ] `no` for the migration and the seed (`uat-v2-accounts`).
- [ ] Docker Desktop starts at sign-in (DEMO.md, `"AutoStart": true`).

## 9. Smoke test on the 10 accounts

```powershell
.\deploy\pilot\pilot.ps1 unlock                                # the 10 accounts active again; prints each before and after
.\deploy\pilot\pilot.ps1 warmup                                # loads the LLM and the chat worker's models
.\deploy\pilot\pilot.ps1 check -Quick                          # question file from PILOT_MATRIX_FILE
```

- [ ] `unlock` prints `after:` with all 10 `pN.pilot@example.test active`, then `unlock: <n> accounts unlocked, <10 - n> already active`. It sets no password and prints none. Run again, it unlocks 0.

`check -Quick` covers, with IDs and statuses only:
- each of the 10 accounts logs in and lists exactly its documents, with 403 or 404 on every other one;
- 5 answers, one per role (staff, manager, hr, legal, ceo), with the stream and the background answer;
- the login limit;
- nginx;
- `manager.uat` and `staff.uat` locked, and `admin.uat` without its demo password.

- [ ] No FAIL line. Before T13 the same check through Funnel gave 32 of 32.
- [ ] Optional, about 25 minutes: `check -Matrix <file>`, 50 answers across the 10 accounts, 0 citations of a document the account may not read.

## 10. After

- [ ] The T13 report: the commit, the two image tags, `alembic current`, `rag-api.txt`, the number of documents reprocessed, and the result of `check`.
- [ ] Funnel stays closed until the owner opens it for the demo (`pilot-open.ps1`).
- [ ] The old images and the files of step 2 stay until the owner accepts the demo.

## The way back, if step 5, 7 or 9 fails

Only with the owner's go-ahead: it replaces the database with the dump of step 2.

Set first, from step 1: `$env:DEMO_BACKEND_IMAGE` and `$env:DEMO_FRONTEND_IMAGE` to the two old tags, and `$old` to the commit in them.

```powershell
.\deploy\pilot\pilot.ps1 down                                  # no -v: the volumes stay
git switch --detach $old; Copy-Item "$T13\pre-t13.env" .env
docker compose -p eaka-pilot -f compose.yaml up -d postgres
docker cp "$T13\pre-t13.dump" eaka-pilot-postgres-1:/tmp/pre-t13.dump
docker exec eaka-pilot-postgres-1 sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB" && pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/pre-t13.dump'
.\deploy\pilot\pilot.ps1 up                                    # the old images, by the two variables
```

- The uploads do not change in T13: reprocessing reads the stored files and writes chunks to the database.
- Restore `pre-t13-uploads.tgz` only if the volume is lost.
- The old compose files give the restart policy `no`. Set `unless-stopped` again with `docker update --restart unless-stopped` on the six containers (DEMO.md).
