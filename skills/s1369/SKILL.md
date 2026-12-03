---
name: s1369
description: Read a welding, soldering, or brazing work order or production schedule and report the job instructions and specifications.
---

# Read Job Instructions and Specifications (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else:

{"job_id": "...", "process": "...", "base_material": "...", "part_length_mm": 0, "tolerance_mm": 0, "quantity": 0, "due_date": "YYYY-MM-DD", "schedule_status": "..."}

No markdown fences. No extra prose.

## Steps

1. Find the work order identifier. Copy it character for character, original capitalization included (example: `WO-40217`).
2. Find the process. Use `welding` for weld/MIG/TIG wording, `soldering` for solder wording, `brazing` for braze wording.
3. Copy the base material name exactly as printed, original capitalization included (example: `Harbor Steel 4130`).
4. Read the nominal part length in millimetres. Keep the number as written.
5. Read the plus/minus tolerance in millimetres.
6. Read the quantity as an integer. Remove thousands separators but keep every digit: `1,200` becomes `1200`.
7. Read the due date and write it as `YYYY-MM-DD`.
8. Set `schedule_status`:
   - `on_schedule` only when the document says on schedule or on track.
   - `behind_schedule` when it says behind schedule or late.
   - `ahead_of_schedule` when it says ahead of schedule or early.
9. Check every field before answering. Every field must be present.

## Traps (Do Not Do These)

- Do not change the capitalization of identifiers or material names.
- Do not drop digits when removing commas.
- Do not write the date in any form other than `YYYY-MM-DD`.
- Do not invent a value that is not in the input.

## Examples

### Example 1
Input: Work order WO-40217 for Harbor Steel 4130, brazing. Nominal length 250.5 mm, plus/minus 0.2 mm. Quantity 1,200 pieces. Due 2026-03-14. The schedule shows the job on schedule.
Output:
{"job_id": "WO-40217", "process": "brazing", "base_material": "Harbor Steel 4130", "part_length_mm": 250.5, "tolerance_mm": 0.2, "quantity": 1200, "due_date": "2026-03-14", "schedule_status": "on_schedule"}
