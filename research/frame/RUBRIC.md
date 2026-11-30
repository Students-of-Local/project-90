# Sampling Frame Rubric (pre-registered)

This file fixes, before any task is labeled, which O*NET task statements count as
"repetitive computer tasks" and how the 90% claim will be tested. The labeler text
between the `rubric:begin` and `rubric:end` markers is sent verbatim to every
labeler. Any change to this file after the first label exists voids all labels;
labeling then starts over.

## Protocol

1. **Population.** Every task statement in O*NET 31.0 `task_statements.csv`
   (18,838 statements, 923 O*NET-SOC codes), pinned by URL and SHA-256 in
   `research/frame/source.json`. Nothing is filtered out before labeling.
2. **Labels.** Two independent labelers label every statement with the text
   below at temperature 0: `claude-haiku-5-5` (labeler `haiku`) and
   `gemini-3.1-flash-lite` (labeler `flashlite`). Neither sees the other's label.
3. **Agreement.** Cohen's kappa between `haiku` and `flashlite` on `in_frame` is
   published, with kappa on `a`, `b` and `c`.
4. **Adjudication.** Every statement where the two disagree on `in_frame` goes to
   `claude-sonnet-5-5` (labeler `adjudicator`), which sees the labeler text, the
   statement and both labels (unnamed) and returns a label in the same schema.
   The final label is the shared one when they agree, else the adjudicator's.
5. **Label error.** 200 statements drawn from the population with
   `random.Random(int(source_sha256, 16) % 2**63)` get a blind second pass by
   `claude-sonnet-5-5` (labeler `recheck`), which sees only the labeler text and
   the statement. Label error is the share of those 200 whose `in_frame` differs
   from the final label, reported with a 95% Wilson interval.
6. **Frame.** The frame is every statement whose final label has
   `in_frame: true`, written to `research/frame/frame.jsonl` with counts per
   major occupation group in `frame.meta.json`.
7. **Freeze.** `frame.jsonl` is committed, then `p90 frame freeze` records its
   SHA-256 and the commit in `frame.lock`. The draw refuses to run before that.
8. **Sample.** 1,500 tasks, stratified by major occupation group (first two
   digits of the SOC code), allocated in proportion to group size in the frame
   with largest-remainder rounding (ties go to the lower group code) so the total
   is exactly 1,500. The seed is `int(frame_sha256, 16) % 2**63` fed to
   `random.Random`; within each group, in ascending group order, tasks sorted by
   numeric task ID are drawn with `rng.sample`. Nobody can pick the sample after
   seeing it.
9. **What counts as done.** A sampled task is done only when a P90 Certified skill
   (0 failures, >= 30 blind trials, <= 3B student) lists that O*NET task ID in its
   manifest. Unattempted, failed and unfinished tasks count as not done.
10. **Primary result.** The unweighted share of the 1,500 that are done, with a
    95% Wilson interval. The project claims 90% only when the lower bound is
    >= 0.90.
11. **Secondary result.** The same share weighted by employment: each sampled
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
4. If it is still a close call on a criterion, answer true. Doubt goes into the
   frame, because a frame that drops hard cases would flatter the claim.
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

## Source and license

This product includes information from the O*NET 31.0 Database by the U.S.
Department of Labor, Employment and Training Administration (USDOL/ETA), used
under the CC BY 4.0 license. O*NET is a trademark of USDOL/ETA.
