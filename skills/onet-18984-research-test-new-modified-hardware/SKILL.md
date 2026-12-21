---
name: onet-18984-research-test-new-modified-hardware
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Research and test new or modified hardware or software products to determine performance and interoperability | `onet-18984-research-test-new-modified-hardware` |
| Use network computer-aided design (CAD) software packages to optimize network designs | `onet-18986-use-network-computer-aided-design` |
| Document network support activities | `onet-18993-document-network-support` |
| Create or revise user instructions, procedures, or manuals | `onet-19005-create-revise-user-instructions-manuals` |
| Create or update technical documentation for network installations or changes to existing installations | `onet-19006-create-update-technical-documentation-network` |
| Document help desk requests and resolutions | `onet-19007-document-help-desk-requests-resolutions` |
| Maintain logs of network activity | `onet-19008-maintain-logs-network-activity` |
| Develop and apply time and cost networks to plan, control, and review large projects | `onet-7389-develop-apply-time-cost-networks` |
| CloudWatch LogGroups JSON to infinite-retention cost audit | `sec-aws-cloudwatch-retention` |
| AWS ECS Task Definition JSON to Fargate CPU/Mem & log lint | `sec-aws-ecs-task-def-lint` |
| Lambda duration ms, invocations & memory sweep to GB-sec cost | `sec-aws-lambda-mem-cost` |
| VPC AZs, route tables & NAT Gateways to SPOF & cross-AZ audit | `sec-aws-nat-gw-ha-audit` |
| Azure Bicep & .bicepparam files to secure-param & SKU lint | `sec-bicep-param-lint` |
| AWS CDK diff / Cloud Assembly JSON to IAM & resource impact | `sec-cdk-synth-diff-audit` |
| CDN cache behavior JSON to query/cookie fragmentation audit | `sec-cdn-cache-key-audit` |
| Edge PoP RPS + cache-hit ratio table to origin RPS & pool size | `sec-cdn-origin-shield-math` |
| cert-manager Issuer & Certificate YAML to renewal & key lint | `sec-certmanager-issuer-lint` |
| ClickHouse daily rows, compression & TTL to NVMe/S3 tier plan | `sec-clickhouse-ttl-storage` |
| Cross-AZ, NAT Gateway & Internet egress TB table to cost rollup | `sec-cloud-egress-cost-model` |
| Cloudflare Rulesets JSON to expression syntax & loop-free audit | `sec-cloudflare-page-rules` |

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
