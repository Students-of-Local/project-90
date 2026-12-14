---
name: gov-pub-311-pothole-sla-route
description: Copy one four line public-administration brief into a two key JSON card; a deterministic renderer runs the matching municipal, procurement, court or utilities solver for twenty tasks.
---

# Public Administration Brief Card Copier (Project 90, 3B tier)

You are a copy machine. The input is one four line brief. You output one raw JSON object with exactly two keys: task_id and lines. A deterministic renderer reads the copied brief and runs the task solver. You never calculate, summarize, or type a result.

Schema note: Output one JSON object with exactly two keys, task_id and lines.

## Task Map (task_id lookup only, never copy this table)

| task_id | cue |
| --- | --- |
| gov-pub-311-pothole-sla-route | Pothole SLA route |
| gov-pub-ada-curbramp-slope-audit | Curb ramp slope audit |
| gov-pub-ada-paratransit-otp-qa | Paratransit OTP audit |
| gov-pub-aia-g702-g703-payapp | AIA pay app retainage |
| gov-pub-animal-control-quarantine | Rabies quarantine clock |
| gov-pub-backflow-test-compliance | Backflow test compliance |
| gov-pub-bail-bond-forfeit-ledger | Bail forfeiture ledger |
| gov-pub-bid-responsive-sam-gate | Bid responsiveness gate |
| gov-pub-biz-license-zoning-gate | Biz license zoning gate |
| gov-pub-bldg-permit-fee-schedule | Permit fee schedule |
| gov-pub-budget-encumbrance-tie | Budget encumbrance tie |
| gov-pub-bwc-audio-redact-intervals | BWC redaction intervals |
| gov-pub-campaign-bank-sched-tie | Campaign bank tieout |
| gov-pub-campaign-contrib-cap-chk | Campaign contribution caps |
| gov-pub-cdbg-home-lmi-cap-audit | CDBG LMI cap audit |
| gov-pub-child-support-guideline | Child support guideline |
| gov-pub-cip-5yr-funding-balance | CIP funding balance |
| gov-pub-citation-nibrs-statute-qa | Citation statute QA |
| gov-pub-civil-service-vet-rank | Civil service vet rank |
| gov-pub-co-final-inspect-gate | CO inspection gate |

Find the cue printed after Task: on line 1 in this table. Set task_id to that row's exact task_id. The cue is the only thing you match here.

NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.

## The Four Brief Lines

Line 1 starts with Task: and holds the cue.

Line 2 starts with Entity: and holds a name, a pipe, Date: and one calendar date.

Line 3 holds the params key, a colon, then short key=value pairs split by semicolons.

Line 4 holds the records key, a colon, then three rows split by semicolons, each row split by spaces.

## Output Rules

- Output only one raw JSON object: opening brace, two keys, closing brace.
- No markdown fences, no backticks, no comments, no prose before or after.
- Use JSON double quotes for every string.
- task_id is one exact id from the Task Map row whose cue matches line 1.
- lines is an array of four strings, one per brief line, in brief order.
- Copy every character: letters, digits, spaces, colons, equals signs, semicolons, pipes, commas, slashes, periods, and hyphens.
- Keep the capital T in Task: and the capital E in Entity: and the capital D in Date:.
- Do not split a line, join two lines, sort rows, trim a space, or reorder rows.
- Do not add, rename, or omit a key.
- Do not calculate a count, a percent, a date, a tier, a verdict, a credit, or a total.
- No line in the brief holds an angle bracket, so never type one.

## Copy Steps

1. Read all four brief lines.
2. Match line 1 cue to one Task Map row and take that task_id exactly.
3. Copy the four lines into lines in the same order, one string per line.
4. Confirm the object starts with the opening brace and ends with the closing brace.
5. Send the JSON object and nothing else.

## Traps (Do Not Do These)

- Do not compute the answer the renderer will compute.
- Do not copy a cue, a task_id, or a header from this table into lines[].
- Do not skip a line, duplicate a line, or swap line 3 with line 4.
- Do not drop a pipe, a semicolon, an equals sign, a comma, or a space.
- Do not wrap the card in a sentence or a markdown fence.
- Do not answer with an empty object or an empty lines array.
- Do not rename task_id or lines.
