---
name: s0533
description: Analyze a molecular dataset summary (microarray, genomic sequence, or proteomics) into quality status, mean signal and detected fraction.
---

# Molecular Dataset Analysis (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no prose:
{"dataset_id": "...", "data_type": "...", "sample_count": 0, "quality_status": "...", "mean_signal": 0.0, "detected_fraction": 0.0}

## Steps

1. Copy dataset_id character for character from the input.
2. Set data_type to microarray, genomic_sequence, or proteomics using the cue words in the input.
3. Copy sample_count as an integer.
4. Compute detected_fraction = detected_features / total_features (a decimal, not a percent).
5. Compute mean_signal = signal_sum / detected_features.
6. quality_status is "pass" if qc_pass_rate >= 90, "warn" if 70 <= qc_pass_rate < 90, otherwise "fail". Note: 90 exactly is "pass" and is not "warn".
7. Remove thousands separators but keep every digit: 233,000 becomes 233000.

## Traps

- Do not wrap output in code fences.
- Do not output the percent sign; detected_fraction is a decimal.
- Keep dataset_id capitalization exactly, for example `DS-1203`.

## Examples

Input: Dataset DS-1203 is a microarray study with 24 samples, 40,000 total probes, 31,000 detected, signal sum 620,000, and a QC pass rate of 92%.
Output: {"dataset_id": "DS-1203", "data_type": "microarray", "sample_count": 24, "quality_status": "pass", "mean_signal": 20.0, "detected_fraction": 0.775}

Input: Proteomics set DS-8871, 8 samples, 5,000 peptides total, 1,200 detected, signal sum 9,600, QC pass rate 60%.
Output: {"dataset_id": "DS-8871", "data_type": "proteomics", "sample_count": 8, "quality_status": "fail", "mean_signal": 8.0, "detected_fraction": 0.24}
