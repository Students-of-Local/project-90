---
name: leg-dpia-trigger-screener
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Product feature spec JSON to GDPR Art. 35 DPIA mandatory-trigger report | `leg-dpia-trigger-screener` |
| Master agreement + schedule text to conflicting dual-definition JSON | `leg-duplicate-definition-lint` |
| Document production table with BegAttach/EndAttach to family split audit | `leg-ediscovery-family-integrity` |
| EDRM production load-file CSV to required metadata field & hash audit | `leg-edrm-metadata-overlay-qa` |
| Contract date clauses to execution, effective & billing chrono audit JSON | `leg-effective-term-chrono-lint` |
| Inadvertently produced Bates list + metadata to FRE 502(d) clawback log | `leg-fre502d-clawback-packet` |
| Employee disposable earnings + writ CSV to CCPA 25% / 30x-min-wage cap | `leg-garnishment-ccpa-25pct-cap` |
| Automated credit/hiring decision log to GDPR Art. 22 human-review audit | `leg-gdpr-art22-adms-appeal-log` |
| DPO role & org-chart reporting JSON to GDPR Art. 38(3)/(6) independence | `leg-gdpr-dpo-conflict-check` |
| GLBA Qualified Individual report draft to 16 CFR 314.4(i) checklist | `leg-glba-safeguards-board-rpt` |
| Dispute resolution clause text to law, venue, arbitration & fee JSON | `leg-governing-law-venue-card` |
| H-1B Public Access File CSV + ETA-9035 to prevailing-wage & 10d audit | `leg-h1b-paf-wage-posting-qa` |
| EHR disclosure log CSV to 45 CFR 164.528 6-year Accounting report | `leg-hipaa-accounting-disclose` |
| HIPAA security incident facts JSON to 4-factor risk assessment & 60d .ics | `leg-hipaa-breach-4factor-score` |
| Implementation contract holdback clause to milestone release & cent JSON | `leg-holdback-release-mapper` |
| Workplace monitoring & HR privacy notice to CPRA/GDPR employee elements | `leg-hr-employee-privacy-audit` |
| Employee Form I-9 audit CSV to Section 1/2 timing & List A/B/C audit | `leg-i9-timeliness-doclist-qa` |
| Contract text external URLs + link inventory to dead/unversioned JSON | `leg-incorporated-policy-urls` |
| Director & Officer indemnification agreements vs charter/bylaws to parity | `leg-indemnification-parity-qa` |
| Indemnification section text to trigger, notice, control & remedy JSON | `leg-indemnity-defense-matrix` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Dispute resolution clause text to law, venue, arbitration & fee JSON
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"leg-governing-law-venue-card","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Indemnification section text to trigger, notice, control & remedy JSON
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"leg-indemnity-defense-matrix","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Product feature spec JSON to GDPR Art. 35 DPIA mandatory-trigger report
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"leg-dpia-trigger-screener","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
