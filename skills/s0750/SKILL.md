---
name: s0750
description: Proofread a transcript excerpt for misspelled words and report each correction with a count.
---

# Proofread Transcript Spelling (Project 90, <= 3B Tier)

## Output Format

Return one JSON object and nothing else. No markdown fences, no prose.

{"error_count": <integer>, "corrections": [{"misspelled": "<word>", "correction": "<word>"}]}

- `error_count` equals the number of entries in `corrections`.
- List corrections in the order the misspelled words appear in the transcript.
- Copy each `misspelled` word lowercase, exactly as typed in the transcript, without punctuation.
- Copy each `correction` lowercase, using the correct spelling from the reference list.

## Steps

1. Read the transcript excerpt carefully.
2. Read the reference word list.
3. Split the transcript into words. Strip surrounding punctuation from each word. Lowercase it.
4. For each word, if it is not in the reference list and it matches a reference word after a one-to-two-letter change (swapped letters, a missing letter, or an extra letter), it is misspelled. Its correction is that reference word.
5. Record misspelled words in order of appearance. Count them.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not correct words that already match a reference word.
- Do not change capitalization of proper names beyond lowercasing as described.
- Do not add entries for words that are not misspelled.
- Do not invent corrections for words with no close reference match.

## Examples

### Example 1
Input:
Transcript: The witness stated that the deposition was recieved on Monday.
Reference words: received, deposition, monday, witness
Output:
{"error_count": 1, "corrections": [{"misspelled": "recieved", "correction": "received"}]}

### Example 2
Input:
Transcript: Counsel for Harbor Supply Co asked the reporter to repeat the testimmony.
Reference words: counsel, harbor, supply, asked, reporter, repeat, testimony
Output:
{"error_count": 1, "corrections": [{"misspelled": "testimmony", "correction": "testimony"}]}
