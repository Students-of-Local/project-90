---
name: s0330
description: Turn a database data-request ticket into one JSON query-script specification (table, parameter style, columns, typed filters, sort, LIMIT/OFFSET, export format).
---

# Query Script Specification (Project 90, <= 3B Tier)

You read a data request ticket (it has a table, a schema list, wanted columns,
filters, sort, paging, engine, script language, export format). You answer with
ONE JSON object that fixes every part of the query script. No ``` fences, no
extra words before or after.

## Output Format (keys exactly, in this order)

{"ticket_id":"...","table":"...","language":"...","placeholder":"...",
"query_kind":"...","select_columns":[{"name":"..."}],
"conditions":[{"column":"...","operator":"...","value":"...","value_kind":"..."}],
"join_word":"...","sort_column":"...","sort_direction":"...",
"row_limit":0,"row_offset":0,"output_format":"..."}

## Steps (do them in order)

1. ticket_id: copy the ticket / request id character for character.
2. table: copy the table name character for character.
3. language: `python` if the ticket wants a Python script / program.
   `sql_script` if it wants a plain SQL script or .sql file.
4. placeholder (how values reach the query):
   - language is sql_script -> `inline_literal`
   - language is python and engine is SQLite -> `question_mark`
   - language is python and engine is PostgreSQL or MySQL -> `percent_s`
5. query_kind:
   - `plain_list`: "list the rows with" / "pull the rows with" the columns.
   - `distinct_list`: "unique values of" / "each distinct combination of".
   - `count_per_group`: "how many rows for each" / "count of rows per".
6. select_columns: the wanted columns, in the order the ticket lists them,
   names copied exactly (keep underscores and capitals). One object each.
7. conditions: one object per filter, in the order listed. Never reorder.
   - column and value: copy exactly as written (keep capitals, spaces, dates,
     decimals like 30.5). Do not add quotes. Do not drop a comma-free value.
   - operator (exact rule, NOT everyday meaning):
     - `equals`: "is exactly", "equal to"
     - `not_equals`: "is not", "other than", "not equal to"
     - `greater_than`: "greater than", "more than", "above" (strictly bigger,
       the equal value is NOT kept)
     - `at_least`: "at least", "no less than", "or more" (bigger OR equal)
     - `less_than`: "less than", "below", "under" (strictly smaller)
     - `at_most`: "at most", "no more than", "or less" (smaller OR equal)
     - `contains`: "contains", "includes the text" (LIKE with % around)
   - value_kind: find the filtered column in the schema list.
     Type INTEGER, BIGINT, REAL or DOUBLE -> `number`.
     Type TEXT, VARCHAR or DATE -> `text`.
     If the operator is `contains`, always `text`.
8. join_word: ticket says "all of the following" / "every condition" -> `and`.
   "any one of the following" / "either condition" -> `or`.
9. sort_column: copy exactly. sort_direction: "oldest first", "smallest first",
   "A to Z" -> `asc`. "newest first", "largest first", "Z to A" -> `desc`.
10. Paging (integers, no quotes). If a number has a comma, remove it:
    `1,000` -> 1000 (keep every digit).
    - row_limit = page_size x page_count
    - row_offset = page_size x (start_page - 1)
11. output_format: "CSV" -> `csv`; "tab-delimited" -> `tsv`;
    "JSON Lines" -> `json_lines`.
12. Check: every name and value you wrote appears in the ticket; arrays are
    not empty; row_limit and row_offset are plain integers.

## Traps (Do Not Do These)

- Do not write SQL text or code; only this JSON object.
- Do not wrap output in ``` fences.
- Do not change capitalization: `Harbor Genomics Core` stays as is.
- Do not use `greater_than` for "at least" (equal rows are kept by at_least).
- Do not put a schema column that is not requested into select_columns.
- Do not add keys that are not in the skeleton.
- value is always a JSON string ("5000"), row_limit/row_offset are numbers.

## Example 1

Input:
Ticket: BIO-2291 | Genomics Core data request
Please write a Python script for our PostgreSQL server (table sample_registry).
Table columns: sample_id VARCHAR; collected_on DATE; site VARCHAR; read_count INTEGER
We need the unique values of: site, collected_on.
Keep rows where all of the following hold:
 - read_count is at least 5000
 - site is not Harbor Genomics Core
Sort by collected_on, oldest first. Write the result as CSV.
Paging: page size 200 rows; start at page 3; fetch 2 pages.

Output:
{"ticket_id":"BIO-2291","table":"sample_registry","language":"python","placeholder":"percent_s","query_kind":"distinct_list","select_columns":[{"name":"site"},{"name":"collected_on"}],"conditions":[{"column":"read_count","operator":"at_least","value":"5000","value_kind":"number"},{"column":"site","operator":"not_equals","value":"Harbor Genomics Core","value_kind":"text"}],"join_word":"and","sort_column":"collected_on","sort_direction":"asc","row_limit":400,"row_offset":400,"output_format":"csv"}

(row_limit = 200 x 2 = 400. row_offset = 200 x (3 - 1) = 400.)

## Example 2

Input:
Request GX-0417. Deliver a plain SQL script against the SQLite file (table variant_calls).
Schema: call_id INTEGER, gene TEXT, quality REAL, filter_status TEXT
Give me how many rows for each gene.
Rows qualify if any one of the following holds:
 - quality is more than 30.5
 - filter_status contains PASS
Order by gene, Z to A. Export as tab-delimited. Page size 50, first page 1, 4 pages.

Output:
{"ticket_id":"GX-0417","table":"variant_calls","language":"sql_script","placeholder":"inline_literal","query_kind":"count_per_group","select_columns":[{"name":"gene"}],"conditions":[{"column":"quality","operator":"greater_than","value":"30.5","value_kind":"number"},{"column":"filter_status","operator":"contains","value":"PASS","value_kind":"text"}],"join_word":"or","sort_column":"gene","sort_direction":"desc","row_limit":200,"row_offset":0,"output_format":"tsv"}
