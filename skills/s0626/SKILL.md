---
name: s0626
description: Compile a JSON bibliography of specialized outside-reading materials for an architecture course.
---

# Architecture Bibliography

A script (render.py) picks the first N entries and prints the final answer. You only extract fields from the input text. Everything you output must come from the input: never use values from the examples below.

## Output Format

Return only one JSON object, no fences, no prose:

{"course_topic": "<topic>", "sources_needed": <integer>, "entries": [{"author": "<author>", "title": "<title>", "year": <integer>}]}

## Steps

1. course_topic: one of exactly: architectural history, building technology, urban design, sustainable design, architectural theory. Take it from `area=...`, `Topic: ...`, or `the ... course` / the word in brackets. (cue words: history, technology, urban, sustainable, theory)
2. sources_needed: the number of sources requested (`sources_needed=2`, `required: 3 source(s)`, `We need 1 outside sources`). Copy it as an integer.
3. entries: go through the candidate lines of the input ONE BY ONE, top to bottom. A candidate is every row / bullet (`*`, `-`) / line that names a book. For each one write one entry, copying its own title, author and year from that line. Same ORDER as the input. Do not skip, merge, drop or reorder. Do not cut the list to the number requested; the script does that.
4. COUNT RULE: entries in your output = candidate lines in the input. If sources_needed is bigger than the number of lines, still output only the lines that exist. NEVER repeat a row, invent a row, or write a book that is not in the input.
5. The same title may appear on several lines with different authors or years. Keep each line as it is; do not replace a title or year with a different one.
6. Line layouts you will see:
   - `row 1: Ortega / The Stressed Frame / 1965` -> Surname / Title / Year
   - `* Form and Measure by R. Sato (1993)` -> Title by Author (Year): title is before "by", author after, year in brackets.
7. Author: write the full form from the surname:
   - Ortega -> A. Ortega
   - Lindqvist -> M. Lindqvist
   - Achebe -> J. Achebe
   - Sato -> R. Sato
   - Brandt -> T. Brandt
8. Title must be exactly one of: Form and Measure, Concrete Cities, The Stressed Frame, Light and Shelter, Public Space Reconsidered.
9. year is an integer copied from the input (no quotes), even if it looks odd (e.g. 2026).

## Traps

- No ``` fences, no extra keys.
- Do not mix up surnames: take the author from the same line as the title.
- Do not change titles or years. Do not use memory or the examples as data.
- Do not pad the list: 2 lines in the input means 2 entries in the output, even if 3 sources are requested.

## Example 1

Input:
REQUEST | area=urban design | cue=urban | sources_needed=1
  row 1: Ortega / The Stressed Frame / 1965
  row 2: Lindqvist / Form and Measure / 1953

Output:
{"course_topic": "urban design", "sources_needed": 1, "entries": [{"author": "A. Ortega", "title": "The Stressed Frame", "year": 1965}, {"author": "M. Lindqvist", "title": "Form and Measure", "year": 1953}]}

(The script then keeps only the first 1 entry.)

## Example 2 (bullet layout, fewer lines than requested)

Input:
Reading list worksheet for the sustainable design course (sustainable).
We need 3 outside sources from the candidates below.
* Concrete Cities by T. Brandt (2012)
* Concrete Cities by M. Lindqvist (1988)

Output (exactly 2 entries, one per bullet, nothing added):
{"course_topic": "sustainable design", "sources_needed": 3, "entries": [{"author": "T. Brandt", "title": "Concrete Cities", "year": 2012}, {"author": "M. Lindqvist", "title": "Concrete Cities", "year": 1988}]}

If the script prints a FIX: line, correct the reply as it says and answer again.
