# Held-out v7: runbook (approved by the owner on 2026-12-31, not run)

**What it is:** one measurement of the demo build on questions kept from the owner and from every development session. It runs **once, on 2027-01-12, before 17:00**, on the owner's laptop, on the configuration already fixed for the demo (DEC-070).

**What it must guarantee:** the owner cannot come across a question, a gold answer or an answer of the system, in a file, on the screen, in a log or in a chat history.

**Limit:** whoever administers a computer can read the memory of what runs on it. Nothing technical prevents that on the owner's own laptop. So Thịnh sits at the laptop from the passphrase to the wipe, and the owner and every AI tool stay away from it.

## Who does what

| Who | What |
|---|---|
| Thịnh | Holds the workbook and the passphrase. Starts the run, seals the results, wipes. Reads the results afterwards |
| Owner | Approves this procedure, commits the lock, prepares the stack, then leaves the laptop. Gets counts and item ids |
| Claude Code | Writes the script and rehearses it on a made-up workbook. No session is open on the laptop during the run |

## Where a question or an answer could be read, and what closes it

| Place | What closes it |
|---|---|
| The workbook on the laptop | It arrives encrypted with a passphrase (`age -p`) that only Thịnh knows. It is decrypted through a pipe into memory, never into a Windows file |
| The set, the answers and the graded results | They stay in a memory volume of the run's own stack. Linux may not swap it (`noswap`), and it is empty as soon as the container that holds it is gone |
| **Chat history in the database** | The run has its own PostgreSQL, in memory. `eaka-pilot` and its database are stopped and never see a question |
| Redis and uploaded files | In memory too. The one disk volume that is mounted is the demo's e5 model cache, read-only |
| The user interface | Not started. No port is published, so no browser can open a history |
| Container logs | Log driver `none` for the whole stack |
| Traces | None. The images run as built, without the diagnostic patches of the dev runs |
| Swap inside Docker | `memswap_limit` equal to `mem_limit`: the containers cannot swap |
| Ollama's log on Windows | `OLLAMA_DEBUG` must not be set. The rehearsal searches the log for its own question |
| The screen | The scripts print item ids, statuses, seconds and counts. An error shows its type and item ids; its text goes into the sealed results |
| The results file | Sealed to Thịnh's `age1…` key. The owner cannot open it |

**Tried on 2027-01-01, with one small container and no stack:** the encrypted workbook through the pipe into memory, the import, an import error without its text, the sealing, the refusal to wipe unsealed results, the wipe, and the search (it finds a word planted for it).

**Tried on 2027-01-01, a second time,** after Thịnh's finding on the reference dates. The real code of `run` up to the first question, on two small containers; the checks of the stack and of the GPU were left out, and the made-up workbook was opened with a key file:

| Made-up workbook | Run 1 | Run 2 |
|---|---|---|
| One wrong date, the script as it was (`bfc8e20`) | stops | **would ask the first question** |
| One wrong date, the script now | stops | stops |
| Right dates | would ask | would ask, without a second import |
| The lock of another workbook, the set already imported | stops | stops |
| `prepare` did not finish | stops | stops |

Also tried: a seal that fails leaves no sealed file, and `wipe` still refuses; a seal that succeeds opens with the key; another model than the lock's, or `OLLAMA_DEBUG`, stops the run.

**Thịnh has not approved the script yet** (step 6 of "Before 2027-01-12").

**Not tried yet:** the stack itself, a question, the passphrase prompt, the memory it needs. The rehearsal below has to prove them.

Not covered: Windows may write part of Docker's memory to `pagefile.sys`. Reading it takes forensic tools.

## Before 2027-01-12

| # | Who | What | By |
|---|---|---|---|
| 1 | Owner | Approve this procedure | done, 2026-12-31 |
| 2 | Thịnh | Write the workbook in the template of v5 (`docs/ops/heldout-v5.md`, "What the test team delivers"), ids `HO7-001`, `HO7-002` and so on. Compare it with the dev sets: `question_leak.py heldout` | 2027-01-09 |
| 3 | Claude Code | The script `scripts/eval/heldout_v7.ps1` and its compose overlay (done, 2027-01-01), then the first rehearsal | 2027-01-05 |
| 4 | Thịnh | Encrypt: `age -p -o heldout_v7.xlsx.age heldout_v7.xlsx`. Send the `.age` file, the sha256 of the workbook, the item count, the `age1…` key and the result lines of step 2. Never the passphrase | 2027-01-10 |
| 5 | Owner | With `eaka-pilot` running on the demo build: `heldout_v7.ps1 lock -Sha256 … -Items … -Recipient …` writes `docs/eval/heldout-v7.lock` (sha256, count, key, image, model, settings without secrets, the count and hash of the demo's text chunks). Commit it | 2027-01-11 |
| 6 | Thịnh | Review `heldout_v7.ps1`, because they type the passphrase into it. The real run uses the version they reviewed: a later change needs their review again | before the run |
| 7 | Owner | The second rehearsal, on the images of the demo build | 2027-01-11 |

**Two rehearsals.** The first, on 2027-01-05, is the full one, on images that are already on the laptop. The second, on 2027-01-11, is a short repeat on the images of the demo build.

**The first rehearsal writes down the peak of memory:** the lowest free RAM of Windows and the highest use of each container. The 2 GB asked for below are corrected to it.

**The first rehearsal starts with a workbook that has a wrong date** (owner, 2027-01-01): the run must stop before the first question, twice. Then `wipe -Discard`, then the whole procedure on the right workbook.

**Each rehearsal** runs all four commands on a made-up workbook of three questions, each with a word that exists nowhere else. After the wipe, that word is searched in every file written since `prepare` in the Docker logs, Ollama's logs, the temporary folder, `C:\dev\eaka-private` (never the folders of v5, v6 and v7), the clone and the PowerShell history, and no Docker volume of the run may be left. **It must be found nowhere.** A file that cannot be read is named. The passphrase prompt is tried there too: typing it while the output goes through a pipe has not been tested.

**The commands of a rehearsal,** all with `-Rehearsal`, which keeps its files in `C:\dev\eaka-private\heldout-v7-rehearsal`. Only two of them ask for a passphrase, so only those need a person at the keyboard:

| # | Who types | Command | |
|---|---|---|---|
| 1 | a person | `heldout_v7.ps1 fake -Rehearsal` | makes the workbook and a key; `age` asks for a passphrase, typed twice. Never empty: `age` would then make one up and print it |
| 2 | Claude Code | `docker start` of postgres, redis and api of `eaka-pilot`; `heldout_v7.ps1 lock -Rehearsal -Sha256 … -Items 3 -Recipient …`; `docker stop` of the same three | reads the settings and the text chunks of the demo; writes nothing to it |
| 3 | Claude Code | `heldout_v7.ps1 prepare -Rehearsal` | needs every other container stopped |
| 4 | a person | `heldout_v7.ps1 run -Rehearsal` | asks for the passphrase of step 1, once |
| 5 | Claude Code | `heldout_v7.ps1 seal -Rehearsal`, then `wipe -Rehearsal` | as on 2027-01-12 |
| 6 | Claude Code | `heldout_v7.ps1 search -Rehearsal` | must end with "the word was found nowhere" |

**The pass with the wrong date, before the table above** (2027-01-05 only). `-WrongDate` keeps its files in a folder of its own, `heldout-v7-rehearsal-wrong-date`, and every command of this pass carries it:

| # | Who types | Command | Expected |
|---|---|---|---|
| a | a person | `heldout_v7.ps1 fake -Rehearsal -WrongDate` | as step 1; HO7-003 gets the date 2027-01-16, which the import accepts |
| b | Claude Code | `lock -Rehearsal -WrongDate …`, in the same start of `eaka-pilot` as step 2 | both locks are made at once |
| c | Claude Code | `prepare -Rehearsal -WrongDate`, timed | READY |
| d | a person | `run -Rehearsal -WrongDate` | asks for the passphrase, then stops: `another reference date than …: ['HO7-003']` |
| e | Claude Code | the same command again | no passphrase is asked, and it **stops at the same place**. No line of an answer in d or e |
| f | Claude Code | `wipe -Rehearsal -WrongDate`, then the same with `-Discard` | the first refuses, the second wipes |

**When `prepare` of step c takes more than 30 minutes, steps d to f are left out** and the corpus is not loaded a second time. The result of the small containers of 2027-01-01 (below) stands for them, and the record of the rehearsal says so. The stack then serves the right workbook, because the two locks differ only in the sha256 of the workbook: copy `started.txt` and `memory.csv` into `heldout-v7-rehearsal`, and go on with step 4. This way on has not been tried.

When the script does not run from the demo's clone, add `-EnvFile <the demo's .env>`. The last step is to delete the rehearsal's folder: the next `fake` refuses to overwrite it.

## The run

`eaka-pilot` is stopped first, the demo's checks of the day are finished, and at least 2 GB of RAM are free.

| # | Who | Command | What it does |
|---|---|---|---|
| 1 | Owner | `heldout_v7.ps1 prepare` | Starts the stack `eaka-heldout7` from the demo's images, loads corpus v3, and stops unless: the images and settings are those of the lock; the text chunks equal the demo's (count and hash, in the lock); the model runs 100% on the GPU; no port is published and no volume is on disk |
| 2 | Owner | leaves the laptop | Claude Code and every other AI tool are closed |
| 3 | Thịnh | `heldout_v7.ps1 run` | Asks for the passphrase, checks sha256, count and reference dates, asks every question once in two groups by reference date, grades, and writes `heldout-v7-public.txt` (counts and ids) |
| 4 | Thịnh | `heldout_v7.ps1 seal` | Writes `results-v7.tar.gz.age`, sealed to the key of the lock. Thịnh copies it to a USB stick |
| 5 | Thịnh | `heldout_v7.ps1 wipe` | Refuses while the results are not sealed. Removes the containers of `eaka-heldout7` and its two memory volumes, unloads the model, and shows that no container or volume of the run is left |
| 6 | Thịnh | calls the owner back | The owner starts `eaka-pilot` again |

- **Time:** 60 questions at the pilot's median of 23.4 s take about 25 minutes. Loading the corpus and starting the API for the second date come on top; they have not been measured. Two hours are kept free.
- **The only volumes that are removed are the two in memory that `prepare` created:** the set with its results, and the uploaded corpus. A volume that is not in memory is never removed. The script never runs `down -v` or any `prune`.

## What counts as the one run

- **Nothing asked yet** (stack, passphrase, sha256, import, reference dates): fix it and start again. An import error prints item ids only. A changed workbook needs a new sha256 and a new lock commit: "When a reference date is wrong", below.
- **Stopped between two questions:** the same command goes on with the questions that have no answer. No question that has an answer is asked again.
- **Power or memory lost during the run:** the answers are gone and nobody has seen them. The owner and Thịnh decide whether to start again, and the report says that it happened.
- **It cannot start on 2027-01-12:** it is not moved without the owner.
- **After the last question v7 is spent.** It is not run again, also not when a blocking fault changes the build on 2027-01-13. The report names the commit that was measured.

## When a reference date is wrong

`run` stops with `another reference date than ['2026-12-15', '2027-01-15']: [ids]`. It does so every time, before the first question. **These steps are only for a run that asked nothing:** no line `HO7-… ANSWERED`, `NO_ANSWER` or `INFRA_ERROR` was printed. After such a line, the workbook is not changed any more, and the owner and Thịnh decide.

1. **Thịnh:** `heldout_v7.ps1 wipe -Discard`. Without `-Discard` it refuses, because the set is in memory and no results are sealed. Nothing is lost: there are no answers.
2. **Thịnh, on their own machine:** corrects only the dates of the ids that were named, encrypts the workbook again, and sends the new `.age` file, its sha256 and the item count. The `age1…` key stays.
3. **Owner:** puts the new `heldout_v7.xlsx.age` in the place of the old one.
4. **Owner, the old lock file:** `lock` refuses while `docs\eval\heldout-v7.lock` exists, and nobody edits that file by hand. Start postgres, redis and api of `eaka-pilot`, then:

   ```powershell
   Remove-Item docs\eval\heldout-v7.lock
   .\scripts\eval\heldout_v7.ps1 lock -Sha256 <new> -Items <n> -Recipient <age1...>
   git diff --stat                            # this one file
   git diff docs/eval/heldout-v7.lock         # only sha256, and frozen_at on another day
   git add docs/eval/heldout-v7.lock
   git commit -m "docs(eval): a new lock of held-out v7, a reference date was corrected"
   ```

   One commit replaces the old lock with the new one, and git keeps the old one. The commit comes before `prepare`, which refuses a clone with uncommitted changes. When another line than these two differs, the demo's configuration has changed since the first lock: stop.
5. Stop `eaka-pilot`, then `prepare` and `run` as in the table above. The report names both sha256 and the reason.

In a rehearsal the lock lies in the rehearsal's folder, and is deleted together with it.

When `lock` itself fails, it can leave a lock file that is empty or cut short. Every other command refuses such a file. Remove it and run `lock` again.

## Checks that a second run repeats

The script was read for this on 2027-01-01, after Thịnh found that the reference dates were checked only by the run that imported the workbook.

| Check | Before | Now |
|---|---|---|
| Reference dates | only by the run that imports | by every run, before the first question |
| sha256 of the workbook against the lock | only by the run that imports | by every run |
| Ollama's model against the lock, and `OLLAMA_DEBUG` | only by `prepare`; the report printed the model of the lock | by every run |
| Text chunks and access matrix | only by `prepare`. When it failed there, the stack stayed up and `run` accepted it | `prepare` leaves a mark in memory as its last step, and `run` refuses a stack without it |
| The sealed file is whole | a seal that was cut short left a file, and `wipe` took it for sealed results | the file gets its name only after the check |
| Settings, image, memory, log driver, ports | by every run, and again for each date | the same |
| The API ranks by the right date; an answered question is not asked again | by every run | the same |
| Free RAM, a clean clone, other containers stopped | only by `prepare` | the same: they do not change an answer. The report prints the lowest free RAM and the commit |
| "It ran already" | looks for `heldout-v7-public.txt`, which a run writes at its end | the same. **A run that stopped after some answers and was then wiped with `-Discard` can be started again:** the script does not prevent it. The rule is under "What counts as the one run" |

## Afterwards

- **Thịnh reads on their own machine** every item graded wrong or false refusal, the `number_word` items, and the yes/no answers marked `to_read` (DEC-067). They send, per item id: the automatic category, the category after reading, and the reason (`unit`, `number_word`, `conclusion` or `other`). **They read the results themselves, without any AI tool.**
- **The report, `docs/eval/heldout-v7-report.md`,** gives:
  - the date, commit, images, hardware, sha256 and item count;
  - who wrote the questions, and with which tool. The word "independent" is not used for a set that an AI tool wrote (see the correction in the v5 report);
  - the counts, automatic and after reading, overall and per group;
  - what one run on one laptop cannot show.
- **Nothing is designed or changed because of a v7 item** (DEC-012).
- **A leak stops the demo build.** Thịnh gives the item id and the document code, and the fault is reproduced with a question made up for it.

## Approved by the owner on 2026-12-31

1. Thịnh is alone at the laptop from the passphrase to the wipe, in the owner's Windows session.
2. What counts as the one run, as above.
3. No trace is kept, so a wrong answer cannot be traced to a layer later.

Added with the approval: the first rehearsal before 2027-01-10 with its peak of memory, the review of the script by Thịnh, and the reading without an AI tool.
