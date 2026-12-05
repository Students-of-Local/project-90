---
name: s0427
description: Build the back-up plan for a robot controller (programs and parameter files): which files to copy now, which to skip, and the counts, as one JSON object.
---

# Robot Program and Parameter Back-up Plan (Project 90, <= 3B Tier)

You are creating a back-up of a robot's programs and parameters. The input is a worksheet, e-mail or controller listing with the robot name, the back-up date, the job type and a list of files. You decide, file by file, what goes into the new back-up.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words. Keys in this order:

{"robot": "<robot name>", "backup_date": "YYYY-MM-DD", "mode": "full", "items": [{"file": "<file name>", "kind": "program", "action": "back_up"}], "programs_backed_up": 0, "parameters_backed_up": 0}

Allowed values:
- mode: `full` or `incremental`.
- kind: `program` or `parameter`.
- action: `back_up` or `skip`.

## Steps

1. Robot: copy the robot/cell name character for character (keep capital letters and spaces). Do not add the controller model.
2. backup_date: the date the back-up is made, as YYYY-MM-DD. Not a file date.
3. mode: if the job says full back-up / copy everything, write `full`. If it says incremental / changed files only, write `incremental`.
4. items: one entry for EVERY file, in the same order as the listing. Never drop, add or reorder files. Copy each file name exactly, with its extension and capitalization.
5. kind: if the listing gives a type word, use it. Otherwise use the extension:
   - `program` = robot program or job code (.TP .LS .PRG .JBI .MOD .RAPID .pdl and similar).
   - `parameter` = settings, system variables, tool or frame data, calibration, I/O or network config (.SV .VR .DT .IO .CFG .DAT .INI and similar).
   A file with the word calibration or config is a `parameter`, even if it sits next to programs.
6. action:
   - mode `full`: every file is `back_up`.
   - mode `incremental`: compare the file's last-modified date with its last-backup date.
     - last backup is `never` -> `back_up`.
     - last modified is LATER than last backup -> `back_up`.
     - last modified is the SAME day as last backup, or earlier -> `skip`.
   Compare year first, then month, then day. 2025-03-10 is later than 2025-03-01. 2024-12-30 is earlier than 2025-01-02.
7. programs_backed_up = number of items with kind `program` AND action `back_up`.
   parameters_backed_up = number of items with kind `parameter` AND action `back_up`.
   Count them from your own items list. `skip` items are never counted.
8. Re-read: item count equals file count, counts match items, JSON is valid.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not skip files in a `full` back-up, even if they were backed up yesterday.
- Same-day modified and backed up means `skip` in an incremental job (not later).
- Ignore sizes, owners, folder paths, comments and other columns; they do not change the answer.
- Old file dates in a notes column (for example a previous job) are not the last-backup date. Use the column or line that says last backed up / last backup.
- Do not rename files, do not add a path, do not change upper/lower case.
- If the same file name appears twice, output it twice.

## Examples

### Example 1 (incremental)
Input:
ROBOT BACKUP WORKSHEET
Robot: Weld Cell 4 R2   Controller: R-30iB
Backup date: 2025-03-14   Job: incremental backup (changed files only)
File | Type | Last modified | Last backed up | Size
MAIN_WELD.TP | program | 2025-03-10 | 2025-03-01 | 48 KB
SYSVARS.SV | parameter | 2025-02-20 | 2025-03-01 | 210 KB
TOOL_DATA.DT | parameter | 2025-03-12 | 2025-03-12 | 6 KB
PALLET_A.TP | program | 2025-03-02 | never | 31 KB

Thinking: MAIN_WELD.TP modified 03-10 is later than 03-01 -> back_up. SYSVARS.SV modified 02-20 is earlier than 03-01 -> skip. TOOL_DATA.DT same day -> skip. PALLET_A.TP never -> back_up.

Output:
{"robot": "Weld Cell 4 R2", "backup_date": "2025-03-14", "mode": "incremental", "items": [{"file": "MAIN_WELD.TP", "kind": "program", "action": "back_up"}, {"file": "SYSVARS.SV", "kind": "parameter", "action": "skip"}, {"file": "TOOL_DATA.DT", "kind": "parameter", "action": "skip"}, {"file": "PALLET_A.TP", "kind": "program", "action": "back_up"}], "programs_backed_up": 2, "parameters_backed_up": 0}

### Example 2 (full)
Input:
Service ticket: quarterly full backup of Packing Robot 7 on 2024-11-05.
Files on controller:
- pick_place.prg (program) modified 2024-10-30, last backup 2024-10-30
- axis_calib.cfg (axis calibration) modified 2024-08-02, last backup 2024-09-01

Thinking: full job, so both files are back_up. pick_place.prg is a program, axis_calib.cfg is a parameter file.

Output:
{"robot": "Packing Robot 7", "backup_date": "2024-11-05", "mode": "full", "items": [{"file": "pick_place.prg", "kind": "program", "action": "back_up"}, {"file": "axis_calib.cfg", "kind": "parameter", "action": "back_up"}], "programs_backed_up": 1, "parameters_backed_up": 1}
