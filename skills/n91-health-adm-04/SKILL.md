---
name: n91-health-adm-04
description: Route EHR, HIPAA, EMPI, DEA, and FDA recall memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Health Adm 04 (EHR, HIPAA, EMPI, DEA & Recalls)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Continuous glucose monitor (CGM) timestamp CSV to gap & TIR % stats | `med-cgm-wearable-csv-time-in-range` | `readings` |
| SMART Scheduling Links ($bulk-publish) manifest & NDJSON slot validator | `med-smart-scheduling-links-feed` | `slot_types, open_slots` |
| Clinic pre-registration intake CSV to FHIR Patient+Coverage Bundle JSON | `med-patient-intake-csv-to-fhir` | `fields_seen` |
| Synthetic EHR CSV cohort (patients/encounters/claims) FK & date check | `med-synthea-synthetic-cohort-audit` | `patient_ids, enc_pids` |
| Legacy-to-target EHR migration MRN mapping table & orphan-record audit | `med-ehr-migration-mrn-crosswalk` | `legacy_mrns, mapped_mrns` |
| Exported cohort CSV uniqueness risk on (ZIP, DOB, Sex) & prosecutor risk | `med-hipaa-linkage-reid-risk-calc` | `group_sizes` |
| Patient demographic pairs to deterministic EMPI Fellegi-Sunter match score | `med-empi-fellegi-sunter-match-score` | `name_match, dob_match, zip_match` |
| EMPI candidate duplicate-MRN pairs to twin/household false-merge guard | `med-empi-twin-false-merge-guard` | `same_dob, same_first` |
| SUD 42 CFR Part 2 record export consent-window & prohibition notice check | `med-42cfr-part2-consent-redisclosure` | `consent_days, has_notice` |
| De-identified C-CDA XML <text> narrative & header recordTarget PHI check | `med-ccda-deid-narrative-scrub-lint` | `phi_hits, header_ok` |
| ONC g(10) FHIR API client registration vs requested SMART scopes audit | `med-ehr-api-oauth-scope-audit` | `allowed_sc, req_sc` |
| IHE ATNA RFC 5424 syslog AuditMessage XML schema & event-ID lint | `med-atna-syslog-rfc5424-xml-audit` | `event_ids, has_rfc5424` |
| Patient Right-of-Access encrypted media export SHA-256 & password manifest | `med-ehr-usb-media-export-manifest` | `encrypted, has_sha` |
| Research data-request schema vs HIPAA Safe Harbor column-action manifest | `med-deid-csv-column-policy-enforcer` | `cols_req, blocked_phi` |
| Hospital Business Associate (BA) vendor roster vs BAA execution & SOC2 | `med-hipaa-baa-vendor-inventory-audit` | `vendors, baa_signed` |
| Hospital inpatient discharges CSV to CMS HCAHPS eligible sampling frame | `med-hcahps-survey-sample-exclusions` | `age, los_days` |
| ED arrival-to-triage, bed-request-to-inpatient-admit boarding & LWBS rate | `med-ed-lwbs-boarding-time-metrics` | `lwbs_cnt, arrivals` |
| DEA Schedule II-V perpetual inventory log (open + recv - disp - waste) | `med-dea-perpetual-inventory-tieout` | `open_q, recv_q, disp_q, waste_q` |
| DEA Form 41 controlled-substance destruction & waste witness balance log | `med-dea-form41-wastage-witness-log` | `qty_mg, witnesses` |
| FDA drug enforcement-report recall NDC + lot list vs pharmacy inventory | `med-fda-drug-recall-lot-stock-match` | `recalled_lots, stock_lots` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
