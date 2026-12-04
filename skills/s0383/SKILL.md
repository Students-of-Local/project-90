---
name: s0383
description: Compile an electrical engineering study data sheet (load, voltage drop, short-circuit or harmonic study; existing or proposed) into one JSON study report.
---

# Electrical Study Data Compilation and Report (Project 90, <= 3B Tier)

You get a study data sheet: a header, a table of equipment rows (limit and measured value) and a cost estimate.
You return ONE JSON object: the compiled report. No markdown fences, no extra words.

## Output Format (keys in this order)

{"project_title":"","site":"","prepared_by":"","study_date":"YYYY-MM-DD","study_type":"","scope":"","report_type":"","items":[{"name":"","utilization_pct":0.0,"status":"","rank":1}],"summary":{"item_count":0,"within_count":0,"near_count":0,"exceed_count":0,"highest_utilization_pct":0.0,"total_cost":0.0,"recommendation":""}}

## Steps (do them in order)

1. Header. Copy character for character, keeping capital letters:
   - project_title = the Project / Title line (only the title).
   - site = the Site line (for example `Harbor Supply Co Distribution Center`).
   - prepared_by = the name after Prepared by / Engineer, keep a suffix like `, PE`.
   - study_date = the date as YYYY-MM-DD.
2. study_type (pick by the words in the document):
   - `load_study`: load study, peak demand vs rated kVA.
   - `voltage_drop_study`: voltage drop study.
   - `short_circuit_study`: short-circuit study, fault current vs interrupting rating.
   - `harmonic_study`: harmonic study, THD.
3. scope: `existing_installation` if the equipment is existing / in service / as-built.
   `proposed_project` if it is proposed / planned design / not yet built.
4. report_type: existing_installation gives `condition_report`; proposed_project gives `feasibility_report`.
5. items: one entry per table row, SAME ORDER as the table. name = first column, copied exactly.
   - utilization_pct = measured / limit x 100, rounded to 1 decimal (5 rounds up). Use the limit column and the measured column. Ignore other columns and notes.
   - status from the rounded utilization_pct:
     - `within_limit`: 80.0 or less. (80.0 exactly is still within_limit.)
     - `near_limit`: more than 80.0 up to and including 100.0.
     - `exceeds_limit`: more than 100.0. (100.0 exactly is near_limit, not exceeds.)
   - rank: 1 = highest utilization_pct, 2 = next, and so on. Equal values: the earlier row gets the smaller rank.
6. summary:
   - item_count = number of rows; within_count, near_count, exceed_count = how many rows have each status (they add up to item_count).
   - highest_utilization_pct = the largest utilization_pct.
   - total_cost = sum of all estimate lines in dollars, 2 decimals. Remove thousands commas keeping every digit: `12,750` is 12750, `2,450.00` is 2450.00.
   - recommendation from scope and the counts (check top to bottom, take the first that is true):
     - existing_installation: exceed_count > 0 gives `corrective_action_required`; else near_count > 0 gives `monitor_and_plan_upgrade`; else `no_action_needed`.
     - proposed_project: exceed_count > 0 gives `revise_design_before_approval`; else near_count > 0 gives `approve_with_design_margin_review`; else `proceed_as_designed`.
7. Re-read: names match the sheet, counts add up, ranks are 1..N once each.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not reorder rows; rank is a number, the items list stays in table order.
- Do not put units or % signs in numbers.
- Do not use the label's everyday meaning: `near_limit` includes 100.0; `within_limit` includes 80.0.
- Do not invent rows, names or cost lines; do not drop a row because it looks like a note, but ignore header, notes and totals lines that are not equipment rows.
- Do not change a name's spelling or capitals.

## Example 1 (existing load study)

Input:
Project: Warehouse Feeder Load Study
Site: Harbor Supply Co Distribution Center
Prepared by: Dana Whitlock, PE
Study date: 2025-03-14
Scope: existing installation, in service
Feeder | Rated kVA | Peak demand kVA
F-1 Dock Lighting | 150 | 96
F-2 Cold Storage | 500 | 487
F-3 Conveyor MCC | 400 | 428
Corrective estimate: Replace F-3 breaker 2,450.00; Add monitoring meter 1,180.50

Work: 96/150 = 64.0 within; 487/500 = 97.4 near; 428/400 = 107.0 exceeds. Cost 2450.00 + 1180.50 = 3630.50. Existing + exceeds.

Output:
{"project_title":"Warehouse Feeder Load Study","site":"Harbor Supply Co Distribution Center","prepared_by":"Dana Whitlock, PE","study_date":"2025-03-14","study_type":"load_study","scope":"existing_installation","report_type":"condition_report","items":[{"name":"F-1 Dock Lighting","utilization_pct":64.0,"status":"within_limit","rank":3},{"name":"F-2 Cold Storage","utilization_pct":97.4,"status":"near_limit","rank":2},{"name":"F-3 Conveyor MCC","utilization_pct":107.0,"status":"exceeds_limit","rank":1}],"summary":{"item_count":3,"within_count":1,"near_count":1,"exceed_count":1,"highest_utilization_pct":107.0,"total_cost":3630.5,"recommendation":"corrective_action_required"}}

## Example 2 (proposed short-circuit study)

Input:
Project: Eastgate Solar Tie-In Short-Circuit Study
Site: Eastgate Substation Yard 4
Engineer: Priya Nandakumar
Date: 2025-06-02
Status: proposed project, not yet built
Equipment | Interrupting rating kA | Calculated fault current kA
Bus A breaker | 25 | 18.5
Bus B breaker | 25 | 21
Recloser R7 | 12 | 9.6
Estimate: Protection relay study 4,200; Breaker upgrade allowance 12,750

Work: 18.5/25 = 74.0 within; 21/25 = 84.0 near; 9.6/12 = 80.0 within (80.0 is within). Ranks: Bus B 1, Recloser R7 2, Bus A 3. Cost 16950.00. Proposed + near.

Output:
{"project_title":"Eastgate Solar Tie-In Short-Circuit Study","site":"Eastgate Substation Yard 4","prepared_by":"Priya Nandakumar","study_date":"2025-06-02","study_type":"short_circuit_study","scope":"proposed_project","report_type":"feasibility_report","items":[{"name":"Bus A breaker","utilization_pct":74.0,"status":"within_limit","rank":3},{"name":"Bus B breaker","utilization_pct":84.0,"status":"near_limit","rank":1},{"name":"Recloser R7","utilization_pct":80.0,"status":"within_limit","rank":2}],"summary":{"item_count":3,"within_count":2,"near_count":1,"exceed_count":0,"highest_utilization_pct":84.0,"total_cost":16950.0,"recommendation":"approve_with_design_margin_review"}}
