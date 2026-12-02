---
name: s0626
description: Compile a JSON bibliography of specialized outside-reading materials for an architecture course.
---

# Architecture Bibliography (Project 90, <= 3B Tier)

## Output Format

Return only one JSON object, no fences, no prose:

{"course_topic": "<topic>", "entries": [{"author": "<author>", "title": "<title>", "year": <integer>}]}

## Steps

1. Read the course topic in the input. Use the exact topic string.
2. Read the number of sources requested.
3. List one entry per source from the catalog, using the exact author, title and year as written.
4. Do not invent authors, titles or years.
5. Check: entries count equals the requested number; year is an integer.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond course_topic and entries.
- Do not change titles or years.

## Examples

### Example 1
Input: topic is architectural history; need 1 source; catalog: A. Ortega, Form and Measure, 1998.
Output:
{"course_topic": "architectural history", "entries": [{"author": "A. Ortega", "title": "Form and Measure", "year": 1998}]}
