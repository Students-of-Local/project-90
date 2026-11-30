---
name: table-convert
description: Extract unstructured prose lists or ragged ASCII tables into labeled cell JSON that renders into aligned Markdown, CSV, or JSON tables on <=3B local models.
---

# Table Extraction Card (Project 90, <= 3B Tier)

Extract the active table from user text into ONE raw JSON object starting with { and ending with }.
A deterministic script aligns labeled cells, applies updates and drops, deduplicates, sorts, and renders the target table.

## Output Schema Keys (Exact 8 Keys)

- format: "markdown", "csv", or "json" matching the requested target format.
- columns: ordered array of clean column header strings.
- rows: array of active rows; each row is an array of {"column": ..., "value": ...} objects.
- updates: array of {"row_key": ..., "column": ..., "new_value": ...} for corrections.
- drops: array of identifying cell strings for rows to remove.
- sort_by: target column name when sorting is requested, else "".
- sort_desc: true for descending sort, false for ascending or unsorted.
- dedupe: true when duplicate row removal is requested, else false.

## Extraction Rules

1. Target format: select "markdown", "csv", or "json" matching the requested output format.
2. Active dataset only: skip greetings, email headers, signatures, chat handles, log timestamps, and blocks labeled old, draft, ignore, or sample.
3. Column order: follow an explicit Columns list when provided; otherwise use the active header row or the key order of the first active row.
4. Labeled row cells: emit one {"column": ..., "value": ...} object per column in every active row, pairing positional cells left-to-right with columns and copying labeled Key: Value or Key = Value pairs directly with their exact column name.
5. Exact text cleanup: copy exact numbers, dates, currency symbols, internal pipes (|), and Unicode accents or diacritics (such as á, é, è, ñ, ø, ł; e.g. Nóra) verbatim while stripping outer quotes, markdown emphasis (** or backticks), and trailing colons on labels.
6. Empty cells: include every column in every row, using "" when a cell is blank or omitted.
7. Overrides and sorting: keep active rows in source order, list corrections in updates, list removed row identifiers in drops, and set sort_by, sort_desc, and dedupe as requested.

## Examples

Example 1 Input:
Format: markdown
+-------------+----------------+-------+
| **Catalog** | Book           | Shelf |
+-------------+----------------+-------+
| "BK-11"     | Northern Atlas | A2    |
| BK-19       | Botany Guide   | C4    |
+-------------+----------------+-------+

Example 1 Output:
{"format": "markdown", "columns": ["Catalog", "Book", "Shelf"], "rows": [[{"column": "Catalog", "value": "BK-11"}, {"column": "Book", "value": "Northern Atlas"}, {"column": "Shelf", "value": "A2"}], [{"column": "Catalog", "value": "BK-19"}, {"column": "Book", "value": "Botany Guide"}, {"column": "Shelf", "value": "C4"}]], "updates": [], "drops": [], "sort_by": "", "sort_desc": false, "dedupe": false}

Example 2 Input:
Convert active workshop tools to CSV:
Sample draft (ignore): Condition=Old | Tool=Chisel | Bay=Bay-0
- Condition: Ready | Tool: Lathe | Bay: Bay-1
- Bay: Bay-3 | Tool: Router | Condition: Repair
- Tool: Planer | Bay: Bay-2 | Condition: Retired
Actually drop Planer and update Router Condition to Ready.

Example 2 Output:
{"format": "csv", "columns": ["Condition", "Tool", "Bay"], "rows": [[{"column": "Condition", "value": "Ready"}, {"column": "Tool", "value": "Lathe"}, {"column": "Bay", "value": "Bay-1"}], [{"column": "Bay", "value": "Bay-3"}, {"column": "Tool", "value": "Router"}, {"column": "Condition", "value": "Repair"}], [{"column": "Tool", "value": "Planer"}, {"column": "Bay", "value": "Bay-2"}, {"column": "Condition", "value": "Retired"}]], "updates": [{"row_key": "Router", "column": "Condition", "new_value": "Ready"}], "drops": ["Planer"], "sort_by": "", "sort_desc": false, "dedupe": false}

Example 3 Input:
Output as a JSON table with columns Route, Driver, Stops, sorted by Stops descending:
1. Driver: Tessa Holloway; Route: East-Loop; Stops: 14
2. Route: South-Loop; Driver: Gavin Bell; Stops:
3. Stops: 9; Route: West-Loop; Driver: Nóra Quinn

Example 3 Output:
{"format": "json", "columns": ["Route", "Driver", "Stops"], "rows": [[{"column": "Driver", "value": "Tessa Holloway"}, {"column": "Route", "value": "East-Loop"}, {"column": "Stops", "value": "14"}], [{"column": "Route", "value": "South-Loop"}, {"column": "Driver", "value": "Gavin Bell"}, {"column": "Stops", "value": ""}], [{"column": "Stops", "value": "9"}, {"column": "Route", "value": "West-Loop"}, {"column": "Driver", "value": "Nóra Quinn"}]], "updates": [], "drops": [], "sort_by": "Stops", "sort_desc": true, "dedupe": false}
