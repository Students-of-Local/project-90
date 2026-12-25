---
name: sec-cis-etcd-flag-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| etcd static pod YAML to CIS mTLS & auto-tls audit | `sec-cis-etcd-flag-audit` |
| kube-apiserver pod YAML to CIS Kubernetes benchmark audit | `sec-cis-k8s-apiserver-flags` |
| KubeletConfiguration YAML to CIS node-hardening diff | `sec-cis-kubelet-conf-audit` |
| Live sysctl -a dump to CIS kernel/network hardening diff | `sec-cis-linux-sysctl-audit` |
| clamscan / clamdscan log output to infection & DB-age report | `sec-clamav-scan-summary` |
| HTTP Set-Cookie header list to __Host-/__Secure- RFC audit | `sec-cookie-prefix-flag-audit` |
| CSP header + script hashes to strict-dynamic & base64 audit | `sec-csp-nonce-hash-lint` |
| DLP egress policy table to regex, MIME & exemption audit | `sec-dlp-egress-rule-lint` |
| DNSKEY, DS & RRSIG zone output to keytag & expiry audit | `sec-dnssec-ds-rrsig-audit` |
| Dockerfile AST to ARG/ENV secret & curl-pipe-shell audit | `sec-dockerfile-secret-arg` |
| Committed config/.env files to Shannon-entropy secret scan | `sec-dotenv-secret-entropy` |
| Envoy HttpFilter YAML to ext_authz & RBAC fail-closed audit | `sec-envoy-ext-authz-audit` |
| Falco detection rules YAML to macro & output field check | `sec-falco-rule-syntax-lint` |
| AIDE/FIM baseline vs current SHA-256 tree to drift report | `sec-fim-hash-drift-audit` |
| GCP IAM policy JSON to primitive-role & public-member audit | `sec-gcp-iam-binding-audit` |
| GCP GCS bucket metadata JSON to public ACL & CMEK audit | `sec-gcs-bucket-iam-acl` |
| GitHub Actions OIDC job + AWS/GCP trust policy to sub claim audit | `sec-gha-oidc-subject-claim` |
| GitHub Actions YAML to untrusted context injection scan | `sec-gha-script-injection` |
| GitHub App manifest JSON to unused permission & webhook audit | `sec-github-app-perm-audit` |
| .gitlab-ci.yml to privileged DinD & unprotected secret audit | `sec-gitlab-ci-runner-audit` |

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
