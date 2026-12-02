---
name: s0617
description: Compile a library circulation log into per-category checkout and overdue totals with the overdue rate, as one JSON object.
---

# Compile Library Circulation Records (Project 90, <= 3B Tier)

## Output Format

Return exactly one JSON object, no markdown fences, no prose:

{"library": "<branch>", "period": "<period>", "categories": [{"category": "book", "checkouts": 0, "overdue": 0}], "total_checkouts": 0, "total_overdue": 0, "overdue_rate_percent": 0.0}

## Steps

1. Copy `library` and `period` exactly from the input.
2. For each log line, take its category (book, dvd, or equipment) and add its checkouts and overdue counts into that category.
3. Keep categories in the order they first appear in the log. Do not add a category with no lines.
4. total_checkouts = sum of all checkouts. total_overdue = sum of all overdue.
5. overdue_rate_percent = 100 * total_overdue / total_checkouts, rounded to 1 decimal. If total_checkouts is 0, use 0.0.
6. Check the output is one JSON object with exactly the keys above.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys or prose.
- Do not merge equipment into books.
- Do not write the rate as a fraction; it is a percent.

## Examples

### Example 1
Input: Library Northside Branch, period 2026-02. Lines: book Atlas checkouts 14 overdue 3; equipment Projector A2 checkouts 5 overdue 0.
Output:
{"library": "Northside Branch", "period": "2026-02", "categories": [{"category": "book", "checkouts": 14, "overdue": 3}, {"category": "equipment", "checkouts": 5, "overdue": 0}], "total_checkouts": 19, "total_overdue": 3, "overdue_rate_percent": 15.8}
