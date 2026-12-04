---
name: s0330
description: Turn a lab data request plus a database schema into a closed JSON query plan (tables, columns, aggregates, joins, filters, order, limit, script language) that a script is built from.
---

# Database Query Script Plan (Project 90, <= 3B Tier)

The input is a request from a research group plus a schema excerpt (tables, columns, keys).
You write the query as one JSON object. Output only the JSON: no ``` fences, no prose.

## Output Format (keys in this order)

{"script_language":..., "distinct":..., "select":[{"table":..., "column":..., "function":..., "group_by":...}], "from_table":..., "joins":[{"left_table":..., "left_column":..., "right_table":..., "right_column":...}], "filter_logic":..., "filters":[{"table":..., "column":..., "operator":..., "value":..., "value_type":...}], "order_by":[{"table":..., "column":..., "direction":...}], "row_limit":[...]}

## Steps

1. script_language: "sql" for a SQL script / .sql file, "python" for a Python / sqlite3 script, "r" for an R / DBI script.
2. distinct: true if the request says unique / distinct / remove duplicates. Otherwise false.
3. from_table: the main table the request is about (the table whose rows are listed or counted). Copy it exactly as in the schema.
4. select: one object per requested result column, in the order requested.
   - table and column: copy exactly from the schema (column name only, no table prefix).
   - function: "NONE" for a plain value; "COUNT" for number of / count of; "AVG" for average / mean; "MAX" for highest / maximum; "MIN" for lowest / minimum; "SUM" for total / sum of.
   - For COUNT use the table's key column (for example variant_id), never *.
   - group_by: true only when function is "NONE" AND at least one other select item has a function other than "NONE". In every other case false.
5. joins: one object for each other table the request needs. left_table.left_column = right_table.right_column, and right_table is the table being added. Use the key links in the schema (REFERENCES / foreign key). If one table is enough, "joins":[].
6. filters: one object per condition, in the order written.
   - operator: equal to / is exactly -> "="; other than / excluding -> "<>"; greater than / above / more than -> ">"; less than / below / under -> "<"; at least / or more -> ">="; at most / or less -> "<="; contains -> "LIKE".
   - Careful: "above" is ">" and "at least" is ">=". They are different.
   - value: copy exactly as written in the request, with original capital letters and digits. No quotes, no % signs, no units. Keep every digit.
   - value_type: "number" if the value is a plain number (like 0.05 or 1000000) and the operator is not LIKE. Otherwise "text".
   - No conditions: "filters":[].
7. filter_logic: "OR" if the request says any of / meets any. Otherwise "AND" (also when there are 0 or 1 filters).
8. order_by: one object per sort key. direction: "ASC" for lowest first / ascending / A to Z; "DESC" for highest first / descending / largest first. No ordering: "order_by":[].
9. row_limit: [N] if the request caps rows (top 10, first 5), for example [10]. Otherwise [].
10. Check: every table and column name appears in the schema; every string is copied with its original case; JSON is valid.

## Traps (Do Not Do These)

- Do not write the SQL text itself. Only the JSON plan.
- Do not add keys, comments or markdown.
- Do not put a table alias or a table prefix inside "column".
- Do not drop duplicates unless the request says so.
- Do not set group_by true on an aggregated column.
- Do not use quotes inside "value" (write Whole Blood, not 'Whole Blood').

## Example 1

Input:
Schema:
  TABLE genes (gene_id INTEGER PRIMARY KEY, symbol TEXT, chromosome TEXT)
  TABLE expression (expr_id INTEGER PRIMARY KEY, gene_id INTEGER REFERENCES genes(gene_id), tissue TEXT, log2_fc REAL, p_value REAL)
Request (Dr. Imani Okafor, Cell Biology): Python script please. For liver samples with p_value below 0.05, show each gene symbol with the average log2_fc, A to Z by symbol. All rows, no cap.

Output:
{"script_language":"python","distinct":false,"select":[{"table":"genes","column":"symbol","function":"NONE","group_by":true},{"table":"expression","column":"log2_fc","function":"AVG","group_by":false}],"from_table":"expression","joins":[{"left_table":"expression","left_column":"gene_id","right_table":"genes","right_column":"gene_id"}],"filter_logic":"AND","filters":[{"table":"expression","column":"tissue","operator":"=","value":"liver","value_type":"text"},{"table":"expression","column":"p_value","operator":"<","value":"0.05","value_type":"number"}],"order_by":[{"table":"genes","column":"symbol","direction":"ASC"}],"row_limit":[]}

## Example 2

Input:
Schema:
  TABLE samples (sample_id TEXT PRIMARY KEY, sample_type TEXT, read_count INTEGER, run_date TEXT)
Request (Harbor Genomics Core): Send a SQL script. List sample_id and read_count of unique rows where the sample meets any of the following: sample_type is exactly Whole Blood, or read_count at least 1000000. Highest first by read_count, first 5 only.

Output:
{"script_language":"sql","distinct":true,"select":[{"table":"samples","column":"sample_id","function":"NONE","group_by":false},{"table":"samples","column":"read_count","function":"NONE","group_by":false}],"from_table":"samples","joins":[],"filter_logic":"OR","filters":[{"table":"samples","column":"sample_type","operator":"=","value":"Whole Blood","value_type":"text"},{"table":"samples","column":"read_count","operator":">=","value":"1000000","value_type":"number"}],"order_by":[{"table":"samples","column":"read_count","direction":"DESC"}],"row_limit":[5]}
