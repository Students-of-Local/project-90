---
name: s0533
description: Summarize a raw molecular dataset's composition and quality as a fixed JSON object.
---

# Molecular Dataset Analysis Summary (Project 90, <= 3B Tier)

## Output Format

Return ONE JSON object with exactly these keys, in this order, no markdown fences, no prose:

{"dataset_type": "...", "sample_count": N, "feature_count": N, "group_sizes": [{"group": "...", "n": N}], "mean_quality_score": X, "quality_status": "..."}

## Steps

1. Identify dataset_type: "microarray", "genomic_sequence", or "proteomics".
2. Copy sample_count and feature_count as integers.
3. For each group, output {"group": ..., "n": ...} with the group's sample count.
4. Compute mean_quality_score as the arithmetic mean of the per-sample quality scores, rounded to 4 decimals.
5. quality_status is "pass" if mean_quality_score >= the stated quality threshold, otherwise "fail".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not add keys beyond the six listed.
- Do not output percentages; quality scores are plain numbers.

## Examples

### Example 1
Input: microarray, 4 samples, 1000 features, case n=2 control n=2, quality scores 0.9 0.8 0.9 0.8, threshold 0.8.
Output:
{"dataset_type": "microarray", "sample_count": 4, "feature_count": 1000, "group_sizes": [{"group": "case", "n": 2}, {"group": "control", "n": 2}], "mean_quality_score": 0.85, "quality_status": "pass"}
