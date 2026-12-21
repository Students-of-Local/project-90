---
name: leg-gov-trademark-anti-spoof
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Brand email domain + lookalike domain DMARC/MX telemetry to takedown | `leg-gov-trademark-anti-spoof` |
| HAR capture + consent state log to Sec-GPC: 1 signal compliance report | `leg-gpc-optout-header-audit` |
| Enterprise hardware warranty/RMA text to drive-retention & wipe JSON | `leg-hardware-rma-media-sanitize` |
| Prime HIPAA BAA vs subcontractor BASA text to 45 CFR 164.502 parity JSON | `leg-hipaa-basa-flowdown-audit` |
| HR offboarding roster + legal-hold list + ITAM wipe queue to wipe block | `leg-hold-departing-device-hold` |
| IdP enterprise contract + security addendum to directory & audit JSON | `leg-identity-federation-baa-check` |
| ISO 27701 PIMS matrix JSON to Controller/Processor Annex A/B audit | `leg-iso27701-pims-crosswalk` |
| Kubernetes cluster workloads YAML to Pod Security Standards Restricted diff | `leg-k8s-pss-cis-audit` |
| ClusterRole/RoleBinding YAML dump to wildcard verbs & cluster-admin audit | `leg-k8s-rbac-wildcard-audit` |
| Corporate multi-layer ownership DAG JSON to >=25% FinCEN UBO rollup | `leg-kyb-ubo-25pct-rollup` |
| Electronic Lab Notebook (ELN) invention entries JSON to witness & hash QA | `leg-lab-notebook-eln-hash-qa` |
| LLM prompt/response test log JSONL to PII/secret leakage & refusal check | `leg-llm-guardrail-pii-eval` |
| Structured logging JSON schemas + sample logs to unmasked secret/PII lint | `leg-log-schema-pii-mask-lint` |
| M&A target cyber diligence VDR index vs requested checklist to missing QA | `leg-ma-cyber-dd-vdr-gap-audit` |
| LLM/ML model card Markdown to NIST AI RMF & ISO 42001 section-gap JSON | `leg-model-card-nist-ai-rmf` |
| Managed SOC/MDR contract text to P1-P4 alert triage & containment JSON | `leg-mssp-soc-escalation-sla` |
| Service mesh / PKI cert inventory JSON to <30d expiry & weak-algo audit | `leg-mtls-ca-expiry-inventory` |
| NIST SP 800-53 Rev 5 control JSON + baseline spec to parameter gap audit | `leg-nist-800-53-baseline-lint` |
| PR dependency diff (Cargo.lock/package-lock) to license + CVE CI gate | `leg-oss-cve-license-dual-gate` |
| Internal OSS fork commits + upstream LICENSE diff to header-strip check | `leg-oss-fork-license-drift-qa` |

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
