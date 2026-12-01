---
name: s0656
description: Compile a bibliography of specialized materials assigned for outside reading from a list of candidate readings.
---

# Compile Outside-Reading Bibliography (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object, no fences, no prose:

{"course_topic": "<topic>", "entries": [{"title": "...", "author": "...", "year": 2016, "source": "...", "type": "book"}]}

## Steps

1. Copy the course topic exactly as stated in the input.
2. Keep only readings marked as assigned for outside reading. Drop readings marked not assigned or optional.
3. Keep the input order of the remaining readings.
4. For each kept reading copy title, author, year, source exactly.
5. Set type to one of: book, article, chapter.
6. Year is an integer, not a string.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not include optional or unassigned readings.
- Do not reformat or abbreviate titles or author names.
- Do not write year as "2016" in quotes.

## Examples

### Example 1
Input: Course topic: Comparative Urban Policy. Readings: "Cities by Design" by R. Alder, 2016, Harbor Press, book, assigned for outside reading. "Zoning Reform Notes" by J. Ostrand, 2019, Civic Quarterly, article, optional.
Output: {"course_topic": "Comparative Urban Policy", "entries": [{"title": "Cities by Design", "author": "R. Alder", "year": 2016, "source": "Harbor Press", "type": "book"}]}
