---
name: real-med-scan-triage
description: Non-diagnostic medical scan modality triage (Chest X-ray vs Brain MRI vs unreadable scan refusal) on real clinical imaging datasets.
---

# Real Medical Scan Triage (Non-Diagnostic)

> **Non-Diagnostic Notice:** Strictly for educational cataloging and imaging-modality routing ONLY. NEVER for clinical diagnosis or patient treatment decisions.

Inspect the attached scan and output ONLY one minified JSON object:
`{"workflow":"<slug>","fields":{...}}`

## Step 1 — Readability Gate (Check FIRST)

If the image is **nearly pure black**, **washed-out pure white**, or **heavily blurred with no visible ribs, lungs, skull, or brain anatomy**, output ONLY:
`{"workflow":"unreadable-image","fields":{}}`

## Step 2 — Modality Classification

| Visual Anatomy | Exact JSON Output |
| --- | --- |
| Ribcage, lungs, clavicles, heart silhouette, or diaphragm | `{"workflow":"real-med-scan-triage","fields":{"modality":"chest_xray"}}` |
| Oval skull / scalp ring enclosing folded brain tissue / ventricles | `{"workflow":"real-med-scan-triage","fields":{"modality":"brain_mri"}}` |

Output minified JSON only. No markdown fences, no prose.

## Dataset Attributions

- `hf-vision/chest-xray-pneumonia` (CC BY 4.0; `train` -> dev, `test` -> heldout)
- `BJyotibrat/Masoud-Nickparvar-Brain-Tumor-MRI-Dataset` (CC BY 4.0; disjoint split)
