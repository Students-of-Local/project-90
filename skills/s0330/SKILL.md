---
name: s0330
description: Turn a lab database schema excerpt plus a data request ticket into a JSON query-script spec (driver, bind style, limit style, select, joins, filters).
---

# Database Query Script Spec (Project 90, <= 3B Tier)

You get a work packet: CREATE TABLE statements from a lab database and a request ticket from a scientist.
You plan the query script that answers the ticket. Your answer is ONE JSON object. No prose, no ``` fences.

## Output Format (keys in this order)

{"driver":..., "bind_style":..., "limit_style":..., "row_limit":N, "has_group_by":true|false,
 "select":[{"table":..,"column":..,"aggregate":..,"in_group_by":true|false,"sort_direction":..}],
 "joins":[{"table":..,"main_column":..,"other_column":..,"join_type":..}],
 "filters":[{"table":..,"column":..,"operator":..,"value":..,"value_handling":..}]}

`joins` and `filters` are `[]` when the ticket needs none. Keep the order the ticket lists items.

## Steps

1. Read the ticket: database engine, file to deliver, row cap (`Max rows`, 0 = no cap).
2. Find the main table: the base table the ticket names, else the table holding the records that are listed or counted.
3. Map every phrase in the ticket ("gene", "read depth") to the exact table and column name in the CREATE TABLE statements. Copy names character for character.
4. Every table other than the main table that supplies a selected or filtered column needs one `joins` entry. `main_column` is the key on the main table, `other_column` the key on the joined table (see the foreign key or the matching name).
5. `select`: one entry per output column. `aggregate` rule: raw value = none; how many = count; distinct count = count_distinct; mean = average; lowest = minimum; highest = maximum; total = sum.
6. `sort_direction`: ascending, descending, or none for each select entry.
7. `filters`: one entry per condition. `value` is copied exactly from the ticket: no quotes, original capitalization, digits as written.
8. Fill the derived fields with the tables below.

## Derived fields

join_type: matching rows only -> inner. Keep rows with no match -> left.

has_group_by: true ONLY if at least one select entry has an aggregate AND at least one has aggregate none. Otherwise false.
in_group_by: true for a select entry with aggregate none when has_group_by is true. Otherwise false.

limit_style (row_limit 0 -> none):
- sqlite, postgresql, mysql -> limit
- oracle -> fetch_first
- sqlserver -> top

bind_style and driver (deliverable decides):
- sql_file: driver none, bind_style none.
- shell_script: driver sqlite->sqlite3, postgresql->psql, mysql->mysql, oracle->sqlplus, sqlserver->sqlcmd. bind_style none.
- python_script: driver sqlite->sqlite3, postgresql->psycopg2, mysql->mysql-connector-python, oracle->oracledb, sqlserver->pyodbc.
  bind_style sqlite->qmark, postgresql->percent_s, mysql->percent_s, oracle->colon_numbered, sqlserver->qmark.
- r_script: driver DBI, bind_style qmark.

value_handling (look at the deliverable, then the filtered column's declared type):
- python_script or r_script -> bind_parameter (always).
- sql_file or shell_script: column type VARCHAR/TEXT/CHAR/DATE -> quoted_literal; INTEGER/REAL/FLOAT/NUMERIC -> bare_literal.

operator words: equals (is, equal to); not_equals (other than, not); greater_than (more than, above, >); at_least (at least, or more, >=: it INCLUDES the number); less_than (below, under, <); at_most (at most, no more than, <=: it INCLUDES the number); starts_with (begins with); contains (includes the text).

## Traps (Do Not Do These)

- Do not write SQL text. Only the JSON spec.
- Do not change names: `Lung Atlas Pilot` stays `Lung Atlas Pilot`; `gene_symbol` stays `gene_symbol`.
- row_limit is a number, has_group_by is true/false (no quotes on either).
- value is always a string, even for numbers: "30".
- If no select entry has an aggregate, has_group_by is false and every in_group_by is false.
- Do not drop an entry that the ticket needs, and do not add one it does not ask for.

## Example 1

Input:
Ticket 4412 - Dr. Okafor: Using the Python script route on our PostgreSQL warehouse, how many variant calls per gene in the Lung Atlas Pilot cohort with read depth at least 30? Show the gene and the count, biggest count first. Only calls whose sample is registered. Max rows (0 = unlimited): 25
Schema:
CREATE TABLE samples (sample_id INTEGER PRIMARY KEY, cohort_name VARCHAR(40), collected_on DATE);
CREATE TABLE variant_calls (call_id INTEGER PRIMARY KEY, sample_id INTEGER REFERENCES samples(sample_id), gene_symbol VARCHAR(20), read_depth INTEGER, allele_freq REAL);

Output:
{"driver":"psycopg2","bind_style":"percent_s","limit_style":"limit","row_limit":25,"has_group_by":true,"select":[{"table":"variant_calls","column":"gene_symbol","aggregate":"none","in_group_by":true,"sort_direction":"none"},{"table":"variant_calls","column":"call_id","aggregate":"count","in_group_by":false,"sort_direction":"descending"}],"joins":[{"table":"samples","main_column":"sample_id","other_column":"sample_id","join_type":"inner"}],"filters":[{"table":"samples","column":"cohort_name","operator":"equals","value":"Lung Atlas Pilot","value_handling":"bind_parameter"},{"table":"variant_calls","column":"read_depth","operator":"at_least","value":"30","value_handling":"bind_parameter"}]}

## Example 2

Input:
Request: SQL Server, deliver a plain .sql file. For tissue Liver Left Lobe list each gene and its highest TPM, highest first. Max rows (0 = unlimited): 10
CREATE TABLE expression_levels (level_id INT, gene_symbol VARCHAR(20), tissue VARCHAR(30), tpm FLOAT);

Output:
{"driver":"none","bind_style":"none","limit_style":"top","row_limit":10,"has_group_by":true,"select":[{"table":"expression_levels","column":"gene_symbol","aggregate":"none","in_group_by":true,"sort_direction":"none"},{"table":"expression_levels","column":"tpm","aggregate":"maximum","in_group_by":false,"sort_direction":"descending"}],"joins":[],"filters":[{"table":"expression_levels","column":"tissue","operator":"equals","value":"Liver Left Lobe","value_handling":"quoted_literal"}]}
