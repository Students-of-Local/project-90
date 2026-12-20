---
name: cx-dup-charge-refund-detect
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Customer billing ticket + gateway charge log to accidental double-charge verify | `cx-dup-charge-refund-detect` |
| Helpdesk inbound/outbound brand email domain config to SPF/DKIM/forwarding QA | `cx-email-reply-alias-spf-audit` |
| Customer account export request log to SHA-256 digest & 7-day signed URL QA | `cx-export-backup-expiry-check` |
| Resolved ticket log + customer follow-up contacts to strict 7-day FCR accuracy | `cx-fcr-7day-reopen-audit` |
| Field technician dispatch ticket JSON to serial, parts, site access & window QA | `cx-field-dispatch-packet-qa` |
| Diagnostic device support bundle logs to firmware SemVer & min-version check | `cx-firmware-log-version-extract` |
| US/EU/APAC shift-end open Sev1/Sev2 tickets to structured follow-the-sun handoff | `cx-follow-sun-shift-handoff` |
| Healthcare tenant ticket attachment check + CRM BAA flag to PHI quarantine gate | `cx-hipaa-baa-phi-gate-check` |
| Regional support hub SLA holiday JSON across US/UK/DE/JP/AU to missing-date QA | `cx-hub-holiday-calendar-audit` |
| Status-page banner, customer outage email & ticket macro to 3-way fact parity | `cx-incident-comms-fact-sync` |
| Sanctions screening hold queue (DOB/country/name) to false-positive clearance | `cx-ofac-sanctions-hit-triage` |
| Workspace setup telemetry JSON to personalized Day-3 onboarding nudge email | `cx-onboarding-step-email-fill` |
| Tier-3 engineering escalation roster + PTO dates to conflict-free rotation .ics | `cx-oncall-rotation-fair-check` |
| Parent-subsidiary org tree JSON to inherited Enterprise support SLA entitlement | `cx-org-hierarchy-sla-rollup` |
| API gateway 5xx error logs during outage window to impacted tenant SLA ledger | `cx-outage-impacted-tenant-list` |
| Live incoming ticket stream + rolling 15-min baseline to incident spike cluster | `cx-outage-ticket-spike-group` |
| Workspace admin ownership-transfer ticket + domain/billing proof to sign-off gate | `cx-owner-transfer-auth-check` |
| Ticket status-transition audit log to active-agent vs pending-customer hold time | `cx-pause-clock-resolution-calc` |
| Helpdesk ticket comments & log attachments to Luhn-verified credit-card scrubber | `cx-pci-pan-ticket-redactor` |
| User-reported phishing email headers (Authentication-Results) to spoof verdict | `cx-phish-brand-header-triage` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even unusual or double-underscore keys like `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- __flag__: 1
- max_units: 16
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"__flag__":1,"max_units":16,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
