---
name: s0678
description: Compile a bibliography of specialized materials assigned for outside reading from a provided list, as fixed JSON.
---

# Bibliography of Outside-Reading Materials (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"course_topic": "<topic>", "entries": [{"title": "<title>", "author": "<author>", "year": <integer>, "material_type": "<journal_article|book|book_chapter|report>"}]}

## Steps

1. Copy the course topic exactly as written in the input.
2. Include only materials the input marks as assigned for outside reading.
3. For each one, copy title and author exactly as written.
4. Set year to the publication year as an integer (no quotes).
5. Set material_type from the input cue: "journal article" or "article in" gives journal_article; "book" or "monograph" gives book; "chapter" gives book_chapter; "report" or "white paper" gives report.
6. Keep entries in the order the input lists them.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add materials not marked for outside reading.
- Do not write years as strings.
- Do not invent authors, titles or years.
- Do not use material_type values outside the four listed.

## Examples

### Example 1
Input: Course topic: Family Budgeting. Assigned for outside reading: "Household Ledgers" by M. Pell, book, 2019.
Output:
{"course_topic": "Family Budgeting", "entries": [{"title": "Household Ledgers", "author": "M. Pell", "year": 2019, "material_type": "book"}]}
