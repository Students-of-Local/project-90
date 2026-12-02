---
name: s0750
description: Proofread a transcript and report each misspelled word with its correct spelling, by line number.
---

# Proofread Transcript Spelling (Project 90, <= 3B Tier)

## Output Format

Return ONLY a JSON object, no fences, no prose:

{"corrections": [{"line_no": <int>, "misspelled": "<word>", "correct": "<word>"}]}

## Steps

1. Read each transcript line in order. Line 1 is the first line.
2. For every word that is misspelled, add one entry.
3. Use the exact word as it appears in the line for "misspelled".
4. Use the correct standard English spelling for "correct".
5. List entries in order of appearance.
6. If there are no misspellings, return {"corrections": []}.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not correct capitalization, punctuation, or speaker labels.
- Do not invent errors that are not in the text.
- Do not add fields other than line_no, misspelled, correct.

## Examples

### Example 1
Input:
WITNESS: I recieved the notice on Tuesday.
COUNSEL: Please describe the acommodation.
Output:
{"corrections": [{"line_no": 1, "misspelled": "recieved", "correct": "received"}, {"line_no": 2, "misspelled": "acommodation", "correct": "accommodation"}]}
