---
name: s0345
description: Report source, destination, status and last-run time of a network data backup from its log.
---

# Back up network data (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys:
{"source": "...", "destination": "...", "status": "success|partial|failed", "last_run": "YYYY-MM-DDTHH:MM:SSZ"}

No markdown fences. No extra prose.

## Steps

1. Find the source name exactly as written (keep its capitalization).
2. Find the destination name exactly as written.
3. Map the result word: completed/success/ok -> success; partial/warnings -> partial; failed/error/aborted -> failed.
4. Take the most recent run timestamp and write it as YYYY-MM-DDTHH:MM:SSZ (seconds are 00 if absent).
5. Check the JSON before answering.

## Traps (Do Not Do These)

- Do not change the case of names.
- Do not wrap output in ``` fences.
- Do not add keys that are not listed.

## Examples

### Example 1
Input: Log: source FS-NORTH-01 to VAULT-B2, result completed, last run 2026-03-14 02:10.
Output:
{"source": "FS-NORTH-01", "destination": "VAULT-B2", "status": "success", "last_run": "2026-03-14T02:10:00Z"}
