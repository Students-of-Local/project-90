---
name: s0865
description: Write a clerical census report for lab animals (per-room counts and total) from a facility animal census record.
---

# Lab Animal Census Clerical Report (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object with exactly these keys, in this order:

{"report_title": "Animal Census Report", "facility": "<facility name>", "total_animals": <integer>, "rooms": [{"room": "<room id>", "animal_count": <integer>}]}

No markdown fences. No extra prose.

## Steps

1. Copy the facility name exactly as written in the record header, with its original capitalization (example: `Harbor Supply Co`). Do not drop any suffix.
2. List every room in the record, in the order it appears. Copy each room identifier exactly (example: `Room 4B`).
3. For each room, read the animal count as an integer. Keep every digit (`1,200` becomes `1200`).
4. Set total_animals to the sum of all room counts.
5. Set report_title to exactly `Animal Census Report`.

## Traps (Do Not Do These)

- Do not lowercase or rename the facility or room names.
- Do not drop digits when removing thousands separators.
- Do not omit a room, even if its count is 0.
- total_animals must equal the sum of the room counts.

## Examples

### Example 1
Input: Facility: Harbor Supply Co. Room 4B: 3 animals. Room 2A: 4 animals.
Output:
{"report_title": "Animal Census Report", "facility": "Harbor Supply Co", "total_animals": 7, "rooms": [{"room": "Room 4B", "animal_count": 3}, {"room": "Room 2A", "animal_count": 4}]}
