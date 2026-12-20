---
name: sbom-license-policy
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| CycloneDX/SPDX SBOM to allowed/copyleft license audit | `sbom-license-policy` |
| age & SSH public-key list to format & weak-algorithm audit | `sec-age-ssh-recipient-audit` |
| API key format spec to entropy, prefix & checksum validator | `sec-api-key-prefix-format` |
| Linux auditd ausearch log to sensitive file & execve register | `sec-auditd-syscall-extract` |
| Linux /var/log/auth.log to SSH brute-force & compromise check | `sec-authlog-bruteforce-triage` |
| AWS Cognito UserPool JSON to MFA & password-policy check | `sec-aws-cognito-pool-audit` |
| Cloud disk & DB inventory JSON to unencrypted-at-rest audit | `sec-aws-ebs-rds-encrypt-audit` |
| IAM role policy + boundary JSON to effective-action diff | `sec-aws-iam-boundary-check` |
| AWS IAM role trust policy JSON to confused-deputy audit | `sec-aws-iam-trust-policy-audit` |
| AWS Organizations SCP JSON to size & guardrail lint | `sec-aws-scp-guardrail-lint` |
| AWS Secrets Manager inventory JSON to rotation SLA audit | `sec-aws-secrets-rotation-cfg` |
| AWS Security Group JSON to 0.0.0.0/0 sensitive-port audit | `sec-aws-sg-unrestricted` |
| STS AssumeRole spec & inline policy to bounded session JSON | `sec-aws-sts-session-policy` |
| Azure Storage & SAS policy JSON to HTTPS & expiry check | `sec-azure-blob-sas-audit` |
| Azure NSG rules JSON to priority collision & shadow audit | `sec-azure-nsg-priority-audit` |
| Azure custom RBAC role JSON to wildcard & scope audit | `sec-azure-rbac-custom-role` |
| ELF checksec JSON report to NX/RELRO/PIE/Canary scorecard | `sec-binary-hardening-checksec` |
| Target host/URL list + program scope JSON to safe target table | `sec-bug-bounty-scope-check` |
| Domain CAA DNS records to authorized CA & iodef policy audit | `sec-caa-dns-record-audit` |
| cargo-audit JSON + deny.toml to RustSec & yank triage JSON | `sec-cargo-deny-advisory` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
