---
name: sec-cfn-iam-changeset-diff
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| AWS CloudFormation ChangeSet JSON to replacement & IAM summary | `sec-cfn-iam-changeset-diff` |
| AWS CloudFormation YAML/JSON to Ref/GetAtt & NoEcho lint | `sec-cfn-template-param-lint` |
| Chaos experiment YAML (FIS/Litmus) to blast-radius & abort lint | `sec-chaos-blast-radius-cap` |
| IPv4/IPv6 prefix list to exact lossless CIDR summarization | `sec-cidr-route-summarize` |
| IPv4 supernet + subnet host counts to optimal VLSM allocation | `sec-cidr-vlsm-split-plan` |
| cloud-init #cloud-config YAML to schema & permission audit | `sec-cloudinit-userdata-lint` |
| Google Cloud Run Knative YAML to scale, concurrency & VPC lint | `sec-cloudrun-service-yaml` |
| Kubernetes CoreDNS Corefile to loop, cache & forward lint | `sec-coredns-corefile-lint` |
| Crossplane XRD & Composition YAML to patch-path & schema lint | `sec-crossplane-xrd-lint` |
| CUE cloud configuration spec to concrete schema & type audit | `sec-cue-iac-policy-check` |
| Kubernetes PDB + Deployment replicas to drain deadlock proof | `sec-k8s-pdb-disruption-math` |
| Kubernetes PriorityClass & Pod YAML to preemption safety audit | `sec-k8s-priority-preempt-audit` |
| Kubernetes Deployment probes YAML to timeout & startup math | `sec-k8s-probe-timing-audit` |
| Service fault-tolerance & instance pool specs to Spot/OD split | `sec-k8s-spot-fallback-mix` |
| Kubernetes StatefulSet YAML to headless service & PVC audit | `sec-k8s-statefulset-pvc-check` |
| Link MTU + tunnel encaps (WireGuard/GRE/VXLAN/IPsec) to MSS | `sec-mtu-mss-tunnel-calc` |
| NAT/PAT port-forward table to external collision & CIDR audit | `sec-nat-port-map-conflict` |
| Nginx upstream & proxy_pass config to HTTP/1.1 keepalive audit | `sec-nginx-upstream-keepalive` |
| Nix flake.lock JSON to duplicate inputs & stale lock audit | `sec-nixos-flake-lock-audit` |
| Linux /etc/chrony.conf to quorum-sources & makestep lint | `sec-ntp-chrony-conf-lint` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted lowercase `true`/`false`/`null` become JSON booleans/null. Unquoted capitalized `None` (or `Yes`/`No`) is a JSON string (`"None"`), NEVER JSON `null`. Empty arrays (`- list_k: []`) MUST be kept as `"list_k":[]`, never omitted.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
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
- empty_list: []
- cluster: None
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"empty_list":[],"cluster":"None","nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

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
