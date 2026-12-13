---
name: sql-schema-transform
description: Map a natural-language analytics question over supplied TABLES to one bounded JSON query plan that a deterministic engine executes and grades against exact result rows.
---

# SQL Analytics Plan Card (Project 90, <= 3B Tier)

You get TABLES (a JSON object mapping each table name to a list of row objects) and one QUESTION.
Do NOT compute the answer. Map the QUESTION to ONE raw JSON query-plan object.
A deterministic engine executes your plan and compares the exact result rows.

## Hard Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- No markdown fences, no prose, no trailing text.
- Use table and column names exactly as they appear in TABLES. Never invent names.
- Emit only the keys you need. Always include from_table, select, and limit.
- Always include limit. Use 0 when the question asks for no row limit. Use N for "top N" or "first N".
- Never put a value in order_by that is not a select alias.

## Card Keys

- from_table: the table to read rows from (string).
- join: optional {"table", "left_key", "right_key"}. left_key is a column of from_table; right_key is a column of join.table.
- where: optional list of {"col", "op", "value"}. All conditions are ANDed. op is one of =, !=, >, <, >=, <=.
- group_by: optional list of column names (plain or table-qualified).
- select: required list of {"expr", "alias"}.
- order_by: optional list of {"col", "dir"}; dir is asc or desc; col must be a select alias.
- limit: integer row cap. Use 0 for no limit.

## Select Expr Forms

- Plain column name, such as amount.
- Table-qualified column name, such as products.category: the table name from TABLES, a dot, then the column.
- COUNT(*)
- SUM(col), AVG(col), MIN(col), MAX(col); col is plain or table-qualified.

alias is the output name the QUESTION asks for. If a plain column has no requested name, alias = the column name.
For COUNT(*) use alias count unless the QUESTION names another alias.

## Mapping Rules

1. "from <table>" -> from_table.
2. "Show/List/Return <colA> and <colB>" -> select entries in the SAME order they are named.
3. "where <col> equals/is <value>" -> op "=". "greater than" -> ">". "less than" -> "<". "at least" -> ">=". "at most" -> "<=". "not equal to" -> "!=".
4. "For each <col>" or "grouped by <col>" -> group_by [col], and select that column first.
5. "COUNT(*)" or "how many" -> COUNT(*). "total <col>" or "sum of <col>" -> SUM(col). "average <col>" -> AVG(col). "highest/maximum <col>" -> MAX(col). "lowest/minimum <col>" -> MIN(col).
6. "ordered by <alias> descending" -> order_by [{"col": "<alias>", "dir": "desc"}]. Ascending -> "asc".
7. "top N" or "first N" or "limit N" -> limit N.
8. "Join A to B on X = Y" -> from_table A, join {"table": "B", "left_key": "X", "right_key": "Y"}. After a join, a column still works as a plain name (category); the qualified form (products.category) names the same column and is accepted in select, SUM/AVG/MIN/MAX, where and group_by. Prefer the plain name when only one table has that column.

## Joined Column References

- Use a name exactly as it appears in TABLES. A join never renames a column.
- Plain and qualified spellings of one column are the same column, so GROUP BY category with select products.category is consistent.
- A qualified name must carry a real table from TABLES and a real column of that table. customers.category is rejected when customers is not joined.

## Examples

Example 1 (filter):
QUESTION: Show order_id and amount from orders where status equals 'shipped'.
{"from_table": "orders", "where": [{"col": "status", "op": "=", "value": "shipped"}], "select": [{"expr": "order_id", "alias": "order_id"}, {"expr": "amount", "alias": "amount"}], "limit": 0}

Example 2 (group count):
QUESTION: For each customer_id in orders, show customer_id and COUNT(*) as count, ordered by count descending.
{"from_table": "orders", "group_by": ["customer_id"], "select": [{"expr": "customer_id", "alias": "customer_id"}, {"expr": "COUNT(*)", "alias": "count"}], "order_by": [{"col": "count", "dir": "desc"}], "limit": 0}

Example 3 (group sum and limit):
QUESTION: For each region in customers, show region and SUM(amount) as total_amount, ordered by total_amount descending, limit 2.
{"from_table": "customers", "group_by": ["region"], "select": [{"expr": "region", "alias": "region"}, {"expr": "SUM(amount)", "alias": "total_amount"}], "order_by": [{"col": "total_amount", "dir": "desc"}], "limit": 2}

Example 4 (join and filter):
QUESTION: Join orders to customers on customer_id = id. Show name and amount where region equals 'West'.
{"from_table": "orders", "join": {"table": "customers", "left_key": "customer_id", "right_key": "id"}, "where": [{"col": "region", "op": "=", "value": "West"}], "select": [{"expr": "name", "alias": "name"}, {"expr": "amount", "alias": "amount"}], "limit": 0}

Example 5 (top N):
QUESTION: Return the top 3 rows from employees by salary descending. Show name and salary.
{"from_table": "employees", "select": [{"expr": "name", "alias": "name"}, {"expr": "salary", "alias": "salary"}], "order_by": [{"col": "salary", "dir": "desc"}], "limit": 3}

Example 6 (group average):
QUESTION: For each dept_id in employees, show dept_id and AVG(salary) as average_salary, ordered by average_salary descending.
{"from_table": "employees", "group_by": ["dept_id"], "select": [{"expr": "dept_id", "alias": "dept_id"}, {"expr": "AVG(salary)", "alias": "average_salary"}], "order_by": [{"col": "average_salary", "dir": "desc"}], "limit": 0}

Example 7 (join and group max):
QUESTION: Join sales to products on sku = sku. For each category, show category and MAX(revenue) as best_revenue, ordered by best_revenue descending.
{"from_table": "sales", "join": {"table": "products", "left_key": "sku", "right_key": "sku"}, "group_by": ["category"], "select": [{"expr": "products.category", "alias": "category"}, {"expr": "MAX(revenue)", "alias": "best_revenue"}], "order_by": [{"col": "best_revenue", "dir": "desc"}], "limit": 0}

## Resume

If output was rejected, keep every field that was not named in a FIX line.
Repair only the named field. Re-emit the whole JSON object.
