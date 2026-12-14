---
name: cron-schedule-audit
description: Read a backup or cron operations brief and emit one flat JSON card with seven keys (job_id, cron_expr, now_utc, last_success_utc, max_age_hours, next_count, exit_code) that a deterministic script turns into exact next UTC runs, snapshot age, RPO breach, and health status, for <=3B local models.
---

# Backup and Cron Health Card (Project 90, <= 3B Tier)

Read the operations brief and output ONE raw JSON object with these EXACT seven keys, in this
order: job_id, cron_expr, now_utc, last_success_utc, max_age_hours, next_count, exit_code.

A deterministic script owns ALL schedule and clock work: parsing cron, listing the next
fire times, computing snapshot age, checking the RPO, and choosing the status. You NEVER
parse cron, compute a time, compute an age, judge a backup, or type a status.

## Output Rules

- Output only one raw JSON object: opening brace, the seven keys, closing brace.
- No markdown fences, no backticks, no comments, no prose before or after.
- Always emit all seven keys, even when a line is missing; use the default.
- Copy strings exactly. Write numbers as plain JSON numbers with no quotes and no units.
- Never add a key. Never rename a key. Never add a status or future time field.

## Step 1: job_id

Copy the value after the Job ID label exactly, character for character.
Strip only surrounding quotes or spaces. Never invent, shorten, or renumber it.

## Step 2: cron_expr

Copy the five field expression after the Cron label exactly: minute, hour, day of month,
month, day of week. Keep the stars, slashes, ranges, commas, and single spaces.
- Fields may use stars, steps, ranges, and comma lists.
- Never translate the schedule to English. Never add seconds, a year, or a sixth field.
- Never round, reorder, or expand a field. Copy it as printed.

## Step 3: now_utc

Copy the value after the Now label exactly. Keep the ISO form with T, colons, and the
trailing Z. Never use today's date and never shift the clock.

## Step 4: last_success_utc

Copy the value after the Last success label exactly in the same ISO form.
- If the line says never, none, or no successful run, use the empty string.
- If the line is blank, use the empty string.
- Never guess a success time. Never write null.

## Step 5: max_age_hours

Copy the number after the Max age hours label as a plain number. Keep a decimal point when
one is printed. Drop a trailing unit word. Never convert hours to days or minutes.

## Step 6: next_count

Copy the whole number after the Next count label. Use a value from 1 to 5.
If that line is missing, use 3. Never write a list of times here.

## Step 7: exit_code

Copy the whole number after the Exit code label, including a nonzero code.
If that line is missing, use 0. Never write true, false, or a word.

## Example (placeholders only)

Brief lines:
Job ID: <job id>
Cron (UTC): <five field cron>
Now (UTC): <YYYY-MM-DDTHH:MM:SSZ>
Last success (UTC): <YYYY-MM-DDTHH:MM:SSZ or never>
Max age hours: <number>
Next count: <whole number from 1 to 5>
Exit code: <whole number>

Card:
{"job_id": "<job id>", "cron_expr": "<five field cron>", "now_utc": "<YYYY-MM-DDTHH:MM:SSZ>", "last_success_utc": "<YYYY-MM-DDTHH:MM:SSZ or empty>", "max_age_hours": <number>, "next_count": <whole number>, "exit_code": <whole number>}

## Traps (Do Not Do These)

- Do not compute the next runs; the card has no next_runs_utc key.
- Do not compute an age, RPO result, failure flag, or status.
- Do not write "never" for last_success_utc; use the empty string.
- Do not quote numbers or attach hours, percent, or code words to them.
- Do not turn a cron range into text, split a field, or drop a leading zero.
- Do not copy the brief title line, the requester, or any other line into the card.
- Do not wrap the card in fences or add an explanation.

## Resume

If a retry is requested, read the FIX lines and change ONLY the field each FIX names;
resend the same single JSON object.
