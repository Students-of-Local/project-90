---
name: sec-kubectl-jsonpath-argv
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Kubernetes cluster query to read-only kubectl jsonpath command | `sec-kubectl-jsonpath-argv` |
| kubectl top pods + limits YAML to CPU/Mem utilization ratio | `sec-kubectl-top-ratio-parse` |
| Rotated .log/.gz/.zst file tree to chronological search pipeline | `sec-log-grep-zgrep-pipeline` |
| Volume snapshot & trim inspection spec to read-only CLI script | `sec-lvm-zfs-cli-dryrun` |
| GNU Makefile to tab check, .DELETE_ON_ERROR & cycle audit | `sec-makefile-dep-graph-lint` |
| meson.options & subprojects/*.wrap to option & hash lint | `sec-meson-build-options-lint` |
| mtr --json / traceroute dump to hop-loss & latency spike JSON | `sec-mtr-traceroute-parse` |
| Authorized CIDR port check spec to bounded read-only nmap argv | `sec-nmap-safe-discovery-argv` |
| Structured table transform spec to verified Nushell pipeline | `sec-nushell-table-pipeline` |
| TLS handshake debug target to openssl s_client verification cmd | `sec-openssl-sclient-verify` |
| Document conversion spec to safe pandoc argv & metadata flags | `sec-pandoc-cli-convert-argv` |
| Batch file-op spec to null-safe xargs -0 / GNU parallel argv | `sec-parallel-xargs-safe-argv` |
| Multi-line block text transform to verified perl -0777 -pe cmd | `sec-perl-oneliner-regex` |
| Postgres dump/restore spec to safe pg_dump & pg_restore argv | `sec-pg-dump-restore-argv` |
| #!/bin/sh script to bashism detection & POSIX dash rewrite | `sec-posix-sh-checkbashisms` |
| Staged-file linter spec to null-safe git pre-commit hook | `sec-pre-commit-hook-bash` |
| ps aux / ps -eo output to per-binary & user RSS MiB rollup | `sec-ps-top-rss-rollup` |
| Cloud/local sync verify spec to dry-run rclone check/sync argv | `sec-rclone-bisync-check-argv` |
| Background worker command list to idempotent tmux launcher | `sec-screen-tmux-session-plan` |
| GNU-specific shell script to macOS BSD & Linux portable patch | `sec-sed-bsd-gnu-portability` |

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
