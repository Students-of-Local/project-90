---
name: s0898
description: Summarize an evidence submission record (items, recipient category, submission date) for legal proceedings.
---

# Evidence Submission Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object only, no markdown fences, with exactly these keys:

{"case_number": "<string>", "recipient_type": "<supervisor|crime_lab|court_official>", "submission_date": "<YYYY-MM-DD>", "item_count": <integer>, "items": [{"evidence_id": "<string>", "description": "<string>"}]}

## Steps

1. Copy the case number exactly as written, keeping original capitalization.
2. Choose recipient_type: "supervisor" for a supervisor, sergeant or lieutenant; "crime_lab" for a crime lab or laboratory; "court_official" for a court, clerk or prosecutor.
3. Copy the submission date as YYYY-MM-DD.
4. List every evidence item in input order, copying evidence_id and description exactly.
5. Set item_count to the number of items listed.

## Traps (Do Not Do These)

- Do not drop, merge or reorder items.
- Do not invent evidence IDs or descriptions.
- Do not change capitalization of copied text.
- Do not wrap the output in fences.

## Examples

### Example 1
Input: Case 24-0417 submitted to the Harbor Crime Lab on 2026-03-14: EV-1001 blood-stained towel; EV-1002 spent 9mm casing.
Output:
{"case_number": "24-0417", "recipient_type": "crime_lab", "submission_date": "2026-03-14", "item_count": 2, "items": [{"evidence_id": "EV-1001", "description": "blood-stained towel"}, {"evidence_id": "EV-1002", "description": "spent 9mm casing"}]}
