---
name: n94-mixed-02
description: N94 Mixed 02
---

# N94 Mixed 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Clinical trial stratified permuted-block randomization list balance check | `med-trial-block-randomization-audit` | `arm_a, arm_b` |
| 21 CFR Part 11 EDC CRF audit-trail CSV to pre-lock change & reason check | `med-trial-edc-audit-trail-review` | `changes, missing_rsn` |
| Site regulatory binder Form FDA 1572 investigators vs medical license/CV | `med-trial-fda-1572-cv-expiry-audit` | `inv_cnt, expired` |
| Clinical trial IWRS/RTSM investigational drug kit expiry & site resupply | `med-trial-iwrs-kit-inventory-resupply` | `on_site, min_par` |
| Clinical trial central vs local lab numeric results to CTCAE/ULN ratio | `med-trial-lab-normal-range-shift` | `val_num, uln` |
| Clinical trial returned-bottle pill count log to subject % adherence math | `med-trial-pill-count-adherence-pct` | `taken, expected` |
| Clinical trial protocol-deviation CSV to major/minor & IRB RNI SLA check | `med-trial-protocol-deviation-log` | `severity, days_open` |
| Clinical trial SAE intake timestamps to 24h sponsor & 7/15d FDA IND clock | `med-trial-sae-24h-15day-clock-sla` | `hrs_elap, is_fatal` |
| U-shaped manufacturing cell element times to 1..N operator staffing flex table | `mfg-u-cell-staffing-flex-table` | `work_sec, takt_sec` |
| Precision wash-line conductivity, temp & surfactant CSV to bath-change log | `mfg-ultrasonic-wash-bath-audit` | `cond_us, max_us` |
| Rotating machine RMS velocity mm/s CSV to ISO 10816/20816 zone alarm audit | `mfg-vibration-iso20816-alarm` | `rms_x10, zone_lim` |
| Value Stream Map process-box & inventory CSV to total lead-time & PCE % JSON | `mfg-vsm-leadtime-pce-rollup` | `va_sec, lt_sec` |
| Part cut perimeter, alloy machinability & Q1..Q5 edge to waterjet cost JSON | `mfg-waterjet-garnet-qtier-cost` | `perim_in, qtier` |
| Welder production weld-log CSV to AWS D1.1 / ASME IX 6-month continuity QA | `mfg-welder-6mo-continuity-log` | `days_since, welds` |
| X-ray BGA ball-grid void-area CSV to IPC-A-610 <=25%/30% pass/fail log | `mfg-xray-bga-void-pct-audit` | `void_pct, class_no` |
| Read blueprints, schematics, diagrams, or technical orders to determine methods and sequences of assembly | `onet-10893-read-blueprints-schematics-diagrams-technical` | `doc_type, steps` |
| Draft detail drawing or sketch for drafting room completion or to request parts fabrication by machine | `onet-1475-draft-detail-drawing-sketch-drafting` | `part_id, scale` |
| Evaluate tool drawing designs by measuring drawing dimensions and comparing with original specifications | `onet-1483-evaluate-tool-drawing-designs-measuring` | `meas_mm, spec_mm` |
| Identify and document stones' clarity characteristics, using plot diagrams | `onet-15096-identify-document-stones-clarity-characteristics` | `grade, inclusions` |
| Active keycard badge CSV vs HR offboarding CSV to unrevoked badge alert | `ops-mailroom-badge-access-audit` | `active, offboard` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
