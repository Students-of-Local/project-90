---
name: s0311
description: Turn a source data dictionary, foreign-key list and process step list into JSON documentation (column metadata, entity relationships, process flow).
---

# Warehouse Documentation (Project 90, <= 3B Tier)

Output ONE raw JSON object. No ``` fences, no prose before or after.

## Output Format

{"system_name":S,"process_name":P,"entities":[{"name":T,"columns":[{"name":C,"data_class":D,"warehouse_role":R}]}],"relationships":[{"child_entity":T,"parent_entity":T,"cardinality":X,"parent_link":L}],"process_flow":[{"step":N,"position":1,"step_kind":K}]}

## Steps

1. system_name = the system or company name, copied character for character (keep capitals, e.g. `Harbor Supply Co`). process_name = the process name, copied the same way.
2. entities: one object per table, in the input order. Copy table and column names exactly (lower case, underscores). Keep column order.
3. For each column set data_class from its source type:
   - VARCHAR -> text
   - INT -> integer
   - DATE or TIMESTAMP -> date_time
   - DECIMAL -> decimal
4. For each column set warehouse_role (check in this order):
   - PRIMARY KEY or FOREIGN KEY -> key
   - else data_class integer or decimal -> measure (a plain INT column that is not a key is a measure)
   - else -> descriptor (text and date_time columns)
5. relationships: one object per listed foreign-key link, in input order. Copy child and parent table names exactly.
   - cardinality: `one row per parent` -> one_to_one; `many rows per parent` -> one_to_many
   - parent_link: `NOT NULL` -> mandatory; `nullable` -> optional (the word mandatory here only means the foreign key cannot be empty)
6. process_flow: list EVERY step in the SAME order as the input list (do not sort). Copy the step name exactly with its capitals.
   - position: the step that follows `(start)` is 1. The step that follows step 1 is 2. Keep going until all steps are numbered. Each number is used once.
   - step_kind: position 1 -> start; the highest position -> end; all others -> middle.
7. Check: every name appears in the input; positions are 1..N once each; no extra keys.

## Traps (Do Not Do These)

- Do not reorder tables, columns, relationships or steps. Only `position` shows the process order.
- Do not invent tables, columns or steps. Do not add description text fields.
- Do not change case or spelling of names. Do not use the table prefix in column names.
- A key column is always `key`, even if it is INT.
- Numbers like position are plain integers, not strings.

## Example

Input:
Warehouse documentation request: Harbor Supply Co
Source tables
 customer: customer_id INT PRIMARY KEY; customer_name VARCHAR no key
 order_header: order_id INT PRIMARY KEY; customer_id INT FOREIGN KEY; order_date DATE no key; order_total DECIMAL no key
Relationships
 order_header.customer_id -> customer: NOT NULL, many rows per parent
Process: Order Fulfillment
 Ship Order follows Pick Order
 Receive Order follows (start)
 Pick Order follows Receive Order

Output:
{"system_name":"Harbor Supply Co","process_name":"Order Fulfillment","entities":[{"name":"customer","columns":[{"name":"customer_id","data_class":"integer","warehouse_role":"key"},{"name":"customer_name","data_class":"text","warehouse_role":"descriptor"}]},{"name":"order_header","columns":[{"name":"order_id","data_class":"integer","warehouse_role":"key"},{"name":"customer_id","data_class":"integer","warehouse_role":"key"},{"name":"order_date","data_class":"date_time","warehouse_role":"descriptor"},{"name":"order_total","data_class":"decimal","warehouse_role":"measure"}]}],"relationships":[{"child_entity":"order_header","parent_entity":"customer","cardinality":"one_to_many","parent_link":"mandatory"}],"process_flow":[{"step":"Ship Order","position":3,"step_kind":"end"},{"step":"Receive Order","position":1,"step_kind":"start"},{"step":"Pick Order","position":2,"step_kind":"middle"}]}
