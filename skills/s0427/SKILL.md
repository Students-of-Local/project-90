---
name: s0427
description: Produce a backup plan for robot programs and parameters from a controller inventory.
---

# Create back-ups of robot programs or parameters (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `controller` and `backups`. No markdown fences, no prose.

## Steps

1. Copy the controller name exactly as written in the header, with its original capitalization.
2. For each listed file, in input order, create one entry in `backups`.
3. Copy the file name exactly.
4. Set `kind` to `program` if the file is a robot program (cues: program, prog, job). Set it to `parameter` if the file is a parameter set (cues: parameter, param, config).
5. Copy `revision` as an integer.
6. Set `status`: if `checksum_ok` is `no`, use `failed_checksum`. If `checksum_ok` is `yes`, use `verified`.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop any file, even one with a failed checksum.
- Do not change capitalization of names or the controller.
- A failed checksum is never `verified`.

## Examples

### Example 1
Input facts: controller `Line Four Controller`; `weld_seq_a.job` program revision 4 checksum ok; `servo_gain.cfg` parameter revision 2 checksum mismatch.
Output:
{"controller": "Line Four Controller", "backups": [{"name": "weld_seq_a.job", "kind": "program", "revision": 4, "status": "verified"}, {"name": "servo_gain.cfg", "kind": "parameter", "revision": 2, "status": "failed_checksum"}]}
