---
name: s0533
description: Analyze a raw molecular dataset table (microarray, proteomics or sequencing counts) and call each feature upregulated, downregulated, not_significant or low_signal, with counts and a verdict, as one JSON object.
---

# Differential Expression Calls (Project 90, <= 3B Tier)

Input: an export of a molecular run. It has a header (dataset name, platform, analysis plan with a fold-change cutoff, a p-value cutoff and a background level) and a table with one row per gene/probe/protein: control value, treated value, p-value.

Output: ONE JSON object. No ``` fences, no extra words before or after.

## Output Format

{"dataset_id":"<name>","calls":[{"gene":"<name>","call":"<call>"}],"up_count":0,"down_count":0,"not_significant_count":0,"low_signal_count":0,"verdict":"<verdict>"}

`call` is exactly one of: `upregulated`, `downregulated`, `not_significant`, `low_signal`.
`verdict` is exactly one of: `differential_expression_found`, `no_differential_expression`.

## Steps

1. Find the three numbers in the analysis plan: FOLD (fold-change cutoff, a plain ratio such as 2 or 1.5), PCUT (p-value cutoff, such as 0.05) and BG (background level).
2. Copy the dataset name exactly, same capitals and spaces, into `dataset_id`.
3. Go through the table rows in order. Write one entry in `calls` per row, in the same order, no row skipped, none added. Copy each gene name exactly as written.
4. For each row, with C = control value, T = treated value, P = p-value, pick the call by testing the rules IN THIS ORDER and stopping at the first that is true:
   - Rule 1 `low_signal`: C is less than BG AND T is less than BG (both below). If only one is below BG, this rule does not apply.
   - Rule 2 `not_significant`: P is greater than or equal to PCUT. (P equal to PCUT is NOT significant.)
   - Rule 3 `upregulated`: T is greater than or equal to FOLD times C. (Multiply FOLD by C, then compare with T.)
   - Rule 4 `downregulated`: C is greater than or equal to FOLD times T. (Multiply FOLD by T, then compare with C.)
   - Rule 5 `not_significant`: none of the rules above was true.
5. Count the calls: `up_count` = rows called upregulated, `down_count` = downregulated, `not_significant_count`, `low_signal_count`. The four counts add up to the number of rows.
6. `verdict` = `differential_expression_found` if up_count + down_count is 1 or more; otherwise `no_differential_expression`.
7. Re-check: number of entries in `calls` equals number of table rows, and the counts match your calls.

## Traps (Do Not Do These)

- Do not use log values. Compare the raw values with FOLD times the other group's value.
- Names like `low_signal` mean exactly Rule 1 (both groups below background). A low-intensity gene with only one group below BG is judged by Rules 2 to 5.
- Check Rule 1 BEFORE the p-value. A row with a tiny p-value but both values below BG is still `low_signal`.
- Decimal values: 0.049 is less than 0.05; 0.05 is not less than 0.05.
- Do not reorder, sort, or drop rows. Do not invent fields. Do not rename calls (no "up", "down").
- Thousands separators: if a value is written `1,250`, it is 1250.
- Ignore extra columns (probe IDs, chip positions, flags, annotation) and comment lines. Use only control, treated and p-value.

## Example

Input:
RUN REPORT  Dataset: Harbor Lung Pilot   Platform: expression microarray
Analysis plan: fold-change cutoff 2.0x; significance p < 0.05; background level 100
Gene    Control_mean  Treated_mean  p_value
TP53    200           640           0.001
MYC     500           180           0.01
GAPDH   900           950           0.40
Olfr12  40            60            0.02
IL6     300           500           0.03

Work:
- FOLD 2, PCUT 0.05, BG 100.
- TP53: C 200, T 640. Not both below 100. P 0.001 < 0.05. T 640 >= 2 x 200 = 400, so upregulated.
- MYC: C 500, T 180. P 0.01 ok. T 180 >= 2 x 500 = 1000? No. C 500 >= 2 x 180 = 360? Yes, so downregulated.
- GAPDH: P 0.40 >= 0.05, so not_significant.
- Olfr12: C 40 and T 60 are both below 100, so low_signal.
- IL6: P ok. T 500 >= 600? No. C 300 >= 1000? No. So not_significant.
- Counts: up 1, down 1, not_significant 2, low_signal 1. Up + down = 2, so differential_expression_found.

Output:
{"dataset_id":"Harbor Lung Pilot","calls":[{"gene":"TP53","call":"upregulated"},{"gene":"MYC","call":"downregulated"},{"gene":"GAPDH","call":"not_significant"},{"gene":"Olfr12","call":"low_signal"},{"gene":"IL6","call":"not_significant"}],"up_count":1,"down_count":1,"not_significant_count":2,"low_signal_count":1,"verdict":"differential_expression_found"}
