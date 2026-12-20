---
name: po-to-json
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Purchase order text to verified JSON | `po-to-json` |
| Plan feature notes to consistent pricing matrix JSON & Markdown | `pricing-tier-matrix` |
| Messy supplier SKU sheet to clean e-commerce JSON | `product-catalog-normalize` |
| Task durations & dependencies to critical-path start/finish dates | `project-gantt-deps` |
| Signed quote vs final invoice to line-by-line variance report | `quote-to-invoice-diff` |
| RFP section text to compliance checklist JSON | `rfp-checklist-extract` |
| XML document + query spec to verified xmlstarlet XPath command | `sec-xmlstarlet-xpath-argv` |
| Media playlist backup spec to safe yt-dlp.conf options file | `sec-yt-dlp-safe-archive` |
| Zellij config.kdl to balanced braces & keybind collision audit | `sec-zellij-kdl-keybind-lint` |
| Zsh completion directory list to clean fpath & compinit block | `sec-zsh-completion-fpath` |
| Before/after text examples to verified POSIX sed script | `sed-edit-script-synth` |
| POSIX/bash script + SC warning codes to minimal quoted patch | `shellcheck-fix-patch` |
| Ticket timestamps to SLA compliance report | `sla-breach-check` |
| Local/remote/SOCKS port-forward spec to safe ssh -L/-R/-D args | `ssh-tunnel-argv-gen` |
| Prompt modules & color spec to valid ~/.config/starship.toml | `starship-toml-gen` |
| Archive format + extract/create spec to safe tar argv | `tar-extract-safety-plan` |
| Packet-capture intent to syntactically valid BPF filter string | `tcpdump-bpf-filter` |
| Daily work log to billable client hours JSON | `timesheet-rollup` |
| Workspace pane/window spec to valid tmux/zellij layout config | `tmux-layout-conf` |
| Weighted vendor evaluation scores to ranked scorecard JSON | `vendor-scorecard-calc` |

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
