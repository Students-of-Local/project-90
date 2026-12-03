---
name: s0180
description: Extract quality register numbers; render.py computes the metrics and statuses against target.
---

# Quality metrics from a tracking register

You do NOT calculate anything. You only copy 8 numbers from the register into JSON. `scripts/render.py` does the division, rounding and status.

## Output format

Return one flat JSON object with exactly these keys, no other keys, no prose, no code fences:

- units_shipped (integer) - from "total units shipped"
- complaints (integer) - from "complaints recorded"
- inspections_total (integer) - from "inspections scheduled"
- inspections_on_time (integer) - from "completed on or before due date"
- deviations (integer) - from "quality deviations currently open"
- complaint_target_per_1000 (number) - from "complaints not to exceed X per 1000 units"
- on_time_target_percent (number) - from "on-time inspections at least X%" (no percent sign)
- deviation_target (integer) - from "open deviations maximum X"

## Steps

1. Read the register line by line and find each of the 8 numbers.
2. Remove thousands separators and keep every digit: `21,411` becomes `21411`, `233,000` becomes `233000`. Each comma stands for three more digits.
3. Do not mix up the numbers: units shipped is the big number in the Shipments log; complaints is the number in the Customer complaint log; the two inspection numbers are "scheduled" (total) first and "completed" (on time) second.
4. Write the JSON object. Do not compute rates, percents or statuses.

## Example

Input:
Quality tracking register - Harbor Supply Co, June period. Product line: valve assembly.
Shipments log: total units shipped 12,000 for the period.
Customer complaint log: 18 complaints recorded against the shipped lot.
Inspection schedule: 40 inspections scheduled; 37 completed on or before due date.
Deviation tracker: 2 quality deviations currently open.
Targets: complaints not to exceed 2.0 per 1000 units; on-time inspections at least 95.0%; open deviations maximum 3.

Output:
{"units_shipped":12000,"complaints":18,"inspections_total":40,"inspections_on_time":37,"deviations":2,"complaint_target_per_1000":2.0,"on_time_target_percent":95.0,"deviation_target":3}

If render.py replies with a FIX line, correct the named field and answer again with the JSON object only.
