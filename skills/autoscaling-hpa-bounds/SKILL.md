---
name: autoscaling-hpa-bounds
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Traffic peak/trough & pod throughput to safe HPA min/max YAML | `autoscaling-hpa-bounds` |
| Prefix-list & ASN intent to valid IRR/RPKI prefix-filter rules | `bgp-route-filter-check` |
| VPC supernet + tier host counts to non-overlapping CIDR subnet map | `cidr-subnet-planner` |
| wrangler.toml/jsonc to routes, bindings & compatibility-date lint | `cloudflare-wrangler-audit` |
| Domain SPF TXT record chain to exact 10-DNS-lookup RFC 7208 audit | `dns-spf-lookup-audit` |
| Raw BIND zone file to SOA serial, TTL, CNAME-apex & glue-record audit | `dns-zone-bind-validate` |
| ISP /48 or /56 IPv6 prefix + VLAN list to canonical RFC 5952 /64 map | `ipv6-subnet-hex-planner` |
| Design, configure, and test computer hardware, networking software and operating system software | `onet-1322-design-configure-test-computer-hardware` |
| Analyze equipment performance records to determine the need for repair or replacement | `onet-1329-analyze-equipment-performance-records-need` |
| Maintain logs related to network functions, as well as maintenance and repair records | `onet-1330-maintain-logs-network-functions-well` |
| Maintain an inventory of parts for emergency repairs | `onet-1332-maintain-inventory-parts-emergency-repairs` |
| Conduct software compatibility tests with programs, hardware, operating systems, or network environments | `onet-14655-conduct-software-compatibility-tests-programs` |
| Establish appropriate server directory trees | `onet-14717-establish-server-directory-trees` |
| Evaluate or recommend server hardware or software | `onet-14725-evaluate-recommend-server-hardware-software` |
| Identify or document backup or recovery plans | `onet-14741-identify-document-backup-recovery-plans` |
| Determine specific network hardware or software requirements | `onet-18964-network-hardware-software-requirements-platforms` |
| Develop and write procedures for installation, use, or troubleshooting of communications hardware or software | `onet-18966-develop-write-installation-use-troubleshooting` |
| Develop network-related documentation | `onet-18969-develop-network-documentation` |
| Develop procedures to track, project, or report network availability, reliability, capacity, or utilization | `onet-18973-develop-track-project-report-network` |
| Estimate time and materials needed to complete projects | `onet-18974-estimate-time-complete-projects` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings in the memo (including `""`, `"   "`, `" hi "`, `"07"`, long colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes (`" hi "`, `"07"`). NEVER add a second pair of escaped quotes (`"\" hi \""`), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER unquote `"07"` to `7`.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Blank & Quote Check
Please review and process the following request details:
- pad_line: " hi "
- empty_line: ""
- code: "07"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","empty_line":"","code":"07","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
