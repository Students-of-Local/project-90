---
name: s0533
description: Summarize quality-filtered counts and mean signal of a molecular dataset description.
---

# Molecular Dataset Quality Summary (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with exactly these keys, no fences, no prose:
{"dataset_type": ..., "samples_retained": ..., "features_retained": ..., "mean_signal": ...}

## Steps

1. Identify the platform: microarray, genomic_sequence, or proteomics.
2. samples_retained = samples_total minus samples_failed_qc.
3. features_retained = features_total minus features_low_signal.
4. mean_signal = signal_values_sum divided by features_retained, as a plain decimal.
5. Check the JSON keys match the skeleton exactly.

## Traps (Do Not Do These)

- Do not wrap output in code fences.
- Do not add keys.
- Do not report percentages.

## Examples

### Example 1
Input: 40 samples, 4 failed QC, 1000 features, 100 low signal, signal sum 9000, microarray.
Output: {"dataset_type": "microarray", "samples_retained": 36, "features_retained": 900, "mean_signal": 10.0}
