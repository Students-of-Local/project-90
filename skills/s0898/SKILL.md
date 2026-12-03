---
name: s0898
description: Summarize an evidence submission record (items, recipient category, submission date) for legal proceedings.
---

# Evidence Submission Summary

## Output Format

Return one JSON object only, no markdown fences, with exactly these keys:

{"case_number": "<string>", "recipient_type": "<supervisor|crime_lab|court_official>", "submission_date": "<YYYY-MM-DD>", "item_count": <integer>, "items": [{"evidence_id": "<string>", "description": "<string>"}]}

## Steps

1. Copy the case number exactly as written (for example `24-0417`), without the word "case" or "no.".
2. Find the RECIPIENT: the person or office the items are sent to (the words after "to", or after "recipient"). Decide recipient_type ONLY from that recipient word:
   - "supervisor" if the recipient is a supervisor, sergeant or lieutenant.
   - "crime_lab" if the recipient is a crime lab, laboratory or lab. Use it ONLY when the word "lab" or "laboratory" appears as the recipient.
   - "court_official" if the recipient is a court, judge, clerk or prosecutor.
   Other words in the record (evidence types such as fingerprints or blood, "legal proceedings", officer names) do NOT decide the recipient. Never guess crime_lab when the record says sergeant.
3. Copy the submission date as YYYY-MM-DD.
4. List every evidence item in input order. Copy evidence_id and description character for character, keeping the original capitalization ("Blood-stained towel" stays capitalized; "Pry bar" stays "Pry bar"). Items may be separated by `;`, new lines or "tag ... -"; leave out the separator and the dash.
5. Set item_count to the number of items listed.

## Traps (Do Not Do These)

- Do not drop, merge or reorder items.
- Do not invent evidence IDs or descriptions.
- Do not change capitalization of copied text.
- Do not pick recipient_type from the evidence or the phrase "legal proceedings"; use the recipient word only.
- Do not wrap the output in fences.

## Examples

### Example 1
Input: Case 24-0417 submitted to the Harbor Crime Lab on 2026-03-14: EV-1001 Blood-stained towel; EV-1002 Spent 9mm casing.
Recipient word: "Crime Lab" -> crime_lab.
Output:
{"case_number": "24-0417", "recipient_type": "crime_lab", "submission_date": "2026-03-14", "item_count": 2, "items": [{"evidence_id": "EV-1001", "description": "Blood-stained towel"}, {"evidence_id": "EV-1002", "description": "Spent 9mm casing"}]}

### Example 2
Input: Case 27-0147. Submitted 2026-01-14 to sergeant for legal proceedings. Items: EV-5707 Glass bottle with fingerprints; EV-1512 Harbor Supply Co receipt. Officer Garrow.
Recipient word: "sergeant" -> supervisor (not crime_lab, even though fingerprints are mentioned).
Output:
{"case_number": "27-0147", "recipient_type": "supervisor", "submission_date": "2026-01-14", "item_count": 2, "items": [{"evidence_id": "EV-5707", "description": "Glass bottle with fingerprints"}, {"evidence_id": "EV-1512", "description": "Harbor Supply Co receipt"}]}
