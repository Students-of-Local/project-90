---
name: n94-health-adm-01
description: N94 Health Adm 01
---

# N94 Health Adm 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| FDA SEND nonclinical animal toxicology TS/DM/LB/MI domain schema check | `med-cdisc-send-nonclinical-ts-lint` | `domain, req_cols` |
| DSMB safety/enrollment table counts (screened = screen_fail + randomized) | `med-dsmb-enrollment-dropout-tie` | `screened, fail_rand` |
| Clinical trial database lock pre-check: uncoded AE/CM terms & query zero | `med-edc-sdtm-meddra-whodrug-sync` | `uncoded, open_qry` |
| Diagnostic validation 2x2 table (TP/FP/FN/TN) to Sens/Spec/PPV/NPV/OR | `med-epi-2x2-diag-metrics-wilson-ci` | `tp_fn, fp_tn` |
| eTMF Trial Master File DIA Reference Model index vs required artifact check | `med-etmf-dia-artifact-completeness` | `present, required` |
| EHR/warehouse RBAC role-permission matrix vs Minimum Necessary field policy | `med-hipaa-minimum-necessary-rbac` | `role, phi_fields` |
| De-identified multi-table cohort HMAC-SHA256 research-ID consistency check | `med-hipaa-pseudonym-hmac-consistency` | `tbl_a, tbl_b` |
| Clinical notes/JSON export vs HIPAA Safe Harbor 18-identifier redaction | `med-hipaa-safeharbor-18id-scan` | `ids_found, redacted` |
| Staging/dev HL7 & FHIR fixtures to real-PHI / non-synthetic identifier scan | `med-hipaa-test-to-prod-phi-scanner` | `env, real_mrn` |
| HL7 v2 MDM^T02/T04 document TXA metadata & Base64 OBX-5 MIME validator | `med-hl7v2-mdm-txa-base64-integrity` | `mime, b64_ok` |
| HL7 v2 MFN^M02/M05/M08 master-file MFI/MFE staff/location/charge sync | `med-hl7v2-mfm-mfn-masterfile-sync` | `msg_type, mfe_cnt` |
| Raw HL7 v2 MLLP TCP stream (0x0B..0x1C 0x0D) to verified message bundle | `med-hl7v2-mllp-frame-stream-split` | `frames, framed_ok` |
| HL7 v2 delimiter extraction & escape-sequence (\F\S\T\R\E\) codec | `med-hl7v2-msh-escape-roundtrip-codec` | `raw_txt, has_esc` |
| HL7 v2 NTE comment segments to parent PID/OBR/OBX/RXE index binder | `med-hl7v2-nte-parent-segment-bind` | `parent, nte_cnt` |
| EHR problem-list custom display text vs official CMS ICD-10-CM descriptor | `med-icd10-code-description-fuzzy-qa` | `code, match_pct` |
| Dual-coder ICD-10-CM/PCS chart audit batch to exact-match & Cohen kappa | `med-icd10-coder-agreement-kappa` | `agree, total` |
| Medicare claims diagnosis/time-window batch to CMS CCW 27-condition flags | `med-icd10cm-chronic-condition-ccw` | `dx_codes, win_yrs` |
| Patient ICD-10-CM claim history to deterministic Charlson/Elixhauser flags | `med-icd10cm-elixhauser-charlson-map` | `codes, age_grp` |
| Biobank donor consent-revocation feed vs stored freezer-box tube manifest | `med-lab-biobank-consent-withdrawal` | `revoked, stored` |
| USP <61> microbial enumeration membrane-filtration counts to CFU/g or mL | `med-lab-bioburden-membrane-cfu-calc` | `colonies, vol_ml` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings preserving `|` verbatim, with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
