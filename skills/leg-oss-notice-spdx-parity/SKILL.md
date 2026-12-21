---
name: leg-oss-notice-spdx-parity
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Release SBOM JSON vs shipped THIRD-PARTY-NOTICES.txt to attribution QA | `leg-oss-notice-spdx-parity` |
| Auth service config JSON to NIST SP 800-63B compliance diff | `leg-password-policy-nist80063b` |
| Unpublished invention disclosure files + CASB prompt logs to public-bar QA | `leg-patent-draft-ai-leak-guard` |
| Ex-US patent filing queue + inventor citizenship/tech ECCN to FFL gate | `leg-patent-ffl-export-clear` |
| Departing R&D inventor roster + pending patent queue to assignment lock | `leg-patent-inventor-depart-qa` |
| Pre-filing sensitive patent/defense IP vault ACLs to ITAR/EAR isolation | `leg-patent-it-airgap-vault-qa` |
| Metered SDK/API licensee billing telemetry vs signed audit logs to tamper | `leg-patent-license-audit-logs` |
| Defensive publication / timestamped disclosure log to RFC 3161 verify | `leg-patent-ts-hmac-ledger-qa` |
| Checkout HTML/CSP + payment-page script inventory to PCI 6.4.3 / 11.6.1 | `leg-pci-643-script-integrity` |
| Payment processor PCI AoC + contract matrix to version & req coverage JSON | `leg-pci-aoc-responsibility-map` |
| eDiscovery corpus email domains + counsel list to auto-priv screen QA | `leg-privileged-domain-allowlist` |
| GCP/Azure/AWS service-account JSON to static-key & ownerless acct audit | `leg-privileged-service-acct-key` |
| Litigation protective-order purge certs + vendor deletion logs to parity | `leg-protective-order-purge-qa` |
| Threat-actor wallet/strain intelligence + OFAC list to ransom sanction | `leg-ransomware-ofac-sanction-qa` |
| Processor RoPA ledger JSON to GDPR Article 30(2) completeness audit | `leg-ropa-art30-processor-lint` |
| CycloneDX SBOM + OpenVEX JSON to active exploitable CVE priority queue | `leg-sbom-vex-exploit-status` |
| Law-enforcement 18 USC 2703(f) preservation log to 90d expiry & purge | `leg-sca-subpoena-90d-preserve` |
| Unredacted sealed brief vs public redacted text to secret-token leak QA | `leg-sealed-vs-public-leak-diff` |
| Cyber materiality determination timestamp + market calendar to 4-day 8-K | `leg-sec-8k-item105-clock` |
| PCAOB AS 1215 audit workpaper freeze log to 45-day documentation lock | `leg-sec-audit-workpaper-lock` |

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
