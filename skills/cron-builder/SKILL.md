---
name: cron-builder
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Plain-English schedule to verified 5-field cron | `cron-builder` |
| Domain setup instructions to BIND/Cloudflare JSON | `dns-record-table` |
| Dockerfile lint & security checklist audit | `dockerfile-audit` |
| Code env vars to sanitized .env.example | `env-example-sync` |
| Test spec to valid GitHub Actions workflow YAML | `github-actions-matrix` |
| GitHub Actions workflows to missing timeout-minutes & concurrency audit | `github-workflow-concurrency` |
| Grafana dashboard JSON to missing-units, broken-datasource & title lint | `grafana-panel-json-lint` |
| Kubernetes Deployment YAML to hardened pod spec patch | `k8s-manifest-harden` |
| Production k8s Deployment YAMLs to missing PDB & anti-affinity report | `k8s-pdb-affinity-audit` |
| macOS background job spec to valid launchd .plist XML | `launchd-plist-gen` |
| Log retention policy to valid /etc/logrotate.d config | `logrotate-conf-gen` |
| Nginx server block + test paths to exact matched location verdict table | `nginx-location-precedence` |
| OpenTelemetry span instrumentation JSON to SemConv naming & PII audit | `otel-span-attr-lint` |
| SLO & threshold spec to valid Prometheus alert rule YAML | `promql-alert-rule` |
| Certbot /etc/letsencrypt/renewal/*.conf to hook & expiry audit | `sec-acme-certbot-renew` |
| alertmanager.yml to receiver refs, regex & timing bounds lint | `sec-alertmanager-route-lint` |
| Ansible group_vars/host_vars YAML to unencrypted secret audit | `sec-ansible-vault-audit` |
| HPC Apptainer/Singularity .def file to section & pin audit | `sec-apptainer-def-lint` |
| CircleCI .circleci/config.yml to pinned orb & executor audit | `sec-circleci-orb-pin-audit` |
| Cloudflare Tunnel config.yml to ingress catch-all & UUID lint | `sec-cloudflared-tunnel-yml` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `24` -> `24`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Keep every key name exact with no leading or trailing spaces.
   - Quoted strings in the memo (including dates, quoted numeric strings like `"07"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including `[1250]` and arrays of objects), and `{...}` objects are already valid JSON values: copy their exact JSON value and type unchanged. Keep one single pair of JSON quotes around each string value (never add extra outer quotes or double-escape newlines), never unquote `"07"` to `7`, never wrap an array in quotes, never drop any key inside an object, and never parse quoted strings into objects or arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`, `/`) unchanged. Output minified JSON only, no prose or fences.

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
