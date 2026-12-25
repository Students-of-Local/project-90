---
name: sec-shell-alias-shadow-audit
description: Route unstructured operational memos to 1 of 19 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Critical Rules

- QUOTED VALUE: memo `- signals: "A,B"` emits `"signals":"A,B"` (no backslash-quote). In general `- k: "abc"` gives JSON string `abc`: emit `"k":"abc"`, NEVER `"k":"\"abc\""` (memo quotes are delimiters only).
- NESTED JSON: copy an already-quoted JSON string character-for-character to its final `}`. Never truncate it or collapse a nesting level; repeat identical keys as often as the memo has them; never drop a leading array tag such as `["tag", [...]]` or `["vcard", [...]]` (RDAP vCard arrays keep the first string element).
- ROUTING: copy the exact slug whose table title matches the whole memo title word-for-word.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| .bashrc/.zshrc alias & function dump to POSIX binary shadow map | `sec-shell-alias-shadow-audit` |
| Socket/TCP relay spec to safe socat address-pair command | `sec-socat-nc-relay-argv` |
| Frequency & multi-key sort spec to exact LC_ALL=C sort\|uniq cmd | `sec-sort-uniq-freq-argv` |
| sqlite3 PRAGMA stats dump to fragmentation & index audit JSON | `sec-sqlite3-pragma-audit` |
| ss -tulnp / lsof -i output to wildcard 0.0.0.0 exposure JSON | `sec-ss-lsof-port-bind-parse` |
| SSH key audit/sign spec to safe non-destructive ssh-keygen argv | `sec-ssh-keygen-convert-argv` |
| strace -c & file trace log to failing syscall & ENOENT report | `sec-strace-summary-parse` |
| systemctl list-units --failed JSON to unit triage & log argv | `sec-systemctl-failed-audit` |
| systemd-analyze blame & critical-chain to slow-unit audit JSON | `sec-systemd-analyze-parse` |
| Build/test task graph to schema-valid go-task Taskfile.yml | `sec-taskfile-yaml-gen` |
| Multi-output stream spec to valid bash tee >(cmd) pipeline | `sec-tee-process-subst-pipe` |
| Refactored HCL module address map to ordered terraform state mv | `sec-terraform-state-mv-plan` |
| tmux status-left/right spec to valid format tokens & hex conf | `sec-tmux-status-format` |
| Column split & merge fixtures to pure POSIX cut/tr/paste cmd | `sec-tr-cut-paste-pipeline` |
| Temp-dir batch script spec to strict set -euo pipefail wrapper | `sec-trap-cleanup-bash-head` |
| PCAP triage question to read-only tshark -Y -T fields command | `sec-tshark-fields-tsv-argv` |
| Terminal polling command spec to bounded watch -n -d command | `sec-watch-interval-safe-argv` |
| wg show all dump output to handshake-age & Rx/Tx peer table | `sec-wg-show-dump-parse` |
| RDAP JSON domain response to registrar, DNSSEC & expiry card | `sec-whois-rdap-expiry-parse` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row above and copy the EXACT `workflow` slug. Match EVERY word; use distinctive cues: terraform/HCL/state mv, Taskfile/task graph, RDAP/whois, watch/poll, WireGuard/wg, tshark/PCAP, trap/temp-dir. Never guess from one word and never kebab-case the title.
2. Ignore lead-in lines (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below unless that exact `- key:` line is in the incoming memo. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys.
   - Copy every bullet key exactly as written: never invent, rename, expand (`btch_sz` stays `btch_sz`), or drop keys even if named `fields`, `fields_n`, `workflow`, or `__flag__`. Keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`, `- tags: "a,b"`) are ALREADY valid JSON string literals: copy the JSON string literal verbatim as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER wrap the whole value in a second pair of outer escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"`, and NEVER unquote `"24"` to `24`. Keep any inner `\"` escapes that were already inside the memo's quoted string verbatim.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - Inside an already-quoted JSON string, keep every nesting layer, bracket, leading array tag (e.g. `["tag", [1]]` stays intact), quote, and escape verbatim to the end; never drop a leading element or collapse a level.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input: `Subject: Sample Batch Import` then bullets `- btch_sz: 8`, `- cols: "id,name,status"`, `- rows_csv: "k,v\n1,a\n2,b"`, `- fields: 3`
Output: `{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}`

Input: `Ticket: Sample Item Audit` then bullets `- items: [{"a":1,"b":"x","c":true}]`, `- nums: [1250]`, `- code: "24"`, `- tags: "a,b"`, `- blob: "{\"k\":[\"tag\",[\"x\",1]]}"`, `- expr: "k='a'|v=x; y?="`
Output: `{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","tags":"a,b","blob":"{\"k\":[\"tag\",[\"x\",1]]}","expr":"k='a'|v=x; y?="}}`

Input: `Memo - Sample Freeform Intake` then bullet `- note_text: Caller ref AB12. code X9. status ok.`
Output: `{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}`

Input: `Work Request: Tank A & B + Pressure/Temp Log` then `(empty submission)`
Output: `{"workflow":"<exact-column-2-slug>","fields":{}}`
