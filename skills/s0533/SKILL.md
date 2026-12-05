---
name: s0533
description: Classify features of a molecular results table (microarray, proteomics, sequencing) as up, down, not_significant or excluded and count them, as one JSON object.
---

# Differential-expression table analysis (Project 90, <= 3B Tier)

Input: a report with a dataset name, the assay, a methods note with two cutoffs, and a table with one row per feature (probe, gene or protein). Output: ONE JSON object. No code fences, no extra words.

## Output Format

{"dataset_id": "<name>", "assay": "<microarray|proteomics|sequencing>", "features": [{"feature_id": "<id>", "log2fc": <number>, "result": "<up|down|not_significant|excluded>"}], "up_count": <int>, "down_count": <int>, "not_significant_count": <int>, "excluded_count": <int>}

## Steps

1. Copy the dataset name character for character, with its capitalization and spaces (for example `Kidney Panel Batch 7`). Put it in `dataset_id`.
2. `assay`: write `microarray` if the report says microarray or probe set; `proteomics` if it says proteomics or mass spectrometry; `sequencing` if it says RNA-seq or sequencing.
3. Find the two cutoffs in the methods note:
   - MIN = the smallest absolute log2 fold change that counts (fold-change cutoff).
   - PMAX = the largest adjusted p-value that counts (adjusted p / FDR cutoff).
4. Go through the table rows in the same order as the input. Write ONE entry for EVERY row. Never skip, merge or reorder rows.
5. For each row:
   - `feature_id`: copy exactly as written.
   - `log2fc` = treated value minus control value (log2 scale, two decimals). Example: control 8.40, treated 7.20 gives -1.20. Use the log2 control and log2 treated columns, not raw intensities.
   - `result`, check in this order and stop at the first rule that fits:
     1. detection call is `absent` (below background): `excluded`. This wins over everything else.
     2. adjusted p is larger than PMAX: `not_significant`.
     3. log2fc is at or above +MIN: `up`.
     4. log2fc is at or below -MIN: `down`.
     5. otherwise: `not_significant`.
   - Equal to a cutoff passes it (log2fc 1.00 with MIN 1.00 is `up`; p 0.05 with PMAX 0.05 is significant).
   - `not_significant` also covers a big change whose p is too high. Its everyday meaning is wider than "no change".
   - `excluded` is only for an `absent` call, not for a bad p-value.
6. Count the results: `up_count`, `down_count`, `not_significant_count`, `excluded_count`. The four counts add up to the number of rows.
7. Check: same number of features as table rows, counts match your results, valid JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not change the case of names: `Kidney Panel Batch 7` stays as written.
- Do not use control minus treated. It is always treated minus control.
- Do not drop absent rows: they appear with result `excluded` and their log2fc.
- Do not put a number in quotes. Counts are plain integers.
- Ignore other columns (raw intensity, annotation, fold-change in linear scale, chromosome).

## Example

Input:
Report: Kidney Panel Batch 7. Platform: microarray (probe set level).
Methods: features kept when |log2FC| >= 1.00 and adjusted p <= 0.05.
feature  ctrl_log2  trt_log2  adj_p   detection
TP53     6.10       7.35      0.0120  present
CDKN1A   8.40       7.20      0.0300  present
GAPDH    5.00       5.40      0.0010  present
MYC      9.00       10.50     0.2000  present
ACTB     4.10       6.30      0.0010  absent

Work: TP53 diff 1.25, p ok: up. CDKN1A diff -1.20, p ok: down. GAPDH diff 0.40: not_significant. MYC diff 1.50 but p 0.2 is too high: not_significant. ACTB is absent: excluded, diff 2.20.

Output:
{"dataset_id": "Kidney Panel Batch 7", "assay": "microarray", "features": [{"feature_id": "TP53", "log2fc": 1.25, "result": "up"}, {"feature_id": "CDKN1A", "log2fc": -1.2, "result": "down"}, {"feature_id": "GAPDH", "log2fc": 0.4, "result": "not_significant"}, {"feature_id": "MYC", "log2fc": 1.5, "result": "not_significant"}, {"feature_id": "ACTB", "log2fc": 2.2, "result": "excluded"}], "up_count": 1, "down_count": 1, "not_significant_count": 2, "excluded_count": 1}
