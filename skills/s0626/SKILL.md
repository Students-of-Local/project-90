---
name: s0626
description: Compile a bibliography of specialized outside reading for an architecture course, as strict JSON.
---

# Architecture Reading Bibliography (Project 90, <= 3B Tier)

## Output Format

Return ONLY one JSON object, no fences, no prose:

{"course_topic": "<topic>", "entries": [{"author": "<author>", "year": <integer>, "title": "<title>", "publisher": "<publisher>", "format": "book|article|report"}]}

## Steps

1. Read the course topic. Copy it exactly into course_topic.
2. Read each source in the input. Make one entry per source, in the same order.
3. Copy author, title and publisher exactly as written.
4. year is the publication year as an integer, no quotes.
5. format: map the source kind. monograph or book -> "book"; journal or article -> "article"; report or white paper -> "report".
6. Do not add sources that are not in the input.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not write year as a string.
- Do not invent sources, authors or publishers.
- Do not change the wording of any title.

## Examples

### Example 1
Input: Topic: Adaptive reuse of mid-century buildings. Source: Ilse Varga, 2014, "Remaking the Concrete Office", Northgate Press, kind: monograph.
Output:
{"course_topic": "Adaptive reuse of mid-century buildings", "entries": [{"author": "Ilse Varga", "year": 2014, "title": "Remaking the Concrete Office", "publisher": "Northgate Press", "format": "book"}]}
