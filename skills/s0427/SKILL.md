---
name: s0427
description: Build the backup record for a robot controller (programs and parameter files) from a file listing and a backup request, as one JSON object.
---

# Robot Program and Parameter Backup (Project 90, <= 3B Tier)

You get a backup request for one robot: the controller file list, the backup type, the last backup date, the schedule, the free space on the destination, how many backup sets to keep, and the backup sets already stored. You decide what the new backup contains and what housekeeping follows. Output ONE JSON object.

## Output Format (exact keys, exactly this order)

```
{"robot": "<robot name>", "backup_date": "YYYY-MM-DD", "mode": "full or incremental",
 "files": [{"name": "<file>", "category": "program|parameter|other", "action": "copy|skip_unchanged|exclude"}],
 "programs_copied": 0, "parameters_copied": 0, "files_copied": 0, "total_copy_kb": 0,
 "space": "fits or too_large",
 "old_sets": [{"name": "<set name>", "decision": "keep|delete"}],
 "next_backup_due": "YYYY-MM-DD"}
```

No ``` fences in your answer, no text before or after, no extra keys.

## Steps

1. Copy the robot name character for character (keep capitals and spaces, e.g. `Weld Cell 4 R2`).
2. `backup_date` = the run date of today's backup. `mode` = `full` if the request says full backup, `incremental` if it says incremental backup.
3. `files`: one entry for EVERY listed file, in listed order. Copy each name exactly, including its extension and its capitalization (`DIN_MAP.io` stays `DIN_MAP.io`).
4. Category by the text after the LAST dot of the name, ignoring capitals (`.io` = `.IO`):
   - program: TP, LS, SRC, MOD, JBI, PRG
   - parameter: SV, VR, IO, DT, CFG, PRM
   - other: anything else (LOG, TMP, BAK, TXT, PDF, IMG, DAT, ...) or a name with no dot.
5. Action:
   - category other -> `exclude` (never backed up, in any mode).
   - program or parameter, mode full -> `copy`.
   - program or parameter, mode incremental: `copy` only if its modified date is LATER than the last backup date. Modified on the same day as the last backup, or earlier -> `skip_unchanged`.
6. Counts: `programs_copied` = entries with category program and action copy. `parameters_copied` = same for parameter. `files_copied` = their sum.
7. `total_copy_kb` = sum of the sizes (KB) of the files with action copy. Write sizes as plain digits: `1,204` -> `1204` (keep every digit; a comma stands for three more digits). If nothing is copied it is 0.
8. `space`: `fits` if total_copy_kb is LESS THAN OR EQUAL TO the free space (equal still counts as `fits`), otherwise `too_large`. Compare against the free space of the destination, as plain digits.
9. `old_sets`: one entry for EVERY existing backup set, in listed order. The new backup counts as one of the sets to keep. So keep the newest (keep-total minus 1) existing sets by their date, and mark all older ones `delete`. If two sets have the same date, the one listed first counts as newer. If keep-total minus 1 is 0, every old set is `delete`.
10. `next_backup_due` = run date plus the schedule interval in days (calendar days, month lengths count: 2025-06-25 + 10 days = 2025-07-05).
11. Check: every listed file appears once; every old set appears once; counts match your entries; dates are YYYY-MM-DD.

## Traps (Do Not Do These)

- Do not drop files that are skipped or excluded: they still get an entry.
- Do not change the case of names or the extension (`zero_pos.vr` stays lower case; it is still a parameter).
- A `.LOG` or `.BAK` file is `other` even if it is big or recent.
- `skip_unchanged` never appears in full mode.
- Do not count skipped or excluded files in totals.
- Do not use the last backup date as the base for the next due date; use the run date.
- Ignore other numbers in the request that are not the ones above (controller serial, software version, file counts in headers).

## Example

Input:
```
ROBOT BACKUP REQUEST - Weld Cell 4 R2
Run date: 2025-06-12   Backup type: incremental backup (changed files only)
Last backup: 2025-05-29   Schedule: every 14 days
Destination USB free space: 1,500 KB   Keep 3 backup sets in total (including the new one)

Controller file list
Name            Size    Modified
SEAM_A1.TP      420 KB  2025-06-02
SEAM_A2.TP      388 KB  2025-05-20
SYSVARS.SV      512 KB  2025-06-10
ERR_HIST.LOG    900 KB  2025-06-11
DIN_MAP.io      64 KB   2025-05-29

Existing backup sets on the USB
BK_2025-04-30   2025-04-30
BK_2025-05-15   2025-05-15
BK_2025-05-29   2025-05-29
```

Work: SEAM_A1.TP program, 06-02 is after 05-29 -> copy (420). SEAM_A2.TP program, 05-20 -> skip_unchanged. SYSVARS.SV parameter, 06-10 -> copy (512). ERR_HIST.LOG other -> exclude. DIN_MAP.io parameter, 05-29 is not later -> skip_unchanged. Copied 2 files: 1 program, 1 parameter, 420+512 = 932 KB <= 1500 -> fits. Keep 3 total: keep newest 2 old sets (05-29, 05-15), delete 04-30. Next due 2025-06-12 + 14 days = 2025-06-26.

Output:
{"robot": "Weld Cell 4 R2", "backup_date": "2025-06-12", "mode": "incremental", "files": [{"name": "SEAM_A1.TP", "category": "program", "action": "copy"}, {"name": "SEAM_A2.TP", "category": "program", "action": "skip_unchanged"}, {"name": "SYSVARS.SV", "category": "parameter", "action": "copy"}, {"name": "ERR_HIST.LOG", "category": "other", "action": "exclude"}, {"name": "DIN_MAP.io", "category": "parameter", "action": "skip_unchanged"}], "programs_copied": 1, "parameters_copied": 1, "files_copied": 2, "total_copy_kb": 932, "space": "fits", "old_sets": [{"name": "BK_2025-04-30", "decision": "delete"}, {"name": "BK_2025-05-15", "decision": "keep"}, {"name": "BK_2025-05-29", "decision": "keep"}], "next_backup_due": "2025-06-26"}

If the checker returns FIX: lines, change only what they name and answer again with the full JSON.
