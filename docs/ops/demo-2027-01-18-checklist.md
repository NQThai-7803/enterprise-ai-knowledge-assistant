# The demo build `demo-2027-01-18`: update, way back, Redis (written 2026-12-31, not run)

`eaka-pilot`, in its own clone `C:\dev\eaka-pilot`, moves from `demo-2026-12-30` (`100148f`) to `demo-2027-01-18` (DEC-070). Planned for 2027-01-11, only after the owner's yes. Frozen from 2027-01-15.

**Different from T13 (`docs/ops/t13-demo-checklist.md`):**

- **No migration so far:** both builds have the head `20261219_0018`. If a later change adds one, the way back must restore the database.
- **Documents are not processed again.** The stored chunks must be the same before and after.
- **The way back is rehearsed once,** not only written down.

**Never on this stack:** `docker compose down -v`, `demo.ps1 reset`, any `prune`, removing or overwriting an image `demo-*`, or a Start of the whole project in Docker Desktop.

PowerShell, not Administrator, in `C:\dev\eaka-pilot`. Set in every new window:

```powershell
$KEEP = 'C:\dev\eaka-private\demo-0118'; New-Item -ItemType Directory -Force $KEEP | Out-Null
$redis = 'eaka-pilot_redis_data'
$py = "from app.core.config import get_settings as g; s = g(); print(chr(10).join(f'{k.upper()}={getattr(s, k)}' for k in sorted(type(s).model_fields) if k.startswith(('rag_', 'document_table_', 'document_stuck_'))))"
$chunks = 'psql -U $POSTGRES_USER -d $POSTGRES_DB -Atc ''select count(*), md5(string_agg(md5(c::text), chr(44) order by c.id)) from document_chunks c'''
```

## 1. Before

- [ ] The owner has said yes to the update.
- [ ] The tag `demo-2027-01-18` exists, CI is green on it, and the 171 prompts equal those of `demo-2026-12-30` (DEC-070), also with `RAG_ENDED_DOCUMENT_NOTE_ENABLED` on (DEC-071).
- [ ] The three conditions of DEC-071 before the tag hold. **If one does not, the flag stays `false`:** the line of step 4 is left out, and ND-ADM-002 is not uploaded.
- [ ] Funnel is closed. `docker ps --format '{{.Names}}'` shows only `eaka-pilot-*`. At least 2 GB of RAM are free.
- [ ] The state before is saved:

```powershell
git log -1 --format='%h %ci'                                   # 100148f
docker ps -a --filter name=eaka-pilot- --format '{{.Names}} {{.Image}} {{.Status}}' | Set-Content -Encoding UTF8 "$KEEP\before-containers.txt"
docker exec eaka-pilot-api-1 alembic current                   # 20261219_0018 (head)
docker exec eaka-pilot-api-1 python -c $py | Set-Content -Encoding UTF8 "$KEEP\before-settings.txt"
docker exec eaka-pilot-postgres-1 sh -c $chunks | Set-Content "$KEEP\before-chunks.txt"; Get-Content "$KEEP\before-chunks.txt"
$grants = 'psql -U $POSTGRES_USER -d $POSTGRES_DB -Atc ''select u.role, p.permission, count(*) from document_permissions p join users u on u.id = p.user_id group by 1, 2 order by 1, 2'''
docker exec eaka-pilot-postgres-1 sh -c $grants                # grants per role and level; the STAFF lines above VIEW are reported, never changed
```

## 2. Backup

```powershell
docker exec eaka-pilot-postgres-1 sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc -f /tmp/before.dump'
docker exec eaka-pilot-postgres-1 sh -c 'pg_restore -f /dev/null /tmp/before.dump && echo readable'
docker cp eaka-pilot-postgres-1:/tmp/before.dump "$KEEP\before.dump"; docker exec eaka-pilot-postgres-1 rm /tmp/before.dump
docker run --rm --pull never -v eaka-pilot_uploads_data:/data:ro -v "${KEEP}:/backup" alpine tar czf /backup/before-uploads.tgz -C /data .
docker run --rm --pull never -v "${KEEP}:/backup:ro" alpine sh -c 'tar tzf /backup/before-uploads.tgz | grep -vc /$'
Copy-Item .env "$KEEP\before.env"
Get-ChildItem $KEEP -File | Get-FileHash -Algorithm SHA256 | ForEach-Object { "$($_.Hash)  $(Split-Path $_.Path -Leaf)" } | Set-Content "$KEEP\SHA256SUMS.txt"
```

- [ ] The dump prints `readable`. The number of uploaded files is not 0.
- [ ] A second copy of the folder is on another disk. It holds secrets and account data: never in the repository, never in a cloud folder.

## 3. Redis before the update

The check needs Redis stopped: while it writes, the last command in the file can be half there.

```powershell
docker stop eaka-pilot-api-1 eaka-pilot-worker-1 eaka-pilot-chat-worker-1 eaka-pilot-redis-1
docker run --rm --pull never --network none -v "${redis}:/data:ro" --entrypoint sh redis:7-alpine -c 'cp -r /data/appendonlydir /tmp/aof && redis-check-aof /tmp/aof/appendonly.aof.manifest | tail -2'
docker start eaka-pilot-redis-1 eaka-pilot-api-1 eaka-pilot-worker-1 eaka-pilot-chat-worker-1
```

- [ ] `All AOF files and manifest are valid`. If not, go to "Redis does not start" first.

## 4. Code, images, settings

```powershell
git fetch origin --tags; git switch --detach demo-2027-01-18
.\deploy\demo\demo.ps1 build                                   # eaka-backend:demo-<commit>, eaka-frontend:demo-<commit>
docker images --format '{{.Repository}}:{{.Tag}}' | Select-String 'demo-100148f'   # both old images are still there
Add-Content .env "`nRAG_ENDED_DOCUMENT_NOTE_ENABLED=true"       # only when the three conditions of DEC-071 hold
(Select-String -Path .env -Pattern '^RAG_ENDED_DOCUMENT_NOTE_ENABLED=').Count   # 1
Copy-Item .env "$KEEP\new.env"
$img = "eaka-backend:demo-$(git rev-parse --short HEAD)"
docker run --rm --pull never -v "${PWD}\.env:/app/.env:ro" --entrypoint python $img -c $py | Set-Content -Encoding UTF8 "$KEEP\new-settings.txt"
Compare-Object (Get-Content "$KEEP\before-settings.txt") (Get-Content "$KEEP\new-settings.txt")
```

- [ ] The only differences are names that did not exist before. Each new flag is `False`, unless the owner turned it on under DEC-026 and DEC-027. `RAG_ENDED_DOCUMENT_NOTE_ENABLED` may be `True` (DEC-071). `RAG_DIAGNOSTICS_ENABLED` may differ here: compose sets it to `false` later.

## 5. Up

```powershell
.\deploy\pilot\pilot.ps1 up
docker inspect eaka-pilot-migration-1 --format '{{.State.ExitCode}}'   # 0
docker exec eaka-pilot-api-1 alembic current
docker exec eaka-pilot-postgres-1 sh -c $chunks | Set-Content "$KEEP\after-chunks.txt"
Compare-Object (Get-Content "$KEEP\before-chunks.txt") (Get-Content "$KEEP\after-chunks.txt")   # nothing
foreach ($c in 'api', 'worker', 'chat-worker') {
    docker exec "eaka-pilot-$c-1" python -c $py | Set-Content -Encoding UTF8 "$KEEP\settings-$c.txt"
    Compare-Object (Get-Content "$KEEP\settings-api.txt") (Get-Content "$KEEP\settings-$c.txt")  # nothing
}
```

- [ ] The migration container exited with 0. The chunks are the same: count and hash.
- [ ] The three containers have the same settings, and they are those of step 4.
- [ ] **Anything else: stop, go no further, tell the owner.**

## 6. Checks

```powershell
.\deploy\pilot\pilot.ps1 unlock
.\deploy\pilot\pilot.ps1 warmup
.\deploy\pilot\pilot.ps1 check -Quick
```

- [ ] No FAIL line.

## 7. The way back, rehearsed once on 2027-01-11

Back to the old build with the database of step 2, then forward again. Nobody uses the stack in between: whatever was written after step 2 is lost.

```powershell
docker stop eaka-pilot-frontend-1 eaka-pilot-api-1 eaka-pilot-chat-worker-1 eaka-pilot-worker-1   # postgres stays up
docker cp "$KEEP\before.dump" eaka-pilot-postgres-1:/tmp/before.dump
docker exec eaka-pilot-postgres-1 sh -c 'dropdb --force -U $POSTGRES_USER $POSTGRES_DB && createdb -U $POSTGRES_USER $POSTGRES_DB && pg_restore -U $POSTGRES_USER -d $POSTGRES_DB /tmp/before.dump && rm /tmp/before.dump'
git switch --detach demo-2026-12-30                            # the image names follow the commit
Copy-Item "$KEEP\before.env" .env
.\deploy\pilot\pilot.ps1 up                                    # the containers are made again from demo-100148f
docker exec eaka-pilot-postgres-1 sh -c $chunks                # as before-chunks.txt
.\deploy\pilot\pilot.ps1 check -Quick
```

- [ ] The old build passes `check -Quick`. Note how long the way back took.
- [ ] Forward again: `git switch --detach demo-2027-01-18`, `Copy-Item "$KEEP\new.env" .env`, then steps 5 and 6. Without the copy the flag of DEC-071 is lost.
- **On the demo day,** without a migration in between, the way back is only `git switch --detach demo-2026-12-30`, then `pilot.ps1 up`. The database stays. The flag's line in `.env` may stay too: the old build ignores it.
- **Not as in T13's way back,** which makes the PostgreSQL container again from `compose.yaml` alone, with a published port. Here the running container is used.
- **Uploads** are restored from `before-uploads.tgz` only if the volume is lost.

## 8. Before the freeze (2027-01-12 to 14)

Results are ids, statuses and times. What was not run is written down as not run.

- [ ] The 10 accounts log in and list exactly their documents: `check -Quick`.
- [ ] The permission matrix: `check -Matrix <file>`, 5 questions by 10 accounts, 50 answers, 0 citations of a document the account may not read. (`check_demo.py --matrix`, 6 questions by 4 accounts, belongs to `eaka-demo` and its Corpus v2.)
- [ ] A PDF, a PNG and a JPEG uploaded, each `READY`, each deleted afterwards.
- [ ] A document that failed is processed again.
- [ ] The Stop button. Leaving the page while an answer is being written, then coming back.
- [ ] Every question of the demo script, twice: answer, citations, waiting time. An unstable question is reported, not fixed on its own.
- [ ] The waiting time with three people asking at once.
- [ ] **On 2027-01-14, not earlier:** upload the two samples with the values of `deploy/demo/samples/README.md`: `ND-ADM-001`, not yet in force, and `ND-ADM-002`, ended (only when the flag of DEC-071 is on). First these three are finished:
  - [ ] held-out v7;
  - [ ] the permission matrix;
  - [ ] the two evenings of the trial.
- [ ] Ask the two questions of each sample, twice each. An unstable one is left out of the script; if both of a sample are, delete that document.
- [ ] Look at these answers in the interface too. The run on GitHub Actions (DEC-071, condition 3) showed only their text:
  - [ ] the note "Lưu ý: …" is shown in full, with its citation number;
  - [ ] each citation number opens the right document: ND-ADM-001 or ND-ADM-002.
- [ ] **Ask every question of the demo script again** (DEC-071, condition 4). For each one:
  - [ ] no sample among the citations, except in the samples' own questions;
  - [ ] the answer is still right and complete.
  - A question that fails: delete the sample that caused it, then ask the question again.
- [ ] **From this upload on, `pilot.ps1 check` prints FAIL on the lines "lists its twin's documents",** because it expects corpus v3 only, and `n` is higher by the number of samples. No other FAIL line is allowed.
- [ ] A final backup, after the upload: step 2 again, into another folder.

## Turning the laptop off

On 2026-12-29 Redis did not start: its file ended in 608 zero bytes. PostgreSQL's log of those days shows 7 recoveries after an unclean stop, and Redis never got a stop signal. So the containers are stopped before Windows is:

```powershell
docker stop eaka-pilot-frontend-1 eaka-pilot-api-1 eaka-pilot-chat-worker-1 eaka-pilot-worker-1 eaka-pilot-redis-1 eaka-pilot-postgres-1
```

A container stopped by hand does not come back by itself. After the restart:

```powershell
docker start eaka-pilot-postgres-1 eaka-pilot-redis-1 eaka-pilot-api-1 eaka-pilot-worker-1 eaka-pilot-chat-worker-1 eaka-pilot-frontend-1
```

## Redis does not start

**How it looks:** `eaka-pilot-redis-1` restarts again and again, and its log says `Bad file format reading the append only file`:

```powershell
docker ps -a --filter name=eaka-pilot-redis-1 --format '{{.Status}}'; docker logs --tail 3 eaka-pilot-redis-1
```

**What is at stake:** Redis holds the task queue, the events of answers being written and the rate limits. Documents, accounts and chat history are in PostgreSQL.

1. **Stop it and keep a copy.** Nothing is repaired before the copy exists.

```powershell
docker stop eaka-pilot-redis-1
$copy = "$KEEP\redis-$(Get-Date -Format MMdd-HHmm)"; New-Item -ItemType Directory $copy | Out-Null
docker run --rm --pull never --network none -v "${redis}:/data:ro" -v "${copy}:/keep" --entrypoint sh redis:7-alpine -c 'cp -r /data/. /keep/ && ls /keep/appendonlydir'
```

2. **See the damage:** the check of step 3. `diff=` is the number of bytes that the repair cuts off, from the first bad one to the end. On 2026-12-29 it was 608, all zero.
3. **Repair and start:**

```powershell
docker run --rm --pull never --network none -v "${redis}:/data" --entrypoint sh redis:7-alpine -c 'yes | redis-check-aof --fix /data/appendonlydir/appendonly.aof.manifest | tail -2'
docker start eaka-pilot-redis-1; Start-Sleep 10; docker ps --filter name=eaka-pilot-redis-1 --format '{{.Status}}'   # healthy
```

4. **If it still does not start,** set the damaged files aside, and Redis starts empty. Waiting uploads and answers are lost: ask the question again, process the document again.

```powershell
docker stop eaka-pilot-redis-1
docker run --rm --pull never --network none -v "${redis}:/data" --entrypoint sh redis:7-alpine -c 'mv /data/appendonlydir /data/appendonlydir.broken'
docker start eaka-pilot-redis-1
```

5. **Then:** six containers `(healthy)`, a login, an answer with a citation, a test upload to `READY`, deleted afterwards.

**Tried on 2026-12-31** on made-up data in a throwaway container: 20 keys, 608 zero bytes added. Redis refused to start, the check found 608 bytes, the repair kept all 20 keys, and step 4 started with none. The other commands of this page have not been run.
