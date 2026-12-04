---
name: s0345
description: Report source, destination, status and last-run time of a network data backup from its log.
---

# Back up network data

## Output Format

Return one JSON object with exactly these keys:
{"source": "...", "destination": "...", "status": "success|partial|failed", "last_run": "YYYY-MM-DDTHH:MM:SSZ"}

No markdown fences. No extra prose. No other keys.

## Steps

1. Find the SOURCE: the thing being backed up (the data copied FROM).
   Cue words: `share`, `source`, `from`, `volume`, `server`, `host`.
2. Find the DESTINATION: where the backup is written (the copy goes TO it).
   Cue words: `target`, `destination`, `to`, `into`, `vault`, `repository`.
3. Be careful: the word `target` marks the DESTINATION, never the source. The word `share` marks the SOURCE, never the destination.
   Example: "target X, share Y" gives destination = X, source = Y.
   Example: "source A to B" gives source = A, destination = B.
   Example: "A -> B" gives source = A, destination = B.
   Take only the name itself, not the cue word ("share NAS-OPS-07" gives `NAS-OPS-07`).
4. Copy both names character for character, keeping capitalization, digits, spaces and hyphens (e.g. `Harbor Supply Co`, `NAS-ENG-09`). Do not shorten or lowercase them, even if a name starts a sentence.
5. Map the outcome to status (look at the run record's outcome wording):
   - any mention of warning(s) or partial, even together with the word completed ("completed with warnings") -> partial
   - failed / error / aborted -> failed
   - completed / success / ok (with no warning, no partial, no error) -> success
6. last_run: use the time of the run record (the line that reports the outcome). Ignore schedule times like "daily 02:00", next-run times, start-only times from other lines, and retention notes like "30 days".
   If there are several runs, use the most recent timestamp (the latest date and time), even if it is not the last line.
   Write it as YYYY-MM-DDTHH:MM:SSZ: date, then `T`, then HH:MM:SS, then `Z`.
   - "2026-03-14 02:10" -> "2026-03-14T02:10:00Z" (add `:00` seconds if absent)
   - "2026-03-14 02:10:45" -> "2026-03-14T02:10:45Z" (keep seconds if present)
   - If it already has `T` or `Z`, do not repeat them.
   Keep every digit of the date and time unchanged.
7. Check the JSON before answering: source and destination not swapped, status is one of the 3 values, 4 keys only.

## Traps (Do Not Do These)

- Do not swap source and destination. `target` = destination, `share` = source.
- Do not change the case of names.
- Do not use the schedule time as last_run.
- Do not answer success when the log mentions warnings.
- Do not wrap output in ``` fences.
- Do not add keys that are not listed.

## Examples

### Example 1
Input: Log: source FS-NORTH-01 to VAULT-B2, result completed, last run 2026-03-14 02:10.
Output:
{"source": "FS-NORTH-01", "destination": "VAULT-B2", "status": "success", "last_run": "2026-03-14T02:10:00Z"}

### Example 2
Input: Packet: [1] job header, schedule daily 04:00. [2] run record: target Harbor Supply Co, share NAS-OPS-07, outcome aborted, time 2026-05-02 11:05. [3] retention note: 14 days.
Output:
{"source": "NAS-OPS-07", "destination": "Harbor Supply Co", "status": "failed", "last_run": "2026-05-02T11:05:00Z"}

### Example 3
Input: Runs: 2026-06-01 01:00 FS-EAST-02 to Vault Alpha completed; 2026-06-02 01:00 FS-EAST-02 to Vault Alpha completed with warnings. Next run 2026-06-03 01:00.
Output:
{"source": "FS-EAST-02", "destination": "Vault Alpha", "status": "partial", "last_run": "2026-06-02T01:00:00Z"}
