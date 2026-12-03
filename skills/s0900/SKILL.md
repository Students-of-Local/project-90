---
name: s0900
description: Turn surveillance observation notes into a chronological observation log with one record per observation.
---

# Develop and Maintain Log of Surveillance Observations (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `log_title` and `entries`. `entries` is an array of objects with keys `time`, `location`, `subject`, `activity`. No markdown fences, no prose.

## Steps

1. Read the log header. Copy the log name exactly as written, capitalization included.
2. Read every observation line in input order. Do not skip or merge lines.
3. For each observation, copy `time`, `location`, `subject`, and `activity` exactly as written, keeping original capitalization and spacing.
4. Keep the order of observations exactly as they appear in the input.
5. Check: one entry per observation, no extra keys, all four fields present in every entry.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization: `Blackjack Table 4` stays `Blackjack Table 4`.
- Do not reorder observations by time.
- Do not invent fields or summarize activity.

## Examples

### Example 1
Input:
Log: Floor Watch
- 20:15 | Blackjack Table 4 | Seat 2 patron | Requested a second drink
- 21:02 | Cage Window 1 | Unknown male | Exchanged chips for cash
Output:
{"log_title": "Floor Watch", "entries": [{"time": "20:15", "location": "Blackjack Table 4", "subject": "Seat 2 patron", "activity": "Requested a second drink"}, {"time": "21:02", "location": "Cage Window 1", "subject": "Unknown male", "activity": "Exchanged chips for cash"}]}
