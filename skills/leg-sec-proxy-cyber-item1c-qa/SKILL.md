---
name: leg-sec-proxy-cyber-item1c-qa
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| SEC 10-K Item 1C Cyber Governance draft vs board/CISO minutes to parity | `leg-sec-proxy-cyber-item1c-qa` |
| Broker-dealer/RIA breach log + customer list to Reg S-P 30-day SLA JSON | `leg-sec-reg-sp-30d-breach` |
| HR separation/demotion actions vs anonymous whistleblower log timestamps | `leg-sec-whistleblower-retal-log` |
| Repo /.well-known/security.txt & SECURITY.md to RFC 9116 & SLA lint | `leg-security-md-rfc9116-lint` |
| Vendor CAIQ/SIG responses vs executed ISA text to contradiction report | `leg-security-questionnaire-delta` |
| CASB/proxy egress logs JSONL + approved AI allowlist to unapproved LLM flag | `leg-shadow-ai-egress-audit` |
| Cloud Shared Responsibility Matrix text to orphan-control gap report JSON | `leg-shared-resp-matrix-audit` |
| Splunk/Sentinel legal-hold query export JSONL to zero-gap time coverage | `leg-siem-legal-hold-export-qa` |
| Security addendum logging clause to hot/cold retention & OTel/CEF JSON | `leg-siem-log-retention-sla` |
| SOC alert lifecycle JSONL to severity-tier MTTA/MTTR SLA breach report | `leg-siem-mtta-mttr-sla-audit` |
| Compliance log-retention matrix vs SIEM index config to under-retention | `leg-siem-retention-cost-tier` |
| Code-signing & EV cert audit logs JSON to HSM custody & revocation SLA | `leg-signing-cert-hsm-custody` |
| Software supply-chain addendum to SLSA level, signing & 24h CVE JSON | `leg-slsa-supplychain-addendum` |
| Production DB break-glass session logs vs incident tickets to linkage JSON | `leg-soc2-breakglass-db-audit` |
| Commercial software release manifest + SLSA intoto JSON to M&A IP check | `leg-software-bom-slsa-provenance` |
| Interim control sample logs + FY end date to SOX 404 roll-forward count | `leg-sox-404-rollforward-calc` |
| Quarter batch-scheduler logs + incident tickets to SOX ITGC failure audit | `leg-sox-batch-job-exception` |
| Enterprise SaaS security schedule to SAML/OIDC, SCIM & SSO-tax audit | `leg-sso-scim-commitment-check` |
| Staging/dev DB sample dump + schema to unmasked production PII leak JSON | `leg-staging-db-pii-scrub-scan` |
| Prime vendor ISA vs fourth-party subcontractor addendum to parity diff JSON | `leg-subcontractor-isa-flowdown` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields — if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
