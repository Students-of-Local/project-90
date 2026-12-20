---
name: leg-oem-royalty-schedule
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| OEM white-label license text to branding, royalty % & min-commit JSON | `leg-oem-royalty-schedule` |
| Board consents, Bylaws & state annual reports to officer slate parity | `leg-officer-director-slate-qa` |
| Pre-money valuation + investment + target pool % to exact pool top-up | `leg-option-pool-shuffle-calc` |
| Multi-doc contract stack to precedence hierarchy & conflict-rule JSON | `leg-order-precedence-check` |
| UK/EU cases & statutes metadata to OSCOLA 4th Ed. citation list | `leg-oscola-uk-eu-cite-norm` |
| OSS clause text to banned copyleft licenses, SBOM cadence & cure JSON | `leg-oss-copyleft-warranty` |
| Patent effective filing date + prior-art CSV to AIA 102(a)/(b) screen | `leg-patent-aia102-cutoff-audit` |
| Patent claim set text to antecedent-basis & orphan-term audit JSON | `leg-patent-antecedent-lint` |
| Patent family tree + terminal disclaimers to common-ownership audit | `leg-patent-family-priority-td` |
| FTO target product specs + claim limitations to element-coverage matrix | `leg-patent-fto-claim-chart` |
| Redacted document manifest + redaction log CSV to reason-code parity | `leg-redaction-log-completeness` |
| Matched redline clause pairs to exact numeric/day/dollar delta table | `leg-redline-numeric-delta` |
| Section-level redline comments JSON to deduplicated negotiation tracker | `leg-redline-theme-consolidate` |
| Channel referral agreement text to commission %, attribution & tail JSON | `leg-referral-payout-rules` |
| Distributor & reseller agreement text to territory, discount & quota JSON | `leg-reseller-territory-audit` |
| SaaS Order Form PDF text to SKU, seat, escalation & TCV cent JSON | `leg-saas-order-form-acv` |
| Contracted overage pricing tier + API call logs to excess-usage fee JSON | `leg-saas-overage-rate-check` |
| Post-money & pre-money SAFE ledger + Series A inputs to share conversion | `leg-safe-cap-discount-convert` |
| Data-transfer role & flow matrix to EU 2021 SCC Module 1-4 & Annex audit | `leg-scc-2021-module-select` |
| eDiscovery search-term hit report (STR) strings to boolean syntax audit | `leg-search-term-syntax-lint` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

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
