---
name: n90-health-adm-01
description: Route healthcare claims, COB, DME & coding memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Health Adm 01

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CMS-1500 structured JSON to X12 837P loop/segment crosswalk verifier | `med-cms1500-to-x12-837p-map` |
| Multi-policy patient coverage table to deterministic COB primary-payer rank | `med-cob-primary-order-resolver` |
| Primary ERA + secondary benefit contract to COB payout & writeoff math | `med-cob-secondary-calc-modes` |
| Active Medicare beneficiary intake questionnaire to MSP conflict detector | `med-cob-commercial-govt-msp-audit` |
| Mid-year employer plan switch prior-deductible carryover credit calc | `med-cob-commercial-deductible-credit` |
| Sequential allowed claims vs embedded/aggregate family deductible waterfall | `med-deductible-oop-waterfall` |
| Benefit schedule + CPT/ICD-10 preventive flags to cost-share assignment | `med-copay-vs-preventive-rule-eval` |
| DME capped-rental claim history to month 1-13 rate & purchase conversion | `med-dme-capped-rental-tracker` |
| CPAP E0601 90-day adherence telemetry (>=4h/night 70% of 30d) billing gate | `med-cpap-e0601-90day-compliance` |
| Hospital DNFB (Discharged Not Final Billed) queue aging & hold-reason rollup | `med-dnfb-hold-aging-classifier` |
| FQHC G0466-G0470 qualifying visit + Medicaid PPS wraparound payment tie | `med-fqhc-rhc-pps-wrap-reconcile` |
| CMS Multiple Procedure Payment Reduction (MPPR) on contiguous imaging CT/MR | `med-diagnostic-imaging-mppr-calc` |
| Co-surgeon modifier 62 paired claims across two different-specialty NPIs | `med-co-surgeon-modifier-62-pair` |
| Follow-up E/M claims vs index surgery 0/10/90-day global period detector | `med-global-surgical-window-audit` |
| Dental ADA J400 claim CDT D-codes, tooth/surface/quadrant & freq check | `med-dental-cdt-j400-claim-audit` |
| Dental preventive/basic/major coinsurance tiers & annual-maximum tracker | `med-dental-cob-annual-max-calc` |
| Quarterly Medicare credit-balance accounts to CMS-838 report table tie | `med-cms838-credit-balance-report` |
| Hospital cost-report CMS-2552-10 Worksheet S-3 patient days & FTE tieout | `med-cms2552-s3-patient-days-tie` |
| ICD-10-CM secondary diagnosis list to CMS MCC / CC / Non-CC status table | `med-icd10cm-msdrg-mcc-cc-tagger` |
| Inpatient ICD-10-PCS codes to AHRQ PRCCSR procedure-domain rollup CSV | `med-icd10pcs-ccsr-procedure-map` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
