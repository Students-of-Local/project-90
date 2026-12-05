---
name: s0800
description: Turn a neurodiagnostic study worksheet into a JSON report summary for the referring physician (status of each result, abnormal count, overall result, delivery route).
---

# Neurodiagnostic Report Summary (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words.

{"report_type": "...", "patient_id": "...", "physician": "...", "delivery": "...", "findings": [{"parameter": "...", "status": "..."}], "abnormal_count": 0, "overall": "..."}

## Steps

1. report_type, from the study named on the worksheet:
   - EEG / electroencephalogram -> eeg
   - nerve conduction / NCS / EMG -> nerve_conduction
   - evoked potential / SSEP / BAEP / VEP -> evoked_potential
   - polysomnography / PSG / sleep study -> sleep_study
2. patient_id and physician: copy character for character (same capital letters, hyphen, title such as `Dr.`). Do not add the label words.
3. findings: one entry per result line, in the same order as the worksheet. Never skip or reorder lines. Ignore lines that are not results (technician notes, montage, medications, comments).
   - parameter: copy the name exactly, including the unit in parentheses. Do not copy the value or range.
   - status, compare the measured value with the reference range low-high:
     - value smaller than low -> below_range
     - value bigger than high -> above_range
     - otherwise -> within_range. A value EQUAL to low or EQUAL to high is within_range.
   - Compare as numbers (4.50 equals 4.5; -2 is smaller than -1). Ranges may be written `3.0-4.5`, `3.0 to 4.5` or `ref 3.0 - 4.5`.
4. abnormal_count: count findings whose status is NOT within_range. Write a whole number.
5. delivery:
   - If the worksheet says a critical finding is present (`Critical finding: yes`) -> phone (physician is called, report follows).
   - Otherwise use the preference: `Send report by: fax` -> fax; portal / EHR inbox -> portal.
6. overall:
   - abnormal if abnormal_count is above 0 OR a critical finding is present.
   - normal otherwise. (A critical finding with all values in range is still abnormal.)
7. Check: the number of findings equals the number of result lines; abnormal_count matches the statuses.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences or add commentary.
- Do not put numbers or ranges in the findings entries; only parameter and status.
- Do not write `within` for a value on the limit unless it equals the limit; equal to a limit IS within_range.
- Do not change the physician or patient text (`Dr. Okafor Reyes` stays `Dr. Okafor Reyes`).
- Do not use phone unless a critical finding is present.

## Example

Input:
NEURODIAGNOSTIC STUDY WORKSHEET - Harbor Neurology Lab
Patient ID: P-20418
Study: Nerve conduction study (NCS/EMG), right arm
Referring physician: Dr. Alvarez
Send report by: fax
Critical finding: no
Tech note: patient cold, limb warmed
Results (value | reference range)
Median motor distal latency (ms) | 4.9 | 3.0-4.5
Median motor amplitude (mV) | 6.2 | 4.0-15.0
Ulnar F-wave latency (ms) | 32.0 | 24.0-32.0

Output:
{"report_type": "nerve_conduction", "patient_id": "P-20418", "physician": "Dr. Alvarez", "delivery": "fax", "findings": [{"parameter": "Median motor distal latency (ms)", "status": "above_range"}, {"parameter": "Median motor amplitude (mV)", "status": "within_range"}, {"parameter": "Ulnar F-wave latency (ms)", "status": "within_range"}], "abnormal_count": 1, "overall": "abnormal"}

Second example (critical finding):
Input lines: Patient ID: P-77310 / EEG, routine 20 min / Referring physician: Dr. Okafor Reyes / Send report by: portal / Critical finding: yes / Posterior dominant rhythm (Hz) | 7.5 | 8.0-12.0 / Beta activity (uV) | 18.0 | 5.0-25.0
Output:
{"report_type": "eeg", "patient_id": "P-77310", "physician": "Dr. Okafor Reyes", "delivery": "phone", "findings": [{"parameter": "Posterior dominant rhythm (Hz)", "status": "below_range"}, {"parameter": "Beta activity (uV)", "status": "within_range"}], "abnormal_count": 1, "overall": "abnormal"}
