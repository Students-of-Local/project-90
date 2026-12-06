# Sampling Frame Rubric (pre-registered)

This file fixes, before any task is labeled, which O*NET task statements count as
"repetitive computer tasks" and how the 90% claim will be tested. The labeler text
between the `rubric:begin` and `rubric:end` markers is sent verbatim to every
labeler. Any change to this file after the first label exists voids all labels;
labeling then starts over. `p90 frame ingest` records the SHA-256 of this file's
committed blob with each labeler's labels and refuses to add a label once the
file has changed; `p90 frame reconcile` refuses when any commit after the first
label changed this file.

## Protocol

1. **Population.** Every task statement in O*NET 31.0 `task_statements.csv`
   (18,838 statements, 923 O*NET-SOC codes), pinned by URL and SHA-256 in
   `research/frame/source.json`. Nothing is filtered out before labeling.
2. **Labels.** Two independent labelers label every statement with the text
   below at temperature 0: `claude-haiku-5-5` (labeler `haiku`) and
   `gemini-3.1-flash-lite` (labeler `flashlite`). Neither sees the other's label.
   Amended 2026-11-30: the Claude 5.5 API refuses a temperature setting, so
   every Claude model in this protocol runs with no temperature field and
   thinking off (`disabled`; `between_tools` on `claude-sonnet-5-5`), and
   temperature 0 applies where the API accepts it. The 8,000 `flashlite` labels
   made before this amendment were never published; they were discarded and
   labeling restarted under this file.
   Amended 2026-12-01: Claude labelers get the label's six fields as a JSON
   schema (structured outputs); every other check on a label is unchanged. A
   reply the provider marks as a refusal (Claude stop reason `refusal`; Gemini
   finish reason `SAFETY`, `PROHIBITED_CONTENT`, `BLOCKLIST` or `SPII`, or a
   blocked prompt) is retried like any failed reply. When a statement reaches
   the retry cap of 12 tries with no valid label and at least one try was a
   refusal, the labeler's file stores a refusal record
   `{"task_id", "refused", "tries"}` in place of a label. Every label made
   before this amendment is void; labeling restarted under this file.
   Labels are stored and committed in `research/frame/labels/`. A stored label is
   never changed or removed: ingest refuses a label file that changed outside
   ingest, and reconcile refuses a label file whose committed history ever
   dropped or changed a label.
3. **Agreement.** Cohen's kappa between `haiku` and `flashlite` on `in_frame` is
   published, with kappa on `a`, `b` and `c`. When both labelers give every
   statement the same single value on a field, kappa is undefined and is
   published as `undefined (one class)`. Kappa leaves out every statement with a
   first-pass refusal record, and publishes how many statements it used.
4. **Adjudication.** Every statement where the two disagree on `in_frame` goes to
   `claude-sonnet-5-5` (labeler `adjudicator`), which sees the labeler text, the
   statement and both labels (unnamed) and returns a label in the same schema.
   The two labels are shown in an order set by the task ID: `haiku`'s label is
   shown first when the first byte of SHA-256 of the ASCII task ID is even, else
   `flashlite`'s. The final label is the shared one when they agree, else the
   adjudicator's. An adjudicator label applies only to a disagreement; reconcile
   refuses an adjudicator label for any other statement. A statement with a
   first-pass refusal record also goes to the adjudicator, which sees only the
   labels that exist. When the adjudicator stores a refusal record, the
   statement is out of the frame. Each labeler's refusal count is published.
5. **Label error.** 200 statements get a blind second pass by
   `claude-sonnet-5-5` (labeler `recheck`), which sees only the labeler text and
   the statement. They are the 200 population statements with the lowest rank
   (rank defined in item 8e) under the seed `int(source_sha256, 16) % 2**63`.
   Label error is the share of those 200 whose `in_frame` differs from the final
   label. It is reported three times, each with a 95% Wilson interval: over all
   200, over those whose two first-pass labels agreed, and over those that went to
   adjudication. The recheck model is also the adjudicator, so on adjudicated
   statements it tends to repeat its own call; the split keeps that from hiding
   label error. A subset with no statements is reported as n 0 with no interval.
   A statement is left out of label error when its recheck or its adjudicator
   row is a refusal record.
6. **Frame.** The frame is every statement whose final label has
   `in_frame: true`, written to `research/frame/frame.jsonl` with counts per
   major occupation group in `frame.meta.json`. `p90 frame reconcile` refuses
   unless every label file it reads, and `labels/manifest.json`, is on
   `origin/main` exactly as committed here, so labels are public before the frame
   is built from them.
7. **Freeze.** `frame.jsonl` is committed, then `p90 frame freeze` records in
   `frame.lock` the commit, the SHA-256 of the committed `frame.jsonl` blob and
   `ids_sha256`: the SHA-256 of the frame's task IDs in ascending numeric order,
   each followed by one line feed, in ASCII. The frame freezes once: freeze
   refuses when `frame.lock` appears in the history of any local ref. The draw
   refuses unless `frame.lock` is committed and unchanged, exactly one commit on
   `origin/main` touched it (the lock commit), the locked commit comes before
   the lock commit, the frame blob at the locked commit has the locked SHA-256
   and `ids_sha256`, and `frame.jsonl` is unchanged since. The draw also refuses
   in a shallow clone ("history too shallow; fetch full history"). Every hash is
   taken over committed git blobs, and `.gitattributes` keeps `frame.jsonl`,
   `frame.lock`, the label files and this file at LF line endings, so checkout
   settings cannot change a hash or a seed.
8. **Sample.** 1,500 tasks, stratified by major occupation group (first two
   digits of the SOC code), allocated in proportion to group size in the frame
   with largest-remainder rounding (ties go to the lower group code) so the total
   is exactly 1,500. A frame of 1,500 tasks or fewer is used whole: every frame
   task is in the sample and nothing is drawn. The seed comes from public
   randomness that does not exist until the lock is public:
   a. **Beacon.** The drand `quicknet` chain (chain hash
      `52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971`,
      genesis 1692803367 Unix seconds, period 3 seconds). Round `r` is
      published at `1692803367 + 3 * (r - 1)`.
   b. **Round.** `M` is the GitHub `merged_at` time of the pull request, with
      base `main`, that put the lock commit on `main` (from
      `gh api repos/<owner>/<repo>/commits/<lock commit>/pulls`; when several
      qualify, the earliest `merged_at`). `R` is the first round whose time is at
      least `M + 60` seconds. A lock commit that reached `main` without a pull
      request is refused.
   c. **Fetch.** The draw reads round `R` from two public relays,
      `https://api.drand.sh` and `https://drand.cloudflare.com`, at
      `/<chain hash>/public/<R>`, and refuses unless both return round `R` with
      the same `randomness` and `signature` and `randomness` is the SHA-256 of
      `signature`. Before `R` is published it refuses with "round R not yet
      published; draw after <time>".
   d. **Seed.** `seed_sha256` is the SHA-256 of the ASCII string made of the
      40-character lowercase hex lock commit SHA followed directly by the
      64-character lowercase hex `randomness`. The seed is
      `int(seed_sha256, 16) % 2**63`.
   e. **Rank.** A task's rank is the SHA-256 hex digest of the ASCII string
      `<seed>:<task_id>` with the seed in decimal; within each group, tasks are
      sorted by rank (ties by numeric task ID) and the first k are taken.
   `sample.meta.json` records the lock commit, `M`, the pull request number,
   `R`, its time, `randomness`, `signature`, both relays and `seed_sha256`, so
   anyone can recompute the draw. No library random generator is used. The size
   is fixed: the draw refuses any size other than 1,500 on the real frame. A
   label change moves a task in or out of the frame but cannot re-roll the rest
   of the sample, and nobody can compute the sample before the lock is public on
   `main`.
9. **What counts as done.** A sampled task is done only when all three hold:
   a. a P90 Certified skill (0 failures, >= 30 blind trials, <= 3B student)
      lists that O*NET task ID in the `onet_task_ids` list of its manifest;
   b. an independent blind check confirms that the skill's held-out cases
      represent the task statement as written, not a narrower or easier task.
      The checker model comes from a different family than the model that
      wrote the skill: `baidu/ernie-5.5-flash-preview:free` when the skill's
      author model is an xAI model, else `grok-4.7-medium` (prior skills
      checked under the earlier `gemini-3.8-flash` / `claude-sonnet-5-5` pair
      before the 2026-12-05 removal of Claude and Gemini credit lanes remain
      valid). It runs at temperature 0 (when the lane exposes temperature) with the
      committed prompt in `research/frame/COVERAGE.md` (the text between its
      `coverage:begin` and `coverage:end` markers), and sees the task statement
      and the held-out cases, never the skill or its results. Every check is
      appended to the skill's committed log `research/frame/coverage/<skill>.jsonl` with the
      task ID, skill, skill content hash (item 10), author model, checker model
      and verdict. There is one check per (task ID, skill content hash): the
      first logged verdict binds, and a later check of the same pair is void. A
      new check needs a new skill content hash, and running that changed skill
      is a new attempt under item 10. Only a `represents` verdict counts;
   c. the passing certification attempt is within the attempt budget (item 10).
   Unattempted, failed and unfinished tasks count as not done.
10. **Attempts.** An attempt is a run of `p90 eval --split heldout` or
    `p90 certify` on a skill whose manifest lists at least one O*NET task ID in
    `onet_task_ids`. The skill content hash is the SHA-256 of the lines
    `<sha256 of file bytes>  <path>` (one line feed after each, sorted by path)
    for every file under the skill's directory, with paths relative to it and
    `__pycache__` directories and `.pyc` files left out. Before it runs, each
    attempt appends a record to the skill's committed log `research/frame/attempts/<skill>.jsonl`
    (skill, skill content hash, O*NET task IDs, command, student model, commit,
    UTC time), and appends a second record with the result summary before it
    returns. The budget reads every skill's log (one file per skill, so parallel skill
    branches never conflict on merge). Both commands refuse to run when the log cannot be written or no
    longer starts with its committed contents, when a listed task already has 3
    attempts with other hashes, or when a held-out eval would rerun a skill
    content hash already logged for a listed task. `p90 certify` runs no model,
    so certifying a hash already logged for a task is recorded under that
    attempt and does not start another. A pass after the third attempt does not
    count. The scoreboard publishes the attempt count for every sampled task.
11. **Primary result.** The unweighted share of the 1,500 that are done, with a
    95% Wilson interval. The project claims 90% only when the lower bound is
    >= 0.90.
12. **Secondary result.** The same share weighted by employment: each sampled
    task in occupation `o` gets weight `E_o / F_o`, where `E_o` is the BLS OEWS
    national employment for `o`'s 6-digit SOC code (split evenly across O*NET-SOC
    codes that share it) and `F_o` is the number of frame tasks in `o`. The OEWS
    release is the newest national release published on the date of the freeze
    commit; its URL and SHA-256 are recorded with the result. Occupations with no
    OEWS figure are left out of the secondary result and counted.

<!-- rubric:begin -->
You are labeling one O*NET task statement for a research sampling frame. Decide
three things about the task exactly as the statement words it, then reply with
one JSON object and nothing else.

Criterion a: done entirely at a computer.
A person can do the whole task, start to finish, at a computer whose inputs and
outputs are files, text, images or audio. Answer false when any essential part
needs physical action (handling objects, operating vehicles or machinery, being
at a site, touching a person or animal) or live, real-time dealings with people
where the dealing itself is the task (negotiating, interviewing, supervising,
teaching a class, counseling, presenting in person). Sending a message, filling a
form or drafting a document for someone is computer work.

Criterion b: recurs with the same structure.
The task comes back again and again (per day, week, month, case, order, record
or transaction) and each time follows the same steps with the same kind of input
and the same kind of result; only the content changes. Answer false for one-off
projects, open-ended research, strategy, new designs or inventions, and tasks
whose steps differ from one occurrence to the next.

Criterion c: result checkable without taste or presence.
Someone given the inputs and the result could decide whether the result is
correct using rules, reference data, specifications or arithmetic, without
aesthetic or persuasive judgment and without having been physically present.
Answer false when correctness depends on style, creativity, persuasion,
strategic judgment, how people will react later, or on seeing a physical event.

How to decide:
1. Judge the task as written. Do not imagine a narrower or easier task.
2. If the statement names several actions, every action must pass a criterion
   for that criterion to be true.
3. If the statement can be read two ways, use the reading a worker in that
   occupation performs most often.
4. If it is still a close call on a criterion, answer true.
5. in_frame is true only when a, b and c are all true.

Examples:
- 2503, Bookkeeping, Accounting, and Auditing Clerks: "Reconcile records of bank
  transactions." a true, b true, c true: balances either match or they do not.
  in_frame true.
- 8656, Court Reporters and Simultaneous Captioners: "Transcribe recorded
  proceedings in accordance with established formats." a true (audio in, text
  out), b true, c true (words and format can be checked against the recording
  and the format rules). in_frame true.
- 15902, Logistics Analysts: "Compute reporting metrics, such as on-time
  delivery rates, order fulfillment rates, or inventory turns." All true.
  in_frame true.
- 3226, Advertising and Promotions Managers: "Inspect layouts and advertising
  copy, and edit scripts, audio, video, and other promotional material for
  adherence to specifications." "Inspect" here is screen work against a
  specification, so a, b and c are true. in_frame true.
- 23951, Public Relations Specialists: "Post and update content on the company's
  Web site and social media outlets." Posting given content is checkable, but
  the content may be written by the worker; it is a close call on c, so c is
  true by rule 4. in_frame true.
- 22859, Emergency Medical Technicians: "Drive mobile intensive care unit to
  specified location, following instructions from emergency medical
  dispatcher." a false (driving a vehicle). in_frame false.
- 8829, Chief Executives: "Negotiate or approve contracts or agreements with
  suppliers, distributors, federal or state agencies, or other organizational
  entities." a false (live negotiation is the task), c false (no rule says which
  deal is correct). in_frame false.
- 22671, Writers and Authors: "Write fiction or nonfiction prose, such as short
  stories, novels, biographies, articles, descriptive or critical analyses, and
  essays." a true, b false (each work is a new project), c false (quality is
  taste). in_frame false.
- 7374, Mathematicians: "Develop new principles and new relationships between
  existing mathematical principles to advance mathematical science." a true,
  b false (open-ended research), c true (a proof can be checked). in_frame false.

Reply with exactly one JSON object on one line, no markdown, no other text:
{"task_id": "<the Task ID exactly as given, as a string>", "a": true or false, "b": true or false, "c": true or false, "in_frame": true or false, "reason": "<one sentence, at most 300 characters, naming the first criterion that fails, or why all pass>"}
<!-- rubric:end -->

## Label schema

Every label, from every labeler, is one JSON object with exactly these keys and
no others. `p90 frame ingest` rejects any row that breaks a rule, with a `FIX:`
line.

| Key | Type | Rule |
| --- | --- | --- |
| `task_id` | string | An O*NET Task ID from the pinned population, digits only, as given in the request |
| `a` | boolean | Criterion a |
| `b` | boolean | Criterion b |
| `c` | boolean | Criterion c |
| `in_frame` | boolean | Equals `a and b and c` |
| `reason` | string | 1 to 300 characters, one line |

Each labeler gives at most one label per task. A second, different label for the
same task and labeler is rejected, so no label can be re-rolled.

A statement a labeler refused at the retry cap (item 2) gets a refusal record in
place of a label: one JSON object with exactly the keys `task_id` (as above),
`refused` and `tries`. Both counts are whole numbers, `tries` is 12, and
`refused` is from 1 to `tries`. Each labeler has at most one row per statement,
a label or a refusal record, and a stored refusal record is never changed or
replaced, the same as a label.

## Source and license

This product includes information from the O*NET 31.0 Database by the U.S.
Department of Labor, Employment and Training Administration (USDOL/ETA), used
under the CC BY 4.0 license. O*NET is a trademark of USDOL/ETA.
