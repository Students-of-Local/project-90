---
name: s0800
description: Summarize a neurodiagnostic test record into a physician-facing report with status and abnormal count.
---

# Neurodiagnostic Results Report (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, no fences, no extra text:
{"patient_id": "...", "test_type": "...", "summary_status": "...", "abnormal_findings_count": N, "report_text": "..."}

## Steps

1. Copy patient_id exactly as written, including capitalization (e.g. `PT-40213`).
2. Identify test_type from the record: EEG, EMG/NCS, EP, or polysomnography.
3. Count abnormal findings: the number of measured values flagged outside the reference range.
4. summary_status: `normal` if abnormal count is 0; `abnormal` if abnormal count is 1 or more and the record gives a clear finding; `inconclusive` if the record states the study is incomplete or unreadable.
5. report_text: copy the technologist observation line verbatim.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of patient_id or report_text.
- When removing thousands separators, keep every digit.
- `normal` means abnormal count is exactly 0, not merely "looks fine".

## Examples

### Example 1
Input: Patient PT-40213, EEG study. 12 values measured, 0 outside range. Tech note: Background within normal limits; no epileptiform discharges.
Output: {"patient_id": "PT-40213", "test_type": "EEG", "summary_status": "normal", "abnormal_findings_count": 0, "report_text": "Background within normal limits; no epileptiform discharges."}

### Example 2
Input: Patient PT-77105, EMG/NCS. 10 values measured, 3 outside range. Tech note: Reduced left median sensory amplitude; findings consistent with carpal tunnel.
Output: {"patient_id": "PT-77105", "test_type": "EMG/NCS", "summary_status": "abnormal", "abnormal_findings_count": 3, "report_text": "Reduced left median sensory amplitude; findings consistent with carpal tunnel."}
