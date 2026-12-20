---
name: leg-subpoena-cloud-tenant-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Microsoft 365 / Google Workspace eDiscovery export manifest to scope parity | `leg-subpoena-cloud-tenant-audit` |
| Old vs updated subprocessor JSON + notice date to objection-window table | `leg-subprocessor-list-diff` |
| Global bank portal signer matrix vs board banking-resolution consents | `leg-subsidiary-bank-sig-rbac` |
| Vendor support addendum text to customer-tenant PAM & consent-gate JSON | `leg-support-access-pam-check` |
| IAB TCF v2.2 TCString / GPP string batch to purpose-bit & vendor audit | `leg-tcf-gpp-string-decode` |
| Telemetry/APM vendor contract text to PII scrubbing & sampling guarantee | `leg-telemetry-pii-scrub-clause` |
| Terraform state/plan JSON to plaintext credential & unencrypted RDS flags | `leg-terraform-state-secret-lint` |
| Certificate Transparency (CT) log JSON vs authorized CA list to rogue cert | `leg-tls-cert-ct-log-monitor` |
| Hardware/ODM vendor BOM & CAD portal ACLs to executed mutual-NDA gate | `leg-trade-secret-vendor-nda-map` |
| App Store / Play Store scraped listing JSON vs official bundle IDs diff | `leg-trademark-appstore-clone` |
| Registered trademark portfolio + official social handles JSON to hijack QA | `leg-trademark-social-handle-qa` |
| VASP crypto transfer batch JSON to FATF Travel Rule field audit | `leg-travel-rule-payload-lint` |
| Third-party breach advisory IOCs + DNS/IdP logs to exposure triage JSON | `leg-vendor-breach-ioc-sweep` |
| Vendor pentest summary letter + contract SLA to recency & finding audit | `leg-vendor-pentest-attest-audit` |
| WAF bypass/exclusion config JSON to broad-path & expired waiver report | `leg-waf-rule-exception-audit` |
| Webhook dispatcher config & allowlist to RFC1918/metadata SSRF gap JSON | `leg-webhook-ssrf-egress-audit` |
| Confluence/Jira/Slack JSON export to credential, SSN & bearer-leak JSON | `leg-wiki-slack-secret-sweep` |
| App OAuth/API integration spec to minimal required scopes JSON | `oauth-scope-audit` |
| Monitor follow-up actions in cases where violations were found, and review compliance monitoring reports | `onet-10834-monitor-follow-actions-cases-violations` |
| Analyze and implement state, federal or local requirements as necessary to maintain approved pretreatment | `onet-10846-analyze-implement-state-federal-local` |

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
