---
name: s0311
description: Turn a data warehouse design packet (columns, foreign keys, process steps) into one JSON document of column metadata, ER diagram entries and process flow entries.
---

# Warehouse Documentation (Project 90, <= 3B Tier)

You read a design packet and write supporting documentation as ONE JSON object.
No markdown fences. No text before or after the JSON.

## Output Format

{"subject_area":S,"process_name":P,
"column_metadata":[{"table_name":T,"column_name":C,"data_category":..,"key_type":..,"is_required":..}],
"er_relationships":[{"child_table":T,"parent_table":T,"fk_column":C,"cardinality":..,"parent_participation":..,"mermaid_symbol":..}],
"process_flow":[{"step_no":1,"step_name":N,"owner":O,"shape":..,"next_step":X,"handoff":..}],
"column_count":0,"relationship_count":0,"step_count":0,"decision_count":0}

## Steps

1. subject_area = text after "Subject area:". process_name = text after "Process name:". Copy character for character, keep capital letters.
2. column_metadata: ONE object per column line, same order as the input. Never skip, never reorder.
   - table_name = text before the dot in table.column. column_name = text after the dot.
   - data_category from the type: INTEGER or DECIMAL = numeric. VARCHAR (any length) = text. DATE or TIMESTAMP = temporal.
   - key_type: "primary key" = primary. "foreign key" = foreign. "no key" = attribute.
   - is_required: "NOT NULL" = yes. "NULLABLE" = no. (NOT NULL means yes.)
3. er_relationships: ONE object per foreign key line, same order.
   - child_table = table that holds the foreign key (left of the arrow). parent_table = table after the arrow. fk_column = column name only (no table).
   - cardinality: "unique index" = one_to_one. "plain index" = one_to_many.
   - parent_participation: "NOT NULL" = mandatory. "NULLABLE" = optional.
   - mermaid_symbol (pick from parent_participation and cardinality):
     - mandatory + one_to_many = "||--o{"
     - optional + one_to_many = "|o--o{"
     - mandatory + one_to_one = "||--o|"
     - optional + one_to_one = "|o--o|"
4. process_flow: ONE object per process step row, same order.
   - step_no = 1, 2, 3 ... in row order.
   - step_name, owner, next_step: copy from the row. next_step is the word none for an end step.
   - shape: "start event" = terminator. "end event" = terminator. "task" = rectangle. "decision gateway" = diamond.
   - handoff: step 1 is always no. Later steps: yes if owner is different from the owner of the step just before, otherwise no.
5. Counts: column_count = number of column_metadata rows. relationship_count = number of er_relationships rows. step_count = number of process_flow rows. decision_count = number of rows with shape diamond. Count the rows you wrote.
6. Check: row counts equal the input line counts; every enum word is spelled exactly as above; numbers are plain integers (no quotes).

## Traps (Do Not Do These)

- Do not add keys. Do not rename keys. Do not add a description or summary.
- Do not change case: "Order Desk" stays "Order Desk", not "order desk".
- Do not put the table name in fk_column or column_name.
- Do not treat TIMESTAMP as text. DATE and TIMESTAMP are both temporal.
- Do not drop the foreign key columns from column_metadata: they get key_type foreign.
- A decision step is shape diamond, not rectangle. A start or end step is terminator.
- Do not put numbers in quotes: "step_no":1 not "step_no":"1".

## Examples

### Example 1
Input:
HARBOR SUPPLY CO - warehouse load design notes
Subject area: Order Management

1. Source columns (table.column | type | key | null rule)
orders.order_id | INTEGER | primary key | NOT NULL
orders.customer_id | INTEGER | foreign key | NOT NULL
orders.order_date | DATE | no key | NOT NULL
customers.customer_id | INTEGER | primary key | NOT NULL
customers.region_name | VARCHAR(40) | no key | NULLABLE

2. Foreign keys (child.column -> parent, index, null rule)
orders.customer_id -> customers, plain index, NOT NULL

3. Process name: Order Fulfilment
Step | Owner | Type | Next
Order received | Order Desk | start event | Check stock
Check stock | Warehouse Team | decision gateway | Pick items
Pick items | Warehouse Team | task | Ship order
Ship order | Dispatch | task | Order closed
Order closed | Dispatch | end event | none

Output:
{"subject_area":"Order Management","process_name":"Order Fulfilment",
"column_metadata":[
{"table_name":"orders","column_name":"order_id","data_category":"numeric","key_type":"primary","is_required":"yes"},
{"table_name":"orders","column_name":"customer_id","data_category":"numeric","key_type":"foreign","is_required":"yes"},
{"table_name":"orders","column_name":"order_date","data_category":"temporal","key_type":"attribute","is_required":"yes"},
{"table_name":"customers","column_name":"customer_id","data_category":"numeric","key_type":"primary","is_required":"yes"},
{"table_name":"customers","column_name":"region_name","data_category":"text","key_type":"attribute","is_required":"no"}],
"er_relationships":[
{"child_table":"orders","parent_table":"customers","fk_column":"customer_id","cardinality":"one_to_many","parent_participation":"mandatory","mermaid_symbol":"||--o{"}],
"process_flow":[
{"step_no":1,"step_name":"Order received","owner":"Order Desk","shape":"terminator","next_step":"Check stock","handoff":"no"},
{"step_no":2,"step_name":"Check stock","owner":"Warehouse Team","shape":"diamond","next_step":"Pick items","handoff":"yes"},
{"step_no":3,"step_name":"Pick items","owner":"Warehouse Team","shape":"rectangle","next_step":"Ship order","handoff":"no"},
{"step_no":4,"step_name":"Ship order","owner":"Dispatch","shape":"rectangle","next_step":"Order closed","handoff":"yes"},
{"step_no":5,"step_name":"Order closed","owner":"Dispatch","shape":"terminator","next_step":"none","handoff":"no"}],
"column_count":5,"relationship_count":1,"step_count":5,"decision_count":1}
