---
name: sec-age-encrypt-decrypt-argv
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Recipient pubkey list + tar spec to streaming tar|age pipeline | `sec-age-encrypt-decrypt-argv` |
| ip neigh show / arp -an dump to MAC conflict & stale-entry JSON | `sec-arp-ndp-table-audit` |
| One-shot delayed job spec to valid POSIX at time & stdin job | `sec-at-batch-schedule-argv` |
| AWS resource query spec to read-only aws --query JMESPath cmd | `sec-aws-cli-query-jmespath` |
| Encoded binary/JWT/hex spec to safe xxd/base64/od CLI pipeline | `sec-base64-xxd-hex-decode` |
| ACME DNS-01 domain spec to authoritative NS TXT check loop | `sec-certbot-dns-check-argv` |
| CLI subcommand/flag JSON schema to valid scdoc man(1) source | `sec-cli-help-manpage-gen` |
| Before/after tokei JSON stats to language LOC delta table | `sec-cloc-tokei-diff-parse` |
| CMakePresets.json to inherits DAG, generator & binaryDir lint | `sec-cmake-preset-json-lint` |
| Key-value metrics spec to aligned POSIX printf & column script | `sec-column-printf-format` |
| Raw user/system crontab to PATH, % escape & redirection audit | `sec-crontab-path-mail-lint` |
| Code anti-pattern spec to valid ast-grep sg YAML/CLI rule | `sec-ctags-ast-grep-rule` |
| HTTP TLS/TTFB debug spec to curl -w timing & --resolve argv | `sec-curl-timing-format-argv` |
| Timestamp format & TZ spec to portable GNU/BSD date command | `sec-date-tz-gnu-bsd-argv` |
| Before & after config snippets to valid unified diff patch | `sec-diff-patch-unified-gen` |
| du -k / ncdu JSON export to largest subtree & reclaim report | `sec-du-ncdu-tree-rollup` |
| Nginx/config template + env keys to explicit envsubst var list | `sec-envsubst-strict-vars` |
| ethtool & ethtool -S dump to NIC link-speed & drop error card | `sec-ethtool-nic-stats-parse` |
| Deploy shell script to masked-pipe & non-atomic write audit | `sec-exit-code-trap-harness` |
| expect PTY automation script to timeout, eof & secret lint | `sec-expect-pty-timeout-lint` |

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
