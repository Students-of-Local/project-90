---
name: s0900
description: Turn raw gambling surveillance field notes into a chronological observation log with time, location, subject, activity and observer.
---

# Develop and Maintain Log of Surveillance Observations (Project 90, <= 3B Tier)

## Output Format

Output one JSON object only, with exactly these keys in this order:

{"subject": "...", "area": "...", "observer": "...", "log": [{"time": "...", "location": "...", "activity": "..."}]}

No markdown fences. No prose before or after.

## Steps

1. Copy `subject`, `area` and `observer` exactly as written in the notes, with original capitalization.
2. Create one `log` entry per observation line, in the order the notes give them. Do not drop, merge or reorder entries.
3. For each entry copy `time`, `location` and `activity` exactly as written, keeping original capitalization and punctuation.
4. Keep `time` as written (HH:MM, 24-hour).
5. Check the object has exactly the four keys and each log entry has exactly three keys before answering.

## Traps (Do Not Do These)

- Do not paraphrase or summarize the activity text; copy it.
- Do not add observations that are not in the notes.
- Do not drop an observation because it seems minor.
- Do not change capitalization of names or places.
- Do not wrap output in ``` fences.

## Examples

### Example 1
Input:
Observer: Dana Whitcomb. Subject: Table 7 seat 3. Area: High Limit Room.
14:05 Table 7 - Subject placed chips on the pass line.
14:12 Cashier cage - Subject exchanged chips for cash.

Output:
{"subject": "Table 7 seat 3", "area": "High Limit Room", "observer": "Dana Whitcomb", "log": [{"time": "14:05", "location": "Table 7", "activity": "Subject placed chips on the pass line"}, {"time": "14:12", "location": "Cashier cage", "activity": "Subject exchanged chips for cash"}]}
