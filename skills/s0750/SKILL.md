---
name: s0750
description: Proofread a transcript excerpt and report every misspelled word with its line number and correct spelling.
---

# Proofread Transcript Spelling (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"transcript_id": "<id>", "correction_count": <integer>, "corrections": [{"line": <integer>, "found": "<word>", "correct": "<word>"}]}

## Steps

1. Copy the transcript id from the header exactly, with its original capitalization and punctuation (`CR-2041-B` stays `CR-2041-B`).
2. Read each numbered transcript line in order. The line number is the number printed before the line.
3. For every word in the spoken text (not the speaker label), decide whether it is spelled correctly in standard English or in the glossary.
4. A word is misspelled when it is not a valid spelling of an English word, or when it is a common word spelled wrongly (`recieved`). Words in the glossary are correct as written.
5. For each misspelled word, record the line number, the word exactly as found (original capitalization, no punctuation), and its correct spelling.
6. Keep corrections in order of appearance. If no word is misspelled, use an empty list and count 0.
7. `correction_count` equals the length of `corrections`.

## Traps (Do Not Do These)

- Do not report a correctly spelled word, even an unusual proper name in the glossary.
- Do not change capitalization of `found`; copy it as written.
- Do not report the speaker label (`WITNESS:`, `COUNSEL:`) as a misspelling.
- Do not wrap output in fences.
- Do not drop an entry because the transcript is long; check every line.

## Examples

### Example 1
Input:
Transcript ID: CR-2041-B
1 COUNSEL: Please state your address for the record.
2 WITNESS: I live at 14 Mill Road, Brookfield.
3 COUNSEL: Did you recieve the notice on the ninth?
4 WITNESS: Yes, I did.
Glossary: Brookfield
Output:
{"transcript_id": "CR-2041-B", "correction_count": 1, "corrections": [{"line": 3, "found": "recieve", "correct": "receive"}]}

### Example 2
Input:
Transcript ID: DEP-118-A
1 WITNESS: The depot opened in March.
2 COUNSEL: Thank you.
Glossary: none
Output:
{"transcript_id": "DEP-118-A", "correction_count": 0, "corrections": []}
