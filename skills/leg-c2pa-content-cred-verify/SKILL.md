---
name: leg-c2pa-content-cred-verify
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Published media assets + C2PA JUMBF manifest dump to provenance signature | `leg-c2pa-content-cred-verify` |
| Litigation docket-sync service config JSON to PACER/ECF secret-hygiene | `leg-court-api-pacer-credential` |
| Trial multimedia evidence folder ffprobe + ClamAV dump to court-spec QA | `leg-court-evidence-codec-gate` |
| CSRD sustainability disclosure matrix to ESRS datapoint & audit trail | `leg-csrd-esrs-evidence-index` |
| Enterprise KMS/HSM custody agreement to quorum M-of-N & audit-witness JSON | `leg-cyber-escrow-key-ceremony` |
| Signed vendor deletion certificate + offboarding spec to NIST 800-88 check | `leg-data-destruction-cert-audit` |
| OpenLineage/dbt lineage graph JSON + RoPA sinks to undeclared egress | `leg-data-lineage-orphan-egress` |
| Tenant residency map + S3/DB region config to PIPL/DPDP/EU routing JSON | `leg-data-localization-routing` |
| Snowflake/Postgres dynamic masking DDL to unmasked PII-column gap audit | `leg-database-masking-policy-lint` |
| Colocation/datacenter MSA text to SOC 2, badge-log & CCTV SLA JSON | `leg-dc-physical-sec-addendum` |
| CDN/edge security contract text to DDoS mitigation Tbps, TTM & WAF JSON | `leg-ddos-waf-uptime-contract` |
| Vendor DPA security schedule to TOMs & technical-control annex audit | `leg-dpa-breach-jurisdiction-map` |
| Vendor annual DR test report + contract RTO/RPO to SLA pass/fail JSON | `leg-dr-failover-report-verify` |
| Microservice schema map + deletion request to FK-ordered purge DAG JSON | `leg-dsar-erasure-dag-plan` |
| Art. 20 user-data export JSON + schema spec to proprietary-leak audit | `leg-dsar-portability-export` |
| Opposing/vendor SFTP production transfer logs to PGP/TLS & SHA256 audit | `leg-ediscovery-vendor-transfer` |
| Gov-cloud MSA ConMon addendum to monthly scan & POA&M SLA JSON | `leg-fedramp-conmon-sla-check` |
| Court brief & exhibit PDF text to FRCP 5.2 SSN/DOB/minor/account scan | `leg-frcp52-filing-privacy-scan` |
| Enterprise repo commit log + GPG/SSH signer roster to unsigned/unknown | `leg-git-cla-signed-commit-audit` |
| GitHub org member & repo settings JSON to 2FA, branch-prot & fork audit | `leg-github-org-2fa-repo-audit` |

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

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
