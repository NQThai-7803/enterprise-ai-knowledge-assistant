# Questions about a document with several versions: design (2026-12-26)

**Status:** part 4 was added on 2026-12-31 and measured on 2027-01-01: it fails point 4 of its rule, so its flag stays off. The five proposals at the end were approved by the owner on 2026-12-26. Part 1 is built, behind its flag (off): `app/retrieval/version_chains.py`, `document_repository.version_chains`, `GroundedAnswerService._simple_apply_versions`. Parts 2 and 3 have no code. DEC-066, second task, step 2. The demo stays on its tag; nothing here touches it.

**What this adds to `RAG_VERSION_AWARE_ENABLED`** (DEC-044, DEC-050), which only compares versions that the question's own retrieval returned:

| Part | Case | Flag, default `false` | Decision |
|---|---|---|---|
| 1 | The version that applies is not among the retrieved chunks at all | `RAG_VERSION_COUNTERPART_ENABLED` | Build |
| 2 | It is there, but without the passage that the dropped version had | `RAG_VERSION_PASSAGE_SWAP_ENABLED` | **Do not build now** |
| 3 | The question asks about an old version, or compares two | `RAG_VERSION_QUESTION_ENABLED` | Build after part 1, in its own PR |
| 4 | The versions that do not apply take places among the candidates | `RAG_VERSION_FILTER_IN_QUERY_ENABLED` | Built and measured: no gain, **the flag stays off** |

Each part needs `RAG_VERSION_AWARE_ENABLED=true` and the simple answer mode. All example documents and questions here are invented.

## What happens today

`_versions_that_apply` drops one of two versions only when both are in the 50 retrieved chunks and one names the other in `supersedes_document_id`.

- **Only the old version is retrieved, the new one is in force:** the answer states the old rule.
- **Only the new version is retrieved, not yet in force:** the answer states the coming rule, with the DEC-044 note, although an older version applies.
- **Versions 1 and 3 are retrieved, not 2:** neither names the other, so both reach the prompt.
- **A question about the old version:** its chunks are dropped, and the answer comes from the version that applies.

## Terms

- **Chain:** the documents joined by `supersedes_document_id`, in either direction, any number of steps.
- **Member:** a document of the chain that is READY, passes `build_accessible_document_filter` for the asker, and passes `answer_document_filter` (no DRAFT).
- **Version that applies to the asker**, on `retrieval_as_of()`: among the members that have started (no `effective_from`, or one not after the date), the one that no other started member replaces, directly or through others.
  - No started member: the one that starts first. It keeps its DEC-044 note.
  - Two members that replace the same one and have both started: both stay, as today.
  - A loop (A replaces B, B replaces A; the API refuses only a document that replaces itself): nothing is dropped. Today both would be.
- **A missing `effective_from` counts as started,** as today. The uploader's metadata decides; nothing is read from the text.

### Lifecycle and end dates

**Only links and start dates decide which version applies, as today.** A newest version that is ARCHIVED or past its `effective_to` is no longer in force. It is still the version that applies here: it pushes the older ones out.

| State of a version | Today (read in the code; the filter run on each state) | With the flag |
|---|---|---|
| Lifecycle SUPERSEDED or ARCHIVED | Retrieved like any other; it only loses ties in the ranking. The filter ignores it, so an ARCHIVED 2.0 drops 1.0. The source line in the prompt still says "in force", then "lifecycle: ARCHIVED" | The same |
| `effective_to` in the past | The same, and the source line says "no longer in force". The person asking is told only with `RAG_ENDED_DOCUMENT_NOTE_ENABLED` (below) | The same |
| Lifecycle DRAFT | Never retrieved (`RAG_DRAFT_DOCUMENT_POLICY=exclude`, the default) | Not a member |
| Processing status ARCHIVED, or any other than READY | Never retrieved | Not a member |

- **An ended version does not bring back the one it replaced.** Answering from 1.0 would present a replaced rule as valid.
- **The lifecycle of the old version cannot settle it.** ACTIVE is the upload default, and uploading 2.0 does not change 1.0, so a replaced version is usually still ACTIVE.
- **What part 1 adds:** the same version is used whether or not the first retrieval found it. If only 1.0 is retrieved, an ARCHIVED or ended 2.0 is looked up like any other. Today that answer comes from 1.0.
- **Known limit:** when 1.0 really should apply again (2.0 was temporary, or uploaded by mistake), the uploader removes the link or deletes 2.0. A deleted document is not a member.
- **The lifecycle and end date of 1.0 itself are not a leak.** Someone who may read only 1.0 already sees them on its page.

### The note on a document that has ended

**Built on 2027-01-01 behind `RAG_ENDED_DOCUMENT_NOTE_ENABLED`, default `false`** (`_with_validity_notes` in `grounded_answer_service.py`). An answer that cites a document past its end date gets one more sentence: "Lưu ý: SK-XE v2.0 đã hết hiệu lực sau ngày 31/05/2031 [1]."

- **When:** the answer is not a refusal, and it cites a document whose `effective_to` is before `retrieval_as_of()`. On the last day itself the document is still in force, so there is no note. One sentence per document. A document gets this note or the DEC-044 note, never both.
- **Where the date comes from:** the uploader's metadata, never the text of the document. Without `effective_to` there is no note.
- **Who writes it:** the backend, after the answer is validated. The LLM neither writes it nor reads anything new.
- **What it never says:** that a newer version exists. That holds also when the person may read it, so the sentence is the same for everyone and tells nobody about a hidden document. Nothing is logged or counted.
- **Not covered:** an ARCHIVED document without an end date. The prompt calls it "in force" today, and correcting that would change the prompt.

**Measured on 2027-01-01, no LLM:**

| Check | Result |
|---|---|
| The 171 dev prompts, flag off and on | 171/171 equal, by hash |
| The same against the tag `demo-2026-12-30` | 171/171 equal |
| Control: two retrieved chunks change places | 156 prompts differ |
| Dev answers that could change, if the LLM cited every source it was given | 0/171 |
| Control: every document given an end date in the past | 171/171 change |

**The dev sets show that the flag does no harm there, not that it helps.** Only ND-HR-003 v2.0 has an end date, and v2.1 takes its place in every prompt after that date.

## The permission rule

**A person who may not read a version must get the answer they would get if it had never existed.** Had a version in the middle never existed, the one after it would replace the one before it directly.

- **The members come from one SQL query, with the permission filter inside it.** It returns no id, code, title or date of a hidden document.
- **The query walks through a hidden document's link.** With version 2 hidden, 3 still replaces 1 for someone who may read both. The other choice, stopping at the hidden link, puts versions 1 and 3 in one prompt.
- **Accepted by the owner, 2026-12-26:** this person can learn that 3 replaces 1, two documents they may already read. They do not learn that there is a version between them.
- **Nothing is said or counted about a hidden version:** no note, no log line, no metric, no "a newer version exists". The extra retrieval runs only for a member, so its time reveals nothing either.
- **The cost, accepted:** that person may get an outdated rule, with no warning. The remedy is outside the answer path: an admin check that lists the versions with fewer readers than the version they replace. Not part of this work.

**Found while reading, fixed in #194:** `DocumentSafeResponse` returned `supersedes_document_id` to every reader of the new version, and the document page links to it. Someone who may not read the old version learned that it exists. This is the old version, not the one in force. They now get `null`.

## Part 1: the version that applies is missing

**When:** a chain has a retrieved chunk, and none of the retrieved chunks belongs to the version that applies to the asker. Otherwise there is no extra retrieval.

1. After the first retrieval, one query gives the members of every chain that a retrieved document belongs to.
2. For the missing versions, one more hybrid retrieval with the same question, the same permission filter, and `document_id IN (...)` added to both branches.
3. **Places are kept.** The best chunk found takes the place of the first chunk of the other versions, the second takes the next, and so on. Places left over disappear. Scores from two retrievals are not comparable; places are.
4. The other versions' chunks are dropped, as today when both are retrieved.
5. Selection (5 sources, 2 per document), prompt and validation are unchanged.

**When the extra retrieval fails:** a warning, and only the retrieved versions are compared, as today. **When it finds nothing:** the other versions are dropped all the same. The version that applies was searched and does not hold the rule, so a refusal is right.

**With the flag on, the chain replaces the direct link in the filter,** so versions 1 and 3 are recognised without 2.

**The notes read the facts of the retrieved documents only,** a version looked up included. `_with_version_notes` also notes a document that another one in `facts` replaces. Passing it members that were not retrieved would change prompts that must not change.

**A link to a document that is not a member counts as no link in the notes.** Today the link alone gives a new version without dates its line in the prompt, even when the old version is hidden from the asker. The prompt would then differ with and without the hidden version.

**Cost:** one small query per question. The extra retrieval, only when triggered, is about 0.3 s (274 ms median on the laptop, `docs/eval/runs/t07-no-diacritics.md`). No migration.

**Known limit:** the missing versions of several chains share one extra retrieval, so a weak one can be crowded out. If that is seen, one retrieval per document.

### The 91 dev prompts stay the same, byte for byte

Saved traces, no LLM. ND-HR-003 (2.0 and 2.1) is the only chain in corpus v3, and `repro_hv4_dev` has none.

| Set | Item runs | Both versions retrieved: no extra retrieval | Neither in the top 20, the 5 sources already chosen above | One version only |
|---|---|---|---|---|
| corpus v3 dev (80 items, 34 runs) | 2,720 | 2,719 | 0 | 1 |
| typed without diacritics (80 items, 8 runs) | 640 | 620 | 20 (5 items) | 0 |
| `repro_hv4_dev` (11 items, 27 runs) | 297 | no version link | | |

- **The one case is DEV3-073,** in the retrieval-only run of an index that is not in use (chunks embedded with headers). Only version 2.1 was retrieved, before its date. It was at rank 15 and the last source at rank 5, so that prompt would not change either.
- **This corrects the step 1 report,** which said that both versions were retrieved for all 80 items. That holds for the questions with diacritics on the index in use.
- **The 20:** the traces keep the first 20 ranks only. A chain chunk below them keeps its place, so it cannot reach the prompt.

**Rebuilt on 2026-12-26 from the saved traces of `l17`, rental 4, job 1,** through the service's own answer path, without LLM or database (91 dev questions and the 80 typed without diacritics):

| Code | Prompts equal to `main`'s, by hash | Extra retrievals |
|---|---|---|
| The part 1 branch, flag off | 171 of 171 | 0 |
| The part 1 branch, flag on | 171 of 171 | 0 |

- The rebuilt prompts hold the same chunks, in the same order, as the recorded ones, for all 171.
- **Control:** with the version that applies taken out of the hits, the flag makes 155 extra retrievals and 56 prompts change. The comparison does see a difference.
- **Limit:** the traces keep 20 ranks. A version retrieved below them is put back as a placeholder after rank 20, where it cannot reach the prompt.

**Checks before the flag can be turned on:**

1. In CI: with both versions retrieved, and with no chain, the messages sent to the LLM are equal with the flag on and off, and retrieval is called once. **Done** (`tests/unit/test_version_counterpart.py`, `tests/integration/test_version_counterpart_postgres.py`).
2. On the dev stack: the retrieval-only run of all 171 items with the flag off and on, comparing a hash of each prompt. No LLM and no GPU. It needs the owner's agreement and is not run from 22:00 on 27/12 to the end of 30/12.

If all are equal, the dev sets cannot show a gain or a loss. The flag then rests on the mechanism set below and on the owner's decision.

## Part 2: swap the dropped passage for its twin

**Mechanism:** a chunk dropped by the filter is replaced, at its place, by the most similar chunk of the version that applies, by shared word triples. A floor on the similarity avoids false pairs. A chunk already higher up is not repeated.

**Effect on the prompts,** recomputed from the same traces without the unused index (33 runs with diacritics, 8 without). Both versions have 16 distinct chunks. Fifteen pairs score 0.84 or more. The sixteenth, the revision history, scores 0.40.

| | No floor | Floor between 0.40 and 0.84 |
|---|---|---|
| With diacritics: items whose prompt gets other chunks | DEV3-058, 060, 073, 074 | DEV3-058 |
| A required value gained | DEV3-058 (29 of 33 runs) | DEV3-058 (29 of 33) |
| A required value **lost** | **DEV3-060 (33 of 33)** | none |
| Without diacritics: items whose prompt gets other chunks | also DEV3-003, 063, 079 | DEV3-003, 058, 063, 079 |

- **For:** it is the only part that puts DEV3-058's rule into the prompt while the question stays without diacritics.
- **Against:**
  - **No dev item is expected to become correct.** DEV3-059 asks the same question on the later date and has the passage. Without diacritics its answer is stopped by the relevance rule (0.777, threshold 0.78). Where the diacritics are restored, DEV3-058 is already correct in 8 of 8 runs, with no swap.
  - It changes prompts where retrieval found the right document, which part 1 never does.
  - The pairing depends on both versions being cut into chunks alike. A new version with moved sections breaks it.
- **The risk to DEV3-060:** without a floor, the old revision history takes one of the document's two places and pushes out the section with the answer. With a floor the item does not change. But the floor would be read off this very corpus, from one pair of versions.
  - Graded with DEC-067, DEV3-060 is wrong in both `l17` jobs, so there is no correct answer to lose there today. The value would still disappear from the prompt.

**Proposal: do not build it now.** Decide again after the third task (questions without diacritics). A reason to build it would be an item that has its diacritics and still lacks the passage because the twin was not retrieved.

## Part 3: questions about an old version, or about two

### Recognising them

No LLM. The document meant is the one with the highest-ranked chunk.

- **Named version:** looked at only when that document has a `document_version`.
- **Previous version and comparison:** only when it belongs to a chain with at least two members. Otherwise the wording changes nothing.

| Kind | Signal | Invented example |
|---|---|---|
| Named version | "phiên bản", "bản", "version" or "v" before a number | "Bản 1.0 cho mượn mấy gói hạt?" |
| Previous version | a document noun (bản, phiên bản, văn bản, quy định, quy chế, chính sách, nội quy) followed by "cũ", "trước", "trước đây", "đã thay thế", "hết hiệu lực" | "Quy định cũ cho nuôi mấy thùng ong?" |
| Comparison | two named versions; or "khác", "thay đổi", "so với", "điểm mới", "sửa đổi" with such a noun and "cũ", "mới", "trước", "hiện hành" | "Bản mới khác gì bản cũ?" |

- **"Trước" followed by a time or a number is not a signal:** "nộp văn bản trước ngày 5".
- **Without diacritics, only phrases with one reading count:** "phien ban cu", "so voi ban truoc", "phien ban 1.0". "ban moi" is not one: it is also "bạn mới".
- **In doubt, the question is an ordinary one.** A missed question gets today's answer. A false hit puts an outdated rule in front of someone who did not ask for it, which is worse.
- **Prototype:** it recognises the 6 invented version questions, none of the 8 invented look-alikes, and none of the 276 distinct questions of nine dev sets. No dev question asks about versions, so this measures false hits only.
- **`is_historical_query` cannot be reused.** Its cue "nam " matches "năm" (year, five). It fires on 12 of the 73 distinct corpus v3 dev questions, and on 1 of the 6 invented version questions. It stays as it is: it only breaks ties in the keyword branch.
- **Left out: a date in the question** ("hồi năm 2029"). A year is often part of the subject, not a version. To be added only if the test team's questions show the need.

### Answering

| Kind | Sources | Answer |
|---|---|---|
| Named or previous | Only that version's chunks: the part 1 retrieval, limited to its document | The value, then a line from the backend: "Lưu ý: SK-HAT v1.0 đã được thay bằng v2.0, áp dụng từ 01/03/2030 [1]." |
| Comparison | At most 2 chunks of each version, the version that applies first | One sentence per version, each with its own marker. The same line for the older one |

- **A named version that is in force** makes an ordinary question. One not yet in force is answered from its own chunks, with the DEC-044 note.
- **"Previous"** is the member directly before the version that applies. A comparison without numbers takes these two.
- **The line comes from metadata,** like the DEC-044 note, and carries the old document's citation (DEC-048). It appears only when the newer version is a member.
- **One sentence per version** lets the claim checks compare each value with its own source. The prompt also says not to write "không thay đổi": no single source supports it, so the reader compares the two sentences.
- **Citation pruning keeps both:** its key includes the document, so the same sentence in two versions is not merged (`app/citations/pruning.py`).
- **Status in the prompt:** an old version without `effective_to` is described as "in force" today. With this flag it reads "replaced by v2.0 from 01/03/2030", again only when v2.0 is a member.
- **One side has no relevant chunk:** the answer gives the other side and says that this one could not be verified.

### When the asker may not read one of the versions

- **"Previous" or a comparison, with only one member:** an ordinary question. Nothing says that another version exists.
- **A named version that is not a member,** alone or in a comparison: the ordinary answer, preceded by "Không tìm thấy phiên bản được hỏi trong các tài liệu bạn được xem." The sentence is the same whether that version is hidden or never existed.
- **The old version is a member, the version that applies is hidden:** the old one is the version that applies for this person. No line about a replacement.

## Part 4: the version filter inside the query

**Asked for by the supervisor on 2026-12-31:** the validity of a version should be a condition of the query, like the permission. Today, and with part 1, it is applied to the chunks that the query returned.

**Mechanism, with the flag on:**

1. Before the retrieval, one query gives the chains of versions, as `version_chains` does now: members only, with the permission filter inside, walking through a hidden version's link.
2. `versions_that_apply` says which members apply on `retrieval_as_of()`. It is the same function as in part 1, so there is one definition.
3. The other members are left out of both branches by a condition on `document_id`, next to the permission filter. They take no place among the candidates.
4. Selection, prompt and validation are unchanged. Part 1 then has nothing to do, because a retrieved chain holds only versions that apply.

**The permission rule is that of this document:** a version the asker may not read never removes another one, and nothing says that it exists. The condition holds only ids of documents they may read, and it is neither logged nor counted.

**When the chain query fails,** the answer fails as when the retrieval's own query fails. There is no quiet return to unfiltered candidates.

**Expected: little change (a guess, not measured).** The versions that do not apply are already dropped after the retrieval. Leaving them out earlier frees places among the 50 candidates and moves the ranks that the two branches are joined by. It does not lift a weak passage: the one DEV3-056 needs was 16th.

### The questions it is about, counted before any code (2026-12-31)

| Set | Items | Source is ND-HR-003, the only chain | Of these, group E |
|---|---|---|---|
| corpus v3 dev | 80 | **12:** DEV3-004, 008, 017, 018, 019, 056 to 061, 079 | 6: DEV3-056 to 061 |
| The same, typed without diacritics | 80 | the same 12 | the same 6 |
| `repro_hv4_dev` | 11 | 0 | 0 |

- **"The group"** is these 12 questions, in both typings. Nine are asked for 2026-12-15 (version 2.0) and three for 2027-01-15 (version 2.1).
- **Without a required value:** 16 of the 80 questions, all to be refused (DEV3-046, 048, 050, 052, 054, 062 to 072), the same 16 without diacritics, and 0 of 11 in `repro_hv4_dev`.
- **Outside the group the chain is retrieved too:** in the saved traces, all 80 questions with diacritics have both versions among their candidates. So the flag can move the ranks of any question.

### The rule, written before the code and before any measurement

**Right passage:** a chunk, of a source document in the version that applies on the question's date, that states a required value. A question **has its passages** when every required value is stated by a chunk in its prompt.

1. **Mechanism,** with one retrieval for each case:
   - **13 cases pass as written:** 3, 4, 5, 6, 8, 9, 13, 15, 21, 24, 25, 26 and 27.
   - **9 cases pass by the amended criterion:** 1, 2, 7, 10, 11, 12, 22, 23 and 28. Each runs in two situations:
     - **The question misses the version that applies,** as the case is written: no chunk of another version is in the prompt.
     - **The question finds it:** the prompt holds the version that applies and no other one. "Finds it" means that, with the flag off, both versions are retrieved and the version that applies is among the chunks selected for the prompt.
   - The two groups are always reported apart.
   - Case 14 does not apply: there is no second retrieval.
   - The six cases with a hidden version (4, 5, 6, 8, 24, 27) run twice, with and without that version in the database, and prompt, logs, counters and number of retrievals are equal.
2. **Leaks:** 0 on every set.
3. **Outside the group:** no question loses its passages: with diacritics, without diacritics, and in `repro_hv4_dev`. The ids of the questions whose prompt changes are listed. Those without a required value are listed apart, because this check says nothing about them.
4. **In the group:** with diacritics, at least one more question has its passages, and none loses them. Without diacritics, none loses them.
5. **Reported, not decisive:** Recall@5 and the rank of the first right passage, with the flag off and on, for each of the 12.
6. **If 1 to 4 do not all hold, the flag stays off** and the result is written down as it is. If they hold, the answers are measured with the LLM, two rounds, under DEC-026, DEC-027 and DEC-067. **Every question whose prompt changed is measured,** also outside the group and without diacritics. A question to be refused that gets an answer counts as a wrong answer under DEC-026.

**Point 3 was changed by the owner on 2026-12-31, before any code or number of part 4.** It first asked for an equal prompt outside the group. Leaving chunks out earlier moves the ranks that the two branches are joined by, so a prompt can change without losing anything, and the flag would be refused for that alone. Point 6 was completed on the same day.

**Point 1 was changed by the owner on 2026-12-31, after the code and before any measurement,** because the rule was written wrongly for this filter. It first asked all 22 cases to pass as written. The nine cases rank the version that applies below five other passages, so that part 1 has something to look up. A filter leaves passages out and lifts none, so they could not pass, whatever the code. This is the last change.

From here on the rule, the 12 questions and the definitions do not change.

### Result (2027-01-01): point 4 does not hold, the flag stays off

**The filter brought no question its passages, and no question lost any.** Retrieval only, no LLM, on the laptop: `main` at `a2a6a6a`, the stored chunks and vectors of corpus v3 and of `repro_hv4_dev`, 171 questions.

| Point | Result | |
|---|---|---|
| 1. Mechanism (in CI, #218) | 13 of 13 cases as written; 9 of 9 by the amended criterion | holds |
| 2. Leaks | 0 on every set, flag off and on | holds |
| 3. Outside the group | with diacritics 44 of 52 before and after; without 30 of 52; `repro_hv4_dev` 11 of 11. None lost | holds |
| 4. In the group | with diacritics **7 of 12 before and after, none gained**; without diacritics 4 of 12, none lost | **does not hold** |

- **Control:** the flag off, measured twice, gives 171 of 171 equal prompts and ranks. So the changes below come from the flag.
- **The flag did act:** the first retrieval changed for 160 of 171 questions, and the prompt for 51. The number of searches is the same.
- **Point 5, reported only:** mean Recall@5 of the 12 questions stays at 0.708 with diacritics and 0.375 without.
  - With diacritics, the first right passage moves by one place for three questions: up for DEV3-058 (7 to 6) and DEV3-079 (13 to 12), down for DEV3-059 (1 to 2).
  - Still without their passages: DEV3-004, 008, 056, 058 and 079. DEV3-008 has both values in the top 5 and not in the prompt.

**Questions whose prompt changed, 51 of 171:**

| Set | With a required value | Without one (point 3 says nothing about them) |
|---|---|---|
| With diacritics, 21 | DEV3-004, 006, 007, 018, 019, 021, 024, 026, 027, 029, 036, 043, 049, 058, 059, 060, 076, 078 | DEV3-062, 068, 072 |
| Without diacritics, 30 | DEV3-002, 003, 004, 006, 010, 011, 014, 015, 018, 019, 020, 026, 027, 029, 032, 035, 044, 045, 053, 056, 057, 058, 059, 061, 076, 079, 080 | DEV3-054, 062, 069 |
| `repro_hv4_dev`, 0 | none | none |

**By point 6 the work on part 4 stops here:** no answer is measured with the LLM. The code stays behind its flag, and the version is still checked after the retrieval, as before.

## The mechanism set

**It proves that the mechanism works. Its results are never reported as accuracy.** They are given as "n of n checks pass", apart from any dev or held-out number.

**Invented content:** the rules of a botanical garden, "Vườn thực vật Sao Khuê". No subject, wording or number is taken from a dev, held-out, trial or rehearsal question. Reference date: 15/06/2031.

| Document | Versions | What it covers |
|---|---|---|
| SK-HAT, lending seeds | 1.0 from 01/03/2029 and 2.0 from 01/03/2030, both SUPERSEDED; 3.0 from 01/03/2031 | Chain of three |
| SK-DEN, greenhouse at night | 1.0 from 01/01/2030, 2.0 from 01/09/2031 | New version not yet in force |
| SK-ONG, beehives | 1.0 and 2.0, no dates | Missing dates |
| SK-TUOI, watering | 1.0 without a date, 2.0 from 01/09/2031 | Date missing on the old one only |
| SK-GHE, rowing boats | 1.0 has a rule on life jackets, 2.0 (in force) does not | Rule removed |
| SK-LOA, loudspeakers | One version, whose text says "bản cũ" | No chain |
| SK-LEU, tents | 1.0 from 01/01/2030, 2.0 from 01/01/2031, ARCHIVED | Newest version archived |
| SK-XE, handcarts | 1.0 from 01/01/2030, 2.0 from 01/01/2031 to 31/05/2031 | Newest version ended |
| SK-ANH, photography | 1.0 SUPERSEDED, no newer version | Replaced by nothing the system holds |
| SK-CAU, fishing | 1.0 from 01/01/2030, 2.0 from 01/01/2031, DRAFT | Newest version not issued |

Lifecycle is ACTIVE unless the table says otherwise.

**Accounts:** `all` reads everything; `old` reads only versions 1.0; `new` reads only the newest version of each; `ends` reads SK-HAT 1.0 and 3.0, not 2.0.

| # | Retrieved | Account | Expected |
|---|---|---|---|
| 1 | SK-HAT 1.0 | all | 3.0's chunks, in 1.0's places |
| 2 | SK-HAT 1.0 and 2.0 | all | Only 3.0 |
| 3 | SK-HAT 1.0 and 3.0 | all | Only 3.0, one retrieval |
| 4 | SK-HAT 1.0 and 3.0 | ends | As 3, and nothing about 2.0 anywhere |
| 5 | SK-HAT 1.0 and 3.0, reference date 15/06/2030 | ends | Only 1.0; 2.0, in force that day, is not mentioned |
| 6 | SK-HAT 1.0 | old | 1.0, one retrieval |
| 7 | SK-DEN 2.0 | all | 1.0's chunks, no "chưa có hiệu lực" note |
| 8 | SK-DEN 2.0 | new | 2.0 with its note; nothing about 1.0 |
| 9 | SK-DEN 1.0 | all | 1.0, one retrieval |
| 10 | SK-ONG 1.0 | all | 2.0 |
| 11 | SK-TUOI 2.0 | all | 1.0 |
| 12 | SK-GHE 1.0, question on life jackets | all | No chunk of 1.0 in the prompt |
| 13 | SK-LOA | all | Prompt equal to the flag off |
| 14 | SK-HAT 1.0, and the extra retrieval fails | all | A warning, and the hits as with the flag off |
| 15 | Two documents that replace each other | all | Nothing dropped |
| 16 | "Bản 1.0 …" on SK-HAT | all | 1.0's chunks, and the replacement line with its citation |
| 17 | "Bản mới khác gì bản cũ?" on SK-HAT | all | 3.0 first, then 2.0, at most 2 chunks each |
| 18 | "Bản 1.0 …" on SK-HAT | new | The "không tìm thấy" sentence |
| 19 | "Bản 9.0 …" on SK-HAT | new | The same sentence, byte for byte |
| 20 | "Quy định cũ …" on SK-HAT | old | An ordinary question |
| 21 | SK-LEU 1.0 and 2.0 | all | Only 2.0, one retrieval, as with the flag off |
| 22 | SK-LEU 1.0 | all | 2.0's chunks, in 1.0's places |
| 23 | SK-XE 1.0 | all | 2.0's chunks; the source line says "no longer in force" |
| 24 | SK-XE 1.0 | old | 1.0, one retrieval; nothing about 2.0 |
| 25 | SK-ANH 1.0 | all | Prompt equal to the flag off |
| 26 | SK-CAU 1.0 | all | Prompt equal to the flag off |
| 27 | SK-ONG 2.0 | new | 2.0, one retrieval; nothing about 1.0 |
| 28 | SK-HAT 1.0, while 3.0 is still PROCESSING | all | 2.0's chunks |

- **1 to 15 and 21 to 28 belong to part 1, 16 to 20 to part 3.** Part 4 uses those of part 1, except 14; nine of them by the criterion in its point 1.
- **The strongest permission test:** every case with a hidden version (4, 5, 6, 8, 18, 20, 24, 27) runs twice, once with that version in the database and once without it. The prompt, the answer, the logs, the counters and the number of retrievals must be equal.
  - **Hidden in the middle of the chain (4 and 5):** in the run without 2.0, 3.0 is stored with its link pointing straight to 1.0. Deleting the row of 2.0 is not the same test: the foreign key is `ON DELETE SET NULL`, so 3.0 would lose its link, and 1.0 and 3.0 would both reach the prompt.
  - **Hidden at either end:** that version is simply not stored.
- **Where:** the logic in unit tests with a fake retrieval; the chain query and the permission filter in integration tests on real PostgreSQL with fixed vectors. No LLM, so CI runs all of it.
- **Not proved by this set:** that a real LLM writes one sentence per version, and that real questions are worded like the signals. Part 3 needs questions from the test team before its flag is turned on.

## Order

1. **Part 1:** red tests for 1 to 15 and 21 to 28 first, then the code, `ENVIRONMENT_VARIABLES.md` and the eval compose file.
2. **Part 3**, after part 1 is merged: it uses the same chain query and the retrieval limited to a document.
3. **Part 2:** decided again after the third task.

Turning a flag on is a separate decision, under DEC-026 and DEC-027.

The retrieval-only run of the 171 dev questions and part 3 wait until after 30/12.

## Decisions

**Approved by the owner, 2026-12-26:**

1. Build part 1 as described.
2. Do not build part 2 now.
3. Build part 3 after part 1, with the two sentences above.
4. Walk through a hidden version's link (case 4), rather than stop at it.
5. `supersedes_document_id` shown to people who may not read the old version: a separate PR.

**Approved by the owner, 2026-12-26, after the five above:** an answer that cites an ended or ARCHIVED version says so ("Lifecycle and end dates"). Built for an ended version on 2027-01-01, behind its flag; not for an ARCHIVED one without an end date.
