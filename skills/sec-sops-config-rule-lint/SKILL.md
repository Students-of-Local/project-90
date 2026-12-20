---
name: sec-sops-config-rule-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| .sops.yaml creation rules to key-coverage & regex audit | `sec-sops-config-rule-lint` |
| HTML document external CDN tags to missing SRI hash audit | `sec-sri-script-tag-audit` |
| OpenSSH CA principals & cert metadata to expiry & option audit | `sec-ssh-ca-principals-lint` |
| Outbound URL/proxy allowlist to IMDS & RFC1918 SSRF audit | `sec-ssrf-egress-allowlist` |
| Linux /etc/sudoers dump to NOPASSWD & wildcard binary audit | `sec-sudoers-visudo-audit` |
| Trivy/Checkov IaC JSON + waiver file to expired-ignore audit | `sec-terraform-tfsec-waiver` |
| X.509 leaf & intermediate metadata to keyUsage & chain audit | `sec-tls-pkcs12-chain-verify` |
| TLSRPT & DMARC DNS TXT records to rua URI & pct=100 audit | `sec-tls-rpt-dmarc-audit` |
| HashiCorp Vault ACL HCL policy to sudo & wildcard path audit | `sec-vault-hcl-policy-audit` |
| Vault auth & secret mount JSON to lease TTL & audit check | `sec-vault-lease-ttl-audit` |
| WAF alert JSON logs to false-positive URI & rule-tuning map | `sec-waf-rule-false-pos` |
| WASI runtime manifest JSON to preopen & network cap audit | `sec-wasm-wasi-cap-audit` |
| Webhook verifier spec to replay window & constant-time check | `sec-webhook-replay-guard` |
| Python/Java/Go XML parser snippet to XXE disablement diff | `sec-xml-xxe-parser-audit` |
| YARA rule source to string-ref & modifier syntax audit | `sec-yara-rule-syntax-check` |
| MDM endpoint inventory JSON to zero-trust posture scorecard | `sec-zero-trust-device-posture` |
| Secret-scanner hits to true-positive vs test-fixture triage | `secret-fp-triage` |
| Python/JS DB snippet to string-interpolated SQL query flag & parameterized fix | `sql-injection-sink-scan` |
| Raw /etc/ssh/sshd_config to hardened CIS diff & checklist | `sshd-config-harden` |
| Web server TLS config to Mozilla Intermediate compliance diff | `tls-cipher-audit` |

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
