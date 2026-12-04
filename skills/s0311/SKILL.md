---
name: s0311
description: Turn a schema excerpt plus a business process step log into JSON documentation (column metadata, entity relationships, process flow).
---

# Data Model and Process Documentation (Project 90, <= 3B Tier)

The input is a work document with (a) a list of table columns, (b) foreign key
relationships between tables, (c) a business process name and its steps.
It may be CREATE TABLE text, a data dictionary table, or bullet lists.
You answer with ONE JSON object. No ``` fences, no words before or after it.

## Output Format

{"process_name": "...",
 "metadata": [{"table_name": "...", "column_name": "...", "column_class": "...", "required": "..."}],
 "relationships": [{"parent_table": "...", "child_table": "...", "cardinality": "...", "parent_participation": "..."}],
 "process_flow": [{"step_name": "...", "flow_position": 1, "lane_change": "..."}]}

Write one row per line inside each array. Exactly these keys, no others.

## Steps

1. process_name: copy the process title exactly, same capitalization.
2. metadata: ONE row per column listed in the input (every table, every column).
   - table_name and column_name: copy character for character (underscores, case).
   - Decide key (PK, FK or none), type, and NULL rule of the column, then:
   - column_class (check in this order, first match wins):
     1. column is PK or FK (any type) -> "key"
     2. type INT, INTEGER, BIGINT, SMALLINT, DECIMAL, NUMERIC -> "measure"
        (even for counts, years or codes: the rule only looks at the type)
     3. type DATE, TIMESTAMP, TIMESTAMPTZ -> "time"
     4. everything else (VARCHAR, CHAR, TEXT, BOOLEAN, BIT) -> "attribute"
   - required: "yes" if the column is PK, or says NOT NULL. Otherwise "no"
     (nullable, NULL allowed). A PK is always "yes". An FK follows its own NULL rule.
     If a column is marked both PK and FK, treat it as PK.
3. relationships: ONE row per foreign key relationship.
   - child_table = the table that HOLDS the foreign key column.
   - parent_table = the table that column REFERENCES. Copy both names exactly
     (customers and customer are different names).
   - cardinality: "one_to_one" ONLY if the FK column is UNIQUE or the input says
     "one row per parent". Otherwise (many rows per parent, or no unique mention)
     "one_to_many".
   - parent_participation: "mandatory" ONLY if the FK column is NOT NULL.
     If the FK column is nullable / NULL allowed -> "optional".
     (Here "mandatory" means a NOT NULL foreign key, nothing else.)
4. process_flow: ONE row per process step.
   a. List the sequence numbers of all steps (Seq, Step #, Order, No.).
      Smallest number = flow_position 1, next smallest = 2, and so on.
      Use the number rank, NOT the printed row order and NOT the raw number.
      Numbers like 10, 20, 30 give positions 1, 2, 3.
   b. lane_change:
      - position 1 -> "start"
      - position p > 1: find the step at position p-1. If its lane (team or
        system) is written exactly the same as this step's lane -> "same_lane".
        If the lane text is different -> "handoff".
   c. step_name: copy exactly, same capitalization.
5. Rows may be written in the order the input prints them. Do not drop rows.
   Do not sort process_flow rows by position; the flow_position number carries the order.
6. Before answering: count rows (columns, relationships, steps) against the
   input; check flow_position uses 1..N once each; check only one "start".

## Reading messy layouts

- Type like VARCHAR(60) or DECIMAL(10,2): only the word counts.
- Key cell blank, "-" or "none" means no key (not PK/FK).
- "REFERENCES customer_account" or "-> customer_account" on a column of table
  sales_order: parent = customer_account, child = sales_order.
- A foreign key column appears BOTH in metadata (as a column row) and in
  relationships (once per relationship).
- Process steps may appear in a table, a numbered list or sentences. The
  lane may be called Owner, Team, Lane, System or Department.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not change names: keep `Harbor Supply Co Order Intake`, `Warehouse Team`,
  `sales_order` exactly as written.
- Do not invent columns, tables or steps that the input does not list.
- flow_position is a number (3), not text ("3").
- Do not call a plain INT column "attribute": plain integers are "measure".
- Do not call an FK column "measure" or "attribute": it is "key".

## Example

Input:
Harbor Supply Co Order Intake - data model
customer_account.account_id BIGINT PK NOT NULL
customer_account.opened_on DATE nullable, no key
sales_order.account_id INT FK NOT NULL -> customer_account, many rows per parent
sales_order.order_total DECIMAL(10,2) NOT NULL, no key
sales_order.is_rush BOOLEAN nullable, no key

Process: Harbor Supply Co Order Intake
Seq 30 | Pack Order | Warehouse Team
Seq 10 | Receive Order | Sales Desk
Seq 20 | Check Stock | Warehouse Team

Work:
- account_id PK -> key, required yes. opened_on DATE -> time, nullable -> no.
- sales_order.account_id FK -> key, NOT NULL -> yes. order_total DECIMAL -> measure, yes.
- is_rush BOOLEAN -> attribute, nullable -> no.
- Relationship: child sales_order, parent customer_account, not unique -> one_to_many,
  NOT NULL -> mandatory.
- Ranks: Seq 10 = 1, Seq 20 = 2, Seq 30 = 3. Check Stock (2) follows Receive Order
  (Sales Desk vs Warehouse Team) -> handoff. Pack Order (3) follows Check Stock
  (both Warehouse Team) -> same_lane.

Output:
{"process_name": "Harbor Supply Co Order Intake",
 "metadata": [
 {"table_name": "customer_account", "column_name": "account_id", "column_class": "key", "required": "yes"},
 {"table_name": "customer_account", "column_name": "opened_on", "column_class": "time", "required": "no"},
 {"table_name": "sales_order", "column_name": "account_id", "column_class": "key", "required": "yes"},
 {"table_name": "sales_order", "column_name": "order_total", "column_class": "measure", "required": "yes"},
 {"table_name": "sales_order", "column_name": "is_rush", "column_class": "attribute", "required": "no"}],
 "relationships": [
 {"parent_table": "customer_account", "child_table": "sales_order", "cardinality": "one_to_many", "parent_participation": "mandatory"}],
 "process_flow": [
 {"step_name": "Pack Order", "flow_position": 3, "lane_change": "same_lane"},
 {"step_name": "Receive Order", "flow_position": 1, "lane_change": "start"},
 {"step_name": "Check Stock", "flow_position": 2, "lane_change": "handoff"}]}
