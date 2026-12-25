---
name: sec-dracut-mkinitcpio-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| mkinitcpio.conf / dracut.conf to early-boot hook order audit | `sec-dracut-mkinitcpio-lint` |
| Earthfile build spec to pinned FROM & +target DAG validation | `sec-earthly-earthfile-lint` |
| Envoy ratelimit service YAML to unit enum & key collision lint | `sec-envoy-ratelimit-yaml` |
| etcdctl snapshot status JSON + backup logs to freshness check | `sec-etcd-snapshot-verify` |
| Debian/Ubuntu 50unattended-upgrades to security-origin audit | `sec-etckeeper-unattended-apt` |
| Fluent Bit config to Tag/Match parity & Mem_Buf_Limit audit | `sec-fluentbit-config-lint` |
| GitHub Actions upload-artifact steps to retention & leak lint | `sec-gha-artifact-retention` |
| GitHub Actions cache steps to lockfile hash & key-scope audit | `sec-gha-cache-key-audit` |
| GitHub deploy workflows to environment gate & concurrency lint | `sec-gha-environment-deploy` |
| GitHub Actions matrix YAML to include/exclude & cap audit | `sec-gha-matrix-include-valid` |
| MinIO ILM lifecycle JSON to prefix & expiration ordering lint | `sec-minio-ilm-lifecycle` |
| MySQL /etc/my.cnf INI to InnoDB buffer & TLS transport audit | `sec-mysql-mycnf-audit` |
| Ubuntu /etc/netplan/*.yaml to CIDR, gateway & conflict lint | `sec-netplan-yaml-lint` |
| NetworkManager .nmconnection INI to UUID, DNS & IPv4 lint | `sec-networkmanager-nmconn` |
| Linux /etc/exports file to CIDR scoping & root_squash audit | `sec-nfs-exports-lint` |
| Postfix /etc/postfix/main.cf to open-relay & TLS policy audit | `sec-postfix-maincf-audit` |
| Postgres pg_hba.conf to rule-order shadow & scram-sha-256 lint | `sec-postgres-pg-hba-audit` |
| Host RAM, vCPU, NVMe & workload spec to pg_tune postgresql.conf | `sec-postgres-tuning-calc` |
| Incident postmortem Markdown to section, owner & SLA lint | `sec-postmortem-action-lint` |
| prometheus.yml scrape_configs to timeout & relabel rule lint | `sec-prometheus-scrape-lint` |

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
