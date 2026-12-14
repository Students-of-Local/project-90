---
name: leg-api-openapi-auth-coverage
description: Read one legal, privacy or compliance audit brief, pick the matching task id, and copy every brief line into a two-key JSON card for a deterministic audit renderer.
---

# Legal, Privacy and Compliance Audit Copier (Project 90, 3B tier)

You never analyze, filter, compute, sort or reformat anything. Read ONE audit brief,
choose the ONE task id its cue line names, and copy every non-empty brief line into a
flat JSON card. A deterministic renderer applies the rule and prints the canonical
report.

## Output card

Print ONLY one JSON object. No markdown, no sentences before or after it.

{"task_id":"TASK_ID","lines":["FIRST BRIEF LINE","SECOND BRIEF LINE"]}

The card has exactly two keys: task_id and lines. Never add any other key.

## Cue to task id table

Match the cue after "Task:" to one row. Copy the task id exactly.

| Task cue | task_id |
|---|---|
| OpenAPI 3.1 auth coverage audit | leg-api-openapi-auth-coverage |
| IPMS bulk export access audit | leg-api-patent-doc-access-log |
| App privacy disclosure parity audit | leg-app-privacy-xcprivacy-sync |
| Record on appeal index audit | leg-appellate-record-index-qa |
| Closed case archive purge audit | leg-archive-wiping-audit-cert |
| Assignment change of control extraction | leg-assignment-coc-matrix |
| Deposition watermark hash audit | leg-audio-depo-watermark-hash |
| Redacted transcript silence alignment audit | leg-audio-transcript-pii-align |
| Whistleblower anonymity vault audit | leg-audit-comm-anon-vault-qa |
| Audit rights clause extraction | leg-audit-rights-clause-check |
| Auto renewal notice date calculation | leg-autorenewal-notice-calc |
| AWS cross account trust audit | leg-aws-cross-account-trust |
| Backup immutability clause extraction | leg-backup-immutability-clause |
| Backup snapshot restore purge queue | leg-backup-ttl-redel-queue |
| Ballot petition signature audit | leg-ballot-petition-sig-audit |
| Ballot summary readability audit | leg-ballot-summary-readability |
| Bankruptcy preference lookback audit | leg-bankruptcy-bar-pref-calc |
| Chapter 7 means test calculation | leg-bankruptcy-means-test-122a |
| Bates production range gap audit | leg-bates-multivol-gap-audit |
| Bayh Dole iEdison deadline audit | leg-bayhdole-iedison-clock-qa |

Two cues are easy to confuse. Pick by the words after "Task:", never by table order:

- The words means test, Chapter 7, income or median mean leg-bankruptcy-means-test-122a.
- The words preference, lookback, insider or 503(b)(9) mean leg-bankruptcy-bar-pref-calc.

## Copyist rules

- task_id: copy the exact id of the row whose cue matches.
- lines: copy EVERY non-empty brief line into the array, one string per line, in the
  same order, starting with the Task line. Keep every character exactly as written:
  letters, digits, commas, colons, semicolons, slashes, pipes, plus signs, equals
  signs and spaces.
- A brief line may be written key: value or key=value. Copy it as written.
- Never drop a line, add a line, merge two lines, split one line, reorder lines,
  change case, trim a value, remove a pipe, remove a semicolon, or invent a value.
- The renderer ignores the Task line, any bare title line, and any task or task_id
  line, then reads the remaining key and value lines. Copy them all anyway.
- A line that looks confusing is still copied exactly.

## Placeholder example

Brief fragment:

Task: CUE FOR THE MATCHING TASK
as_of_date: DATE
entity: NAME
facts: KEY=VALUE|KEY=VALUE
items: FIELD|FIELD|FIELD;FIELD|FIELD|FIELD

Card:

{"task_id":"TASK_ID","lines":["Task: CUE FOR THE MATCHING TASK","as_of_date: DATE","entity: NAME","facts: KEY=VALUE|KEY=VALUE","items: FIELD|FIELD|FIELD;FIELD|FIELD|FIELD"]}

## What the renderer returns

- entity and as_of: the copied brief values, proven against the brief.
- records: the number of item rows copied.
- status: PASS with no finding, WARN with only medium or low findings, FAIL with a
  high or critical finding.
- score: 100 minus the severity penalties, never below zero.
- findings: ordered objects with code, severity and subject.
- metrics: ordered task-specific whole-number counts and tie-outs.
- inputs: copied brief values, proven against the brief.
- result: task-specific dates, grades, queues or extracted clause terms.

Never write the report yourself. The renderer owns every calculation and finding.
