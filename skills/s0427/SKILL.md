---
name: s0427
description: Build a backup manifest for robot programs and parameter sets from a controller export.
---

# Robot Backup Manifest (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys in this order: controller, backups, total_bytes, complete_count. No markdown fences, no prose.

## Steps

1. Copy the controller name exactly, with its original capitalization and suffix.
2. For every program or parameter set in the export, make one entry in backups, in input order. Do not skip any.
3. For each entry copy item_name, backup_file and source_version exactly as written.
4. item_kind: `program` for program items, `parameter_set` for parameter sets.
5. size_bytes: copy the number and remove commas. `48,213` becomes `48213`. Keep every digit.
6. status: `complete` when the checksum is ok (yes), `incomplete` when it is not (no).
7. total_bytes is the sum of all size_bytes. complete_count is the number of entries with status `complete`.

## Traps (Do Not Do These)

- Do not wrap output in fences.
- Do not drop a digit when removing separators: each comma stands for three digits.
- Do not change capitalization of names: `Weld Seam Path` stays `Weld Seam Path`.
- A checksum that is not ok makes the status `incomplete`, even if the file exists.
- Do not treat a parameter set as a program.

## Examples

### Example 1
Input: Controller `Arm-Cell 4 KX`. Items: `Weld Seam Path`, program, v2.14, backup `weld_seam_v214.bak`, 48,213 bytes, checksum ok. `Gripper Calibration`, parameter set, v1.03, backup `grip_cal_v103.bak`, 2,210 bytes, checksum mismatch.
Output:
{"controller":"Arm-Cell 4 KX","backups":[{"item_name":"Weld Seam Path","item_kind":"program","backup_file":"weld_seam_v214.bak","source_version":"v2.14","size_bytes":48213,"status":"complete"},{"item_name":"Gripper Calibration","item_kind":"parameter_set","backup_file":"grip_cal_v103.bak","source_version":"v1.03","size_bytes":2210,"status":"incomplete"}],"total_bytes":50423,"complete_count":1}
