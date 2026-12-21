---
name: k8s-networkpolicy-gen
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Service-to-service traffic matrix to default-deny NetworkPolicy YAML | `k8s-networkpolicy-gen` |
| Namespace pod specs + replica counts to exact ResourceQuota YAML | `k8s-resource-quota-calc` |
| Closeout O&M manuals, warranties & as-builts CSV vs spec index to gap audit | `mfg-om-warranty-closeout-audit` |
| XER/XML P6 schedule export to DCMA 14-Point open-end, lag & float audit | `mfg-p6-schedule-dcma14-audit` |
| Electrical panel schedule CSV to A/B/C phase balance, neutral & main cap QA | `mfg-panelboard-phase-balance-qa` |
| Pool shell dimensions + bather/turnover spec to gallons, pump GPM & NEC 680 QA | `mfg-pool-gunite-turnover-nec680` |
| Post-tensioned slab tendon lengths & jacking gauge logs to elongation QA | `mfg-post-tension-tendon-elongate` |
| S3 bucket policy & ACL JSON to public-exposure risk report | `s3-bucket-public-audit` |
| Storage tiering prose to valid AWS S3/R2 Lifecycle JSON | `s3-lifecycle-policy-json` |
| Ansible playbook YAML to FQCN, no_log & idempotency lint | `sec-ansible-playbook-lint` |
| Argo CD Application & AppProject YAML to sync & pin audit | `sec-argocd-app-sync-policy` |
| ALB Listener & TargetGroup JSON to HTTPS redirect & HC lint | `sec-aws-alb-listener-rules` |
| AWS Backup Plan & Vault Lock JSON to immutability & copy check | `sec-aws-backup-vault-lock` |
| CDK-nag / cfn-nag suppression JSON to broad-rule audit | `sec-aws-cdk-nag-suppression` |
| CloudFront Distribution JSON to OAC, HTTPS & TLS1.2 audit | `sec-aws-cloudfront-oac-lint` |
| AWS RDS/Aurora inventory JSON to backup & Multi-AZ audit | `sec-aws-rds-backup-window` |
| AWS VPC RouteTables JSON to blackhole & AZ NAT redundancy audit | `sec-aws-route-table-audit` |
| AKS node count, max-pods & surge spec to minimum subnet CIDR | `sec-azure-aks-subnet-ips` |
| BGP route-policy spec to AS-path regex & community validator | `sec-bgp-aspath-community-lint` |
| Announced BGP prefix-ASN pairs + RPKI ROAs to ROV status table | `sec-bgp-rpki-roa-audit` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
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
- cfg_yaml: k='a'|v=x; k='b'|v=y?=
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
