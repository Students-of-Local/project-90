---
name: s0898
description: Produce a JSON submission record for police evidence sent to a supervisor, crime lab, or court official for a legal proceeding.
---

# Submit Evidence for Legal Proceedings (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object with exactly these keys:

{"evidence_id": "<id>", "destination": "<supervisor|crime_lab|court_official>", "purpose": "legal_proceeding", "submitted_on": "<date>"}

No markdown fences, no prose.

## Steps

1. Find the evidence identifier in the note. Copy it exactly.
2. Decide the destination: supervisor, crime lab, or court official. Use the cues in the note.
3. Set purpose to legal_proceeding.
4. Copy the submission date exactly as written.
5. Output the single JSON object.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not add keys beyond the four listed.
- Do not change the evidence identifier or date text.

## Examples

### Example 1
Input: Evidence EV-4471 is going to the crime lab for analysis. Submitted 2024-03-12.
Output: {"evidence_id": "EV-4471", "destination": "crime_lab", "purpose": "legal_proceeding", "submitted_on": "2024-03-12"}

### Example 2
Input: Item EV-0093 handed to the court clerk on 2024-05-02.
Output: {"evidence_id": "EV-0093", "destination": "court_official", "purpose": "legal_proceeding", "submitted_on": "2024-05-02"}
