---
name: s0626
description: Compile a bibliography of the specialized architecture materials assigned for outside reading from a course packet.
---

# Compile Outside-Reading Bibliography (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `course` and `entries`. No markdown fences, no prose.

```
{"course": "<course title>", "entries": [{"author": "...", "title": "...", "year": 0000, "publisher": "...", "assigned": "yes" or "no"}]}
```

## Steps

1. Read the packet. Find the course title in the header.
2. For every listed material, copy author, title, year and publisher exactly as printed. Keep original capitalization.
3. Set `assigned` to `yes` only when the line says the material is assigned for outside reading. Otherwise set `no`.
4. Keep every listed material in input order. Do not drop any.
5. Write year as an integer with four digits. Remove any thousands separators.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change capitalization of names or titles.
- Do not drop materials marked reference only; set assigned to no.
- Do not invent publishers or years not in the packet.

## Examples

### Example 1
Input: Course: History of Modern Housing. Halvorsen, M. "Dwelling Forms of the Interwar Period", Marlow Architectural Press, 1998, assigned for outside reading.
Output: {"course": "History of Modern Housing", "entries": [{"author": "Halvorsen, M.", "title": "Dwelling Forms of the Interwar Period", "year": 1998, "publisher": "Marlow Architectural Press", "assigned": "yes"}]}

### Example 2
Input: Course: Timber Structures. Okafor, T. "Cities Built in Concrete", Brenmoor Books Ltd, 2011, reference only.
Output: {"course": "Timber Structures", "entries": [{"author": "Okafor, T.", "title": "Cities Built in Concrete", "year": 2011, "publisher": "Brenmoor Books Ltd", "assigned": "no"}]}
