---
name: s0626
description: Compile a bibliography of specialized outside reading materials for an architecture course from a source list.
---

# Compile Bibliographies of Specialized Materials (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with keys `course_title`, `count`, `entries`. No markdown fences, no prose.

## Steps

1. Read the course title exactly as written. Copy it character for character, keeping original capitalization.
2. Read every source in the list. Copy each author and title exactly, keeping original capitalization.
3. Keep every source whose kind is `book`, `article`, or `monograph`. Keep all of them.
4. Convert the year to an integer. Keep the year digits; do not add commas.
5. Set `count` to the number of entries.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not change capitalization of any author or title.
- Do not drop sources.
- Do not add sources that are not in the list.

## Examples

### Example 1
Input: Course "Theories of Built Form". Sources: Lena Ortiz, "Ground Plans in Practice", 2019, book.
Output:
{"course_title": "Theories of Built Form", "count": 1, "entries": [{"author": "Lena Ortiz", "title": "Ground Plans in Practice", "year": 2019, "kind": "book"}]}

### Example 2
Input: Course "Harbor Studio Seminar". Sources: Marco Bell, "Facade Systems Review", 2021, article; Ada Kim, "Load Paths", 2008, monograph.
Output:
{"course_title": "Harbor Studio Seminar", "count": 2, "entries": [{"author": "Marco Bell", "title": "Facade Systems Review", "year": 2021, "kind": "article"}, {"author": "Ada Kim", "title": "Load Paths", "year": 2008, "kind": "monograph"}]}
