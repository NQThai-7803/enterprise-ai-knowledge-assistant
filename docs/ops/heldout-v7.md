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

When the script does not run from the demo's clone, add `-EnvFile <the demo's .env>`. The last step is to delete the rehearsal's folder: the next `fake` refuses to overwrite it.

## The run

`eaka-pilot` is stopped first, the demo's checks of the day are finished, and at least 2 GB of RAM are free.

| # | Who | Command | What it does |
|---|---|---|---|
| 1 | Owner | `heldout_v7.ps1 prepare` | Starts the stack `eaka-heldout7` from the demo's images, loads corpus v3, and stops unless: the images and settings are those of the lock; the text chunks equal the demo's (count and hash, in the lock); the model runs 100% on the GPU; no port is published and no volume is on disk |
| 2 | Owner | leaves the laptop | Claude Code and every other AI tool are closed |
| 3 | Thịnh | `heldout_v7.ps1 run` | Asks for the passphrase, checks sha256 and count, asks every question once in two groups by reference date, grades, and writes `heldout-v7-public.txt` (counts and ids) |
| 4 | Thịnh | `heldout_v7.ps1 seal` | Writes `results-v7.tar.gz.age`, sealed to the key of the lock. Thịnh copies it to a USB stick |
| 5 | Thịnh | `heldout_v7.ps1 wipe` | Refuses while the results are not sealed. Removes the containers of `eaka-heldout7` and its two memory volumes, unloads the model, and shows that no container or volume of the run is left |
| 6 | Thịnh | calls the owner back | The owner starts `eaka-pilot` again |

- **Time:** 60 questions at the pilot's median of 23.4 s take about 25 minutes. Loading the corpus and starting the API for the second date come on top; they have not been measured. Two hours are kept free.
- **The only volumes that are removed are the two in memory that `prepare` created:** the set with its results, and the uploaded corpus. A volume that is not in memory is never removed. The script never runs `down -v` or any `prune`.

## What counts as the one run

- **Nothing asked yet** (stack, passphrase, sha256, import): fix it and start again. An import error prints item ids only. A changed workbook needs a new sha256 and a new lock commit.
- **Stopped between two questions:** the same command goes on with the questions that have no answer. No question that has an answer is asked again.
- **Power or memory lost during the run:** the answers are gone and nobody has seen them. The owner and Thịnh decide whether to start again, and the report says that it happened.
- **It cannot start on 2027-01-12:** it is not moved without the owner.
- **After the last question v7 is spent.** It is not run again, also not when a blocking fault changes the build on 2027-01-13. The report names the commit that was measured.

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
