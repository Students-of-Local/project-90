---
name: s0750
description: Proofread a transcript snippet and list misspelled words with correct spellings as JSON.
---

# Proofread Transcript Spelling (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"errors": [{"misspelled": "<word as written>", "correct": "<correct spelling>"}]}

If every word is spelled correctly, return {"errors": []}.

## Steps

1. Read the transcript text.
2. For each word, decide whether its spelling is correct.
3. For each misspelled word, copy it exactly as written into "misspelled" and give its correct spelling in "correct".
4. Do not list a word twice.
5. Do not change capitalization or punctuation in the words you copy.
6. Output the JSON object only.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys other than "errors", "misspelled", "correct".
- Do not flag correctly spelled words.
- Do not correct grammar or word choice; only spelling.

## Examples

### Example 1
Input:
The witness said she would recieve the package.
Output:
{"errors": [{"misspelled": "recieve", "correct": "receive"}]}

### Example 2
Input:
The committee met on Tuesday.
Output:
{"errors": []}
