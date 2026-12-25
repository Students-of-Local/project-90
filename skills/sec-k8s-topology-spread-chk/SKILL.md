---
name: sec-k8s-topology-spread-chk
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Kubernetes topologySpreadConstraints YAML to HA skew audit | `sec-k8s-topology-spread-chk` |
| K8s HPA + VPA YAML bundle to CPU/memory thrash conflict audit | `sec-k8s-vpa-hpa-conflict` |
| Kafka topic MB/s, retention days & consumer count to sizing JSON | `sec-kafka-partition-calc` |
| KEDA ScaledObject YAML to replica bounds & trigger auth check | `sec-keda-scaledobject-bounds` |
| Kustomize base & overlay kustomization.yaml to path & tag lint | `sec-kustomize-overlay-audit` |
| OpenTofu state encryption HCL to key-provider & fallback check | `sec-opentofu-encryption-cfg` |
| OpenTelemetry Collector YAML to pipeline DAG & memory_limiter | `sec-otel-collector-pipeline` |
| HashiCorp Packer .pkr.hcl to disk encryption & ISO hash lint | `sec-packer-hcl-build-lint` |
| Postgres WAL generation MB/s + archive target to disk & IOPS | `sec-pg-wal-archive-sizing` |
| Pulumi stack export JSON to pending ops & secret audit | `sec-pulumi-stack-export-audit` |
| Redis key count, value bytes & fork ratio to maxmemory plan | `sec-redis-maxmemory-calc` |
| S3 object size & access histogram to storage-class cent model | `sec-s3-intelligent-tier-roi` |
| Multi-env terragrunt.hcl tree to acyclic apply/destroy DAG | `sec-terragrunt-dag-order` |
| Terraform remote backend HCL to encryption & locking audit | `sec-tf-backend-s3-encrypt` |
| Terraform .tf stateful resources to count-vs-for_each lint | `sec-tf-foreach-key-stability` |
| Terraform .tf module blocks to immutable ref/version pin audit | `sec-tf-module-pin-audit` |
| .terraform.lock.hcl + versions.tf to hash & platform audit | `sec-tf-provider-lock-audit` |
| Terraform variables & outputs to sensitive = true coverage audit | `sec-tf-sensitive-output-lint` |
| Terraform plan & state JSON to resource attribute drift card | `sec-tf-state-drift-summary` |
| PEM cert chain + OCSP/CRL metadata to revocation & date verdict | `sec-tls-ocsp-crl-chain-sim` |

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
