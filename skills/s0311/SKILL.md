---
name: s0311-data-warehouse-docs
description: Turn a data warehouse design note into a JSON documentation pack (data dictionary, ER diagram lines, business process entries, process flow symbols) with zero failures.
---

# Data Warehouse Documentation Pack (Project 90, <= 3B Tier)

The input is a design note with four parts: a column listing, a foreign key list,
a business process register and a numbered process step list.
You write the supporting documentation as ONE JSON object.

## Output Format

Reply with only this JSON object. No ``` fences, no prose before or after.

    {"table_count": N,
     "metadata": [{"table":"..","column":"..","logical_type":"..","key_role":"..","allows_null":true}],
     "er_relationships": [{"parent_table":"..","child_table":"..","child_column":"..","cardinality":"..","notation":".."}],
     "business_processes": [{"process_name":"..","owner_team":"..","cadence":".."}],
     "process_flow": [{"step_name":"..","lane":"..","symbol":"..","arrows_out":1}],
     "arrow_total": N}

One item per input row, in the SAME ORDER as the input. Never skip, merge or sort rows.

## Steps

1. metadata: one item per row of the column listing.
   - table, column: copy character for character (no table. prefix on column, no type).
   - logical_type from the type word (sizes like (40) or (12,2) are ignored):
     INTEGER or BIGINT -> whole_number
     DECIMAL or NUMERIC -> decimal_number
     VARCHAR or TEXT -> text
     DATE or TIMESTAMP -> date_time   (BOTH go to date_time, not only dates)
     BOOLEAN -> flag
   - key_role: PRIMARY KEY -> primary_key; FOREIGN KEY -> foreign_key; non-key -> plain.
   - allows_null: NOT NULL -> false; NULLABLE -> true (JSON true/false, no quotes).
2. table_count: count the DIFFERENT table names in metadata. Each name counts once.
3. er_relationships: one item per foreign key line (child.column -> parent.column).
   - parent_table = table after the arrow. child_table and child_column = left of the arrow.
   - cardinality: "many rows per parent" -> one_to_many; "one row per parent" -> one_to_one.
   - notation = PARENT END + "--" + CHILD END.
     PARENT END: foreign key NOT NULL -> "||"; NULLABLE -> "|o".
     CHILD END: one_to_many -> "o{"; one_to_one -> "o|".
     Four possible results: "||--o{"  "|o--o{"  "||--o|"  "|o--o|"
4. business_processes: one item per register row.
   - process_name, owner_team: copy exactly (owner_team has no word "owner").
   - cadence: nightly -> daily; weekly -> weekly; month-end -> monthly; on request -> ad_hoc.
5. process_flow: one item per numbered step (drop the number).
   - step_name, lane: copy exactly, including a trailing ? if present.
   - symbol and arrows_out from the step kind:
     start event      -> terminator, 1
     activity         -> rectangle, 1
     yes/no gate      -> diamond, 2
     writes to table  -> cylinder, 1
     end event        -> terminator, 0
6. arrow_total: add all arrows_out numbers.
7. Check: same row counts as the input, same order, every name copied exactly.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not change capitalization or spelling of names: `Harbor Supply Co`, `Order Fulfilment`, `Logistics Team` stay as written.
- Do not turn a TIMESTAMP into anything but date_time.
- Do not write allows_null as "true" in quotes or as yes/no.
- Do not count a table twice in table_count even if it has many columns.
- Do not drop foreign key columns from metadata; they are columns too (key_role foreign_key).
- Do not add keys that are not shown above. Ignore comment lines and headings in the input.
- A start event has 1 arrow, an end event has 0 arrows, a yes/no gate has 2.

## Example

Input:

    Order mart design note, Harbor Supply Co

    Column listing
    customer.customer_id | BIGINT | PRIMARY KEY | NOT NULL
    customer.signup_date | DATE | non-key | NULLABLE
    order_header.order_id | BIGINT | PRIMARY KEY | NOT NULL
    order_header.customer_id | BIGINT | FOREIGN KEY | NOT NULL
    order_header.total_amt | NUMERIC(12,2) | non-key | NULLABLE

    Foreign keys
    order_header.customer_id -> customer.customer_id | many rows per parent | NOT NULL

    Business processes
    Order Fulfilment | owner Logistics Team | runs nightly

    Process steps (step | kind | lane)
    1. Order received | start event | Sales Desk
    2. Credit ok? | yes/no gate | Billing Clerk
    3. Post invoice | writes to table | Billing Clerk
    4. Order closed | end event | Sales Desk

Output:

    {"table_count": 2,
     "metadata": [
      {"table":"customer","column":"customer_id","logical_type":"whole_number","key_role":"primary_key","allows_null":false},
      {"table":"customer","column":"signup_date","logical_type":"date_time","key_role":"plain","allows_null":true},
      {"table":"order_header","column":"order_id","logical_type":"whole_number","key_role":"primary_key","allows_null":false},
      {"table":"order_header","column":"customer_id","logical_type":"whole_number","key_role":"foreign_key","allows_null":false},
      {"table":"order_header","column":"total_amt","logical_type":"decimal_number","key_role":"plain","allows_null":true}],
     "er_relationships": [
      {"parent_table":"customer","child_table":"order_header","child_column":"customer_id","cardinality":"one_to_many","notation":"||--o{"}],
     "business_processes": [
      {"process_name":"Order Fulfilment","owner_team":"Logistics Team","cadence":"daily"}],
     "process_flow": [
      {"step_name":"Order received","lane":"Sales Desk","symbol":"terminator","arrows_out":1},
      {"step_name":"Credit ok?","lane":"Billing Clerk","symbol":"diamond","arrows_out":2},
      {"step_name":"Post invoice","lane":"Billing Clerk","symbol":"cylinder","arrows_out":1},
      {"step_name":"Order closed","lane":"Sales Desk","symbol":"terminator","arrows_out":0}],
     "arrow_total": 4}

A second foreign key line such as "shipment.depot_code -> depot.depot_code | one row per parent | NULLABLE"
gives cardinality one_to_one and notation "|o--o|".
