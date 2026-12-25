---
name: sec-npm-lockfile-integrity
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| package-lock.json / pnpm-lock.yaml to tarball & hash audit | `sec-npm-lockfile-integrity` |
| OAuth 2.1 client config JSON to PKCE & redirect_uri audit | `sec-oauth-pkce-redirect-lint` |
| IdP sign-on policy JSON to MFA & session-lifetime compliance | `sec-okta-app-policy-audit` |
| OpenAPI 3.x YAML/JSON to unauthenticated endpoint audit | `sec-openapi-auth-coverage` |
| OSV-Scanner JSON + SLA policy to fixable upgrade queue | `sec-osv-scanner-triage` |
| PAM pwquality.conf & faillock.conf to CIS password audit | `sec-pam-pwquality-audit` |
| Database/log sample to unmasked Luhn-valid credit card scan | `sec-pci-pan-luhn-scan` |
| Source tree text scan to leaked PEM/OpenSSH private key report | `sec-pem-private-key-leak` |
| Security finding JSON table to CVSS vector & CWE validation | `sec-pentest-finding-cvss-map` |
| Python requirements.txt / uv.lock to hash-pin & index audit | `sec-pip-hash-pin-audit` |
| PostgreSQL role & GRANT DDL dump to least-privilege audit | `sec-postgres-grant-privilege` |
| Application regex catalog to catastrophic-backtracking audit | `sec-regex-redos-audit` |
| Redacted SAML 2.0 assertion XML to clock & signature audit | `sec-saml-assertion-claims` |
| CycloneDX/SPDX SBOM JSON to purl & CPE 2.3 format audit | `sec-sbom-cpe-purl-validate` |
| SCIM 2.0 provisioning config to TLS, token & schema audit | `sec-scim-bearer-scope-audit` |
| Well-known security.txt draft to RFC 9116 compliance lint | `sec-security-txt-rfc9116` |
| Web app auth settings JSON to idle/absolute session & CSRF audit | `sec-session-timeout-matrix` |
| Sigma SIEM detection YAML to condition AST & MITRE tag lint | `sec-sigma-rule-schema-lint` |
| SLSA v1.0 provenance JSON to builder & source commit check | `sec-slsa-provenance-audit` |
| SOC 2 CC6/CC7/CC8 evidence inventory to stale-proof report | `sec-soc2-evidence-matrix` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `24` -> `24`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Never add leading/trailing spaces to JSON key names (`"cfg_spec"`, NEVER `" cfg_spec"`).
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "07"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"07"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"07"` to `7`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values (NEVER wrap `[...]` in quotes as a string!): copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "07"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"07","expr":"k='a'|v=x; y?="}}

Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.

Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Work Request: Tank A & B + Pressure/Temp Log
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
