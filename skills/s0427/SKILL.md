---
name: s0427
description: Produce backup records for robot programs and parameter sets from a backup log.
---

# Back up robot programs or parameters (Project 90, <= 3B Tier)

## Output Format

Return one JSON object, no code fences, no prose:
{"robot_name": "<copied robot name>", "records": [{"item_name": "...", "kind": "program" or "parameter", "destination": "...", "complete": "yes" or "no"}]}

## Steps

1. Copy the robot name exactly, keeping capitalization (e.g. `Cell Beta 7`).
2. List every program and parameter item in input order, one record per item.
3. Copy item_name and destination exactly, character for character.
4. kind is "program" when the log says program or prg; "parameter" when it says parameter, param or config.
5. complete is "yes" only when the checksum is verified ("checksum ok" or "verified"); otherwise "no". Note that "unverified" means "no".

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not drop items or reorder them.
- Do not change capitalization of names or paths.

## Examples

### Example 1
Input: Robot Cell Beta 7 backs up PICK_TRAY.PRG (program, v3.0, checksum ok) to /srv/bk/beta7.
Output: {"robot_name": "Cell Beta 7", "records": [{"item_name": "PICK_TRAY.PRG", "kind": "program", "destination": "/srv/bk/beta7", "complete": "yes"}]}
