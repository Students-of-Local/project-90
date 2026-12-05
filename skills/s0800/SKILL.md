---
name: s0800
description: Read a neurodiagnostic study packet (EEG or nerve conduction) and produce the JSON record for submitting the results summary to the physician.
---

# Neurodiagnostic Report Submission (Project 90, <= 3B Tier)

You get a study packet: header, physician directory line, a results table with
reference limits, and a technologist log. You summarize the results and decide
how the report goes to the physician. Ignore everything else in the packet
(impedances, montage, history, billing, notes that are not results or log events).

## Output Format

Reply with ONE JSON object. No ``` fences, no prose before or after.

{"accession_no":"","patient_id":"","ordering_physician":"","reading_physician":"","send_to":"","measurements":[{"site":"","grade":""}],"events":[{"clock_time":"","reportable":""}],"abnormal_count":0,"reportable_event_count":0,"study_quality":"","overall_impression":"","priority":"","submit_via":"","report_due":""}

## Steps

1. Copy accession_no, patient_id, ordering_physician, reading_physician character
   for character (keep capitals, dots, dashes), e.g. `Dr. Helena Marsh`.
   Physician names have no practice name after them.
2. send_to: study is EEG -> `reading_physician`. Study is NCS -> `ordering_physician`.
3. measurements: one entry per result row, same order as the table, none skipped.
   site = the nerve/site label copied exactly (`Left Median motor`). Repeated
   sites stay repeated, one entry per row.
   Grade each row:
   - Latency rows (Distal Lat, F-wave): reference is an UPPER limit.
     Gap = value - limit. Gap 0 or less -> `normal`.
   - All other rows (Amp, CV, posterior dominant rhythm/PDR/alpha Hz): reference is a
     LOWER limit. Gap = limit - value. Gap 0 or less -> `normal`.
   - A value exactly equal to the limit is `normal`.
   - If gap > 0: ratio = gap / limit.
     ratio <= 0.20 -> `mild` (that includes exactly 20 percent beyond the limit)
     ratio <= 0.50 -> `moderate`
     ratio > 0.50 -> `severe`
   - If the sheet prints a range like 3.0-4.4, use the upper end for latencies
     and the lower end for the others.
4. events: one entry per technologist log line with a clock time, same order.
   clock_time copied as written (`09:40`). reportable:
   - `yes` for: seizure (electrographic/clinical seizure), epileptiform activity
     (spikes, spike-wave, sharp waves, epileptiform discharges), slowing
     (focal/diffuse/theta/delta slowing).
   - `no` for: artifact (movement, muscle, electrode pop) and normal variants
     (sleep spindles, drowsiness, photic driving, vertex waves).
5. abnormal_count = number of measurements whose grade is not `normal`.
   reportable_event_count = number of events with reportable `yes`.
6. study_quality: 3 or more artifact log lines -> `limited`, otherwise `adequate`.
7. overall_impression:
   - `critical` if any log line is a seizure;
   - else `abnormal` if abnormal_count > 0 or reportable_event_count > 0;
   - else `normal`.
8. priority: overall `critical` -> `stat`. Else overall `abnormal` OR the order is
   marked urgent -> `expedited`. Otherwise `routine`.
9. submit_via: overall `critical` -> `phone_and_ehr`. Otherwise the delivery method
   the directory lists for the receiving physician: `fax`, `ehr_inbox` or `secure_email`
   ("EHR inbox" -> `ehr_inbox`, "secure email" -> `secure_email`).
10. report_due = study date plus days: `stat` 0, `expedited` 1, `routine` 3.
    Calendar days. Write YYYY-MM-DD, carry over month ends (2026-01-30 + 3 = 2026-02-02).
11. Check: counts match the lists; arrays have as many entries as the packet has rows.

## Traps (Do Not Do These)

- `mild` means 20 percent or less beyond the limit, not "slightly odd".
- Equal to the limit is `normal`, never abnormal.
- Higher amplitude/velocity is not abnormal; only values BELOW the lower limit are.
- Artifact lines are not reportable.
- Do not drop, merge or reorder rows. Do not invent rows or fields.
- Do not copy the unit, the sign (<=, >=) or a label word into a string.
- An urgent order alone does not make the impression abnormal; it only makes the
  priority `expedited`.

## Example 1 (NCS)

Input:
NEURODIAGNOSTIC LAB - STUDY PACKET
Accession: ND-40417   Patient ID: P-20931   Study date: 2026-03-13
Study: NCS (nerve conduction study), left median / right ulnar
Ordering: Dr. Helena Marsh, Harbor Neurology Group - order flag: urgent
Reading: Dr. Tomas Reyes
Directory: Dr. Marsh - prefers secure email
Nerve | Parameter | Result | Reference
Left Median motor | Distal Lat (ms) | 4.9 | <= 4.4
Left Median motor | Amp (mV) | 5.8 | >= 4.0
Left Median motor | CV (m/s) | 41 | >= 49
Right Ulnar motor | Distal Lat (ms) | 3.1 | <= 3.3
Tech log: 09:40 mild movement artifact, trace repeated

Work: 4.9 > 4.4, gap 0.5, ratio 0.114 -> mild. 5.8 >= 4.0 -> normal.
41 < 49, gap 8, ratio 0.163 -> mild. 3.1 <= 3.3 -> normal.
NCS -> ordering physician. Overall abnormal, order urgent -> expedited, due +1 day.

Output:
{"accession_no":"ND-40417","patient_id":"P-20931","ordering_physician":"Dr. Helena Marsh","reading_physician":"Dr. Tomas Reyes","send_to":"ordering_physician","measurements":[{"site":"Left Median motor","grade":"mild"},{"site":"Left Median motor","grade":"normal"},{"site":"Left Median motor","grade":"mild"},{"site":"Right Ulnar motor","grade":"normal"}],"events":[{"clock_time":"09:40","reportable":"no"}],"abnormal_count":2,"reportable_event_count":0,"study_quality":"adequate","overall_impression":"abnormal","priority":"expedited","submit_via":"secure_email","report_due":"2026-03-14"}

## Example 2 (EEG with a seizure)

Input:
Accession EG-2207 | Patient ID P-88412 | Recorded 2026-01-30
Study: routine EEG (electroencephalogram), 22 min, order: routine
Ordering: Dr. Priya Nand   Reading: Dr. Wen Okafor, Lakeside Neurophysiology
Directory: Dr. Okafor - fax
Posterior alpha | PDR 9.5 Hz | normal >= 8.0
Log: 14:05 sleep spindles; 14:12 electrographic seizure, right temporal, 40 s

Work: 9.5 >= 8.0 -> normal. Sleep spindles -> no. Seizure -> yes -> critical.
EEG -> reading physician. critical -> stat, phone_and_ehr, due same day.

Output:
{"accession_no":"EG-2207","patient_id":"P-88412","ordering_physician":"Dr. Priya Nand","reading_physician":"Dr. Wen Okafor","send_to":"reading_physician","measurements":[{"site":"Posterior alpha","grade":"normal"}],"events":[{"clock_time":"14:05","reportable":"no"},{"clock_time":"14:12","reportable":"yes"}],"abnormal_count":0,"reportable_event_count":1,"study_quality":"adequate","overall_impression":"critical","priority":"stat","submit_via":"phone_and_ehr","report_due":"2026-01-30"}
