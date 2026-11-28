---
name: fhir-r4-patient-observation
description: "Extract synthetic clinical intake into HL7 FHIR R4 Patient + vital-signs Observation"
---

# fhir-r4-patient-observation

- **Standard:** HL7 FHIR R4 (4.0.1) Patient & Observation Vital Signs Profile (HL7 FHIR R4 4.0.1) — https://hl7.org/fhir/R4/vitalsigns.html
- **Certification variant:** `messy`
- **Checker:** `families/fhir-r4-patient-observation/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `intake_note`
- `recorded_at`

## Model Role

Extracting patient names, narrative DOBs, spoken numbers, and vital-sign units from free-form clinical intake prose before deterministic FHIR R4 schema validation.

## Scope

Extract synthetic patient demographics and single vital-sign measurement from messy clinical intake prose or CSV into HL7 FHIR R4 (4.0.1) Patient and Observation JSON conforming to the R4 Vital Signs profile (LOINC + UCUM). Synthetic non-PHI data only.
