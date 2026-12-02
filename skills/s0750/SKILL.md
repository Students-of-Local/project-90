---
name: s0750
description: Proofread transcript words for spelling; list each misspelled word with its correction.
---

# Proofread Transcript Spelling (Project 90)

## Output Format

Return one JSON object and nothing else:

{"transcript": "<transcript name>", "corrections": [{"transcribed": "<word>", "correct": "<word>"}]}

No markdown fences, no prose.

## Steps

1. Read the transcript name from the header line. Copy it exactly, original capitalization included.
2. Go through each checked entry in order.
3. An entry whose status says it was spelled correctly or needs no change is NOT a correction. Skip it.
4. An entry marked misspelled (or saying it should read another word) IS a correction. Add it to corrections with the transcribed word and the correct word, copied character for character.
5. Keep corrections in the order they appear.
6. If there are no misspellings, return an empty corrections array.

## Traps

- Do not wrap output in ``` fences.
- Do not add corrections for correctly spelled words.
- Copy words with their original capitalization.
- Do not invent words that are not in the entries.

## Examples

### Example 1
Input:
Transcript: Deposition of R. Alvarez, page 4
- recieve should read receive (misspelled)
- Harbor spelled correctly
Output:
{"transcript": "Deposition of R. Alvarez, page 4", "corrections": [{"transcribed": "recieve", "correct": "receive"}]}

### Example 2
Input:
Transcript: Hearing Volume 2
- Harbor Supply Co spelled correctly
Output:
{"transcript": "Hearing Volume 2", "corrections": []}
