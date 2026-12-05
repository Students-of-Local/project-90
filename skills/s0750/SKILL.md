---
name: s0750
description: Proofread transcript words for correct spelling and report each misspelling with its correction.
---

# Proofread Transcript Spelling (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with keys `corrections` (array) and `misspelled_count` (integer). No fences, no prose.

Each item in `corrections` has `as_written`, `correct_spelling`, `status`.

## Steps

1. Read each word in the input list.
2. Copy `as_written` exactly, keeping original capitalization.
3. Copy `correct_spelling` exactly as given.
4. If `as_written` differs from `correct_spelling`, set `status` to `misspelled`; otherwise `correct`.
5. Count the items with `status` = `misspelled` for `misspelled_count`.
6. Keep every input word in input order.

## Traps (Do Not Do These)

- Do not change capitalization: `Harbor` stays `Harbor`.
- Do not drop correct words.
- Do not wrap output in fences.

## Examples

### Example 1
Input words: recieved -> received; Harbor -> Harbor
Output:
{"corrections": [{"as_written": "recieved", "correct_spelling": "received", "status": "misspelled"}, {"as_written": "Harbor", "correct_spelling": "Harbor", "status": "correct"}], "misspelled_count": 1}
