---
name: wireshark-display-filter
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| DHCP subnet scope + static reservations to conflict & count map | `sec-dhcp-scope-pool-audit` |
| Domain BIMI TXT record & SVG metadata to SVG-Tiny-PS lint | `sec-dns-bimi-record-lint` |
| Domain DKIM TXT record to key-type, bit-length & flag audit | `sec-dns-dkim-key-lint` |
| Domain _dmarc TXT record to RFC 7489 alignment & pct audit | `sec-dns-dmarc-policy-lint` |
| Zone MX, SRV & CAA records to priority, port & CNAME-target lint | `sec-dns-mx-srv-caa-lint` |
| Forward A/AAAA records + PTR zone to FCrDNS alignment audit | `sec-dns-reverse-ptr-align` |
| DNS zone + migration timestamp to phased TTL lowering schedule | `sec-dns-ttl-cutover-plan` |
| Replication lag, DNS TTL & failover steps to RPO/RTO SLA proof | `sec-dr-multi-region-rpo` |
| AWS EKS VPC CNI ENI limits + subnet free IPs to exhaustion risk | `sec-eks-pod-subnet-exhaust` |
| Traefik HTTP routers & middlewares YAML to rule & ref audit | `sec-traefik-dynamic-routes` |
| Varnish VCL config to TTL, grace & Set-Cookie bypass audit | `sec-varnish-vcl-ttl-lint` |
| Multi-VPC & on-prem CIDR inventory to pairwise overlap matrix | `sec-vpc-peering-cidr-overlap` |
| IPsec/StrongSwan swanctl config to IKEv2 crypto suite audit | `sec-vpn-ipsec-ikev2-lint` |
| Availability SLO target (99.9%/99.95%) + outage mins to burn-rate JSON | `slo-error-budget-calc` |
| Swift @objc/bridging-header symbols to dead-interop & @objcMembers audit | `sw-swift-objc-bridge-audit` |
| Group/tag access matrix to valid Tailscale HuJSON ACL policy | `tailscale-acl-policy-gen` |
| terraform show -json plan to destroy/replace/stateful risk card | `terraform-plan-risk-card` |
| Peer inventory (public keys only) to collision-free WireGuard .conf set | `wireguard-mesh-config` |
| Protocol-triage question to valid Wireshark display filter | `wireshark-display-filter` |
| YAML input/output examples to verified yq filter expression | `yq-yaml-query-synth` |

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
