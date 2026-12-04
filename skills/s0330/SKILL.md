---
name: s0330
description: Turn a lab database ticket (schema plus request) into a fixed JSON query plan for a SQL or Python query script.
---

# Database Query Plan (Project 90, <= 3B Tier)

A researcher sends a ticket: database name, one table with typed columns, and a request.
You give the plan of the query script as ONE JSON object.

## Output Format

JSON only. No ``` fences, no extra words. Keys in this order:

{"database": "...", "table": "...", "language": "SQL", "aggregate": "none", "comparison": "=", "filter_value": "...", "sort_order": "NONE", "columns": [{"name": "...", "clause": "select", "literal": "not_applicable"}]}

## Steps

1. database: copy the database name exactly, same capitalization, without the engine in brackets.
2. table: copy the table name exactly.
3. language: the ticket asks for a Python script -> "Python". A plain SQL script or .sql file -> "SQL".
4. aggregate:
   - list each row / list the rows -> "none"
   - how many rows / count -> "COUNT"
   - average / mean of -> "AVG"
   - maximum / largest single value -> "MAX"
   - minimum / smallest single value -> "MIN"
5. comparison (filter column versus value):
   - is exactly / equals -> "="
   - is above / greater than -> ">"
   - is at least / or more -> ">="
   - is below / less than -> "<"
   - is at most / or less -> "<="
6. filter_value: copy the compared value exactly as written, no quotes, no units. Keep every digit and the decimal point (0.05 stays 0.05; 1,200 becomes 1200).
7. sort_order: largest first / descending -> "DESC". Smallest first / ascending -> "ASC". No sorting wanted -> "NONE".
8. columns: list EVERY column of the table, in the order of the schema, none dropped, none added.
   For each column pick the clause:
   - the request says report / show / return it -> "select"
   - the request says only rows where it ... (the filter column) -> "where"
   - the request says sort by / order by it -> "order_by"
   - not mentioned, or "not needed" / "ignore" -> "skip"
   Then pick literal:
   - clause "where" and the column type is TEXT -> "quoted"
   - clause "where" and the column type is INTEGER or REAL -> "bare"
   - every other clause -> "not_applicable"
   ("quoted" only describes how the value is written in the query. Look up the type in the schema line, not in the value.)
9. Copy column names character for character (case and underscores).

## Traps (Do Not Do These)

- Do not write SQL text or code. Only the JSON object.
- Do not wrap output in ``` fences.
- Do not skip columns marked ignore: output them with "skip".
- Do not put a column in two clauses: one clause per column.
- Do not add quote marks inside filter_value.

## Example 1

Input:
Ticket 4471, Harbor Lab Core
Database: Harbor Genomics DB (SQLite)
Table: gene_expression
Schema: gene_symbol TEXT; tissue TEXT; fold_change REAL; sample_id INTEGER; p_value REAL
Request: Please send a Python script. List each row. Report gene_symbol and sample_id, only rows where tissue is exactly liver. Sort by fold_change, largest first. p_value not needed.

Output:
{"database": "Harbor Genomics DB", "table": "gene_expression", "language": "Python", "aggregate": "none", "comparison": "=", "filter_value": "liver", "sort_order": "DESC", "columns": [{"name": "gene_symbol", "clause": "select", "literal": "not_applicable"}, {"name": "tissue", "clause": "where", "literal": "quoted"}, {"name": "fold_change", "clause": "order_by", "literal": "not_applicable"}, {"name": "sample_id", "clause": "select", "literal": "not_applicable"}, {"name": "p_value", "clause": "skip", "literal": "not_applicable"}]}

## Example 2

Input:
Database: Variant Registry
Table: variant_calls
Schema: variant_id INTEGER; read_depth INTEGER; chrom TEXT
Request: A plain SQL script please. Count the rows of variant_id, only rows where read_depth is at least 30. chrom not needed. No sorting needed.

Output:
{"database": "Variant Registry", "table": "variant_calls", "language": "SQL", "aggregate": "COUNT", "comparison": ">=", "filter_value": "30", "sort_order": "NONE", "columns": [{"name": "variant_id", "clause": "select", "literal": "not_applicable"}, {"name": "read_depth", "clause": "where", "literal": "bare"}, {"name": "chrom", "clause": "skip", "literal": "not_applicable"}]}
