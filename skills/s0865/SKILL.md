---
name: s0865
description: Turn a short facility note into a structured clerical record (type, date, animal count, entries) as JSON.
---

# Clerical Record From Facility Note (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"record_type": "<report|inventory|maintenance>", "date": "<date as written>", "animal_count": <integer>, "entries": ["<entry>", ...]}

## Steps

1. Find the record type. Use "inventory" if the note says inventory or stock. Use "maintenance" if it says maintenance or cleaning. Otherwise use "report" (it says report or summary).
2. Copy the date exactly as written in the note.
3. Find the number of animals the note states. Write it as an integer, not a string.
4. Copy each recorded action as one entry string, exactly as written, in the order given.
5. Check: all four keys present, no extra keys, animal_count is a number.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write animal_count as a string.
- Do not paraphrase entries; copy them.
- Do not add keys that are not in the output format.

## Examples

### Example 1
Input: Monthly report for 2024-03-07: 12 rabbits. Weighed rabbits. Logged feed.
Output:
{"record_type": "report", "date": "2024-03-07", "animal_count": 12, "entries": ["Weighed rabbits", "Logged feed"]}
