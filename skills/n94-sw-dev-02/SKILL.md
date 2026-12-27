---
name: n94-sw-dev-02
description: Route fzf, gh run/api, gpg verify, helm atomic, hyperfine, vipsthumbnail, watchexec, ip route, iperf3, justfile, perf stat, SQLite import, JSON Schema, Go struct, SQL DDL, lint fix, Makefile, mock fixture, and npm exports memos to 1 of 20 deterministic workflows.
---

# N94 Sw Dev 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| fzf preview & bind script to shell-injection-safe quoting diff | `sec-fzf-preview-cmd-safe` |
| Failed CI run inspection spec to gh run view log filter script | `sec-gh-actions-rerun-audit` |
| GitHub API audit question to read-only gh api/pr --jq command | `sec-gh-cli-jq-query-argv` |
| Release artifact + .asc + key fingerprint to gpg --verify cmd | `sec-gpg-detach-verify-argv` |
| Helm chart release upgrade spec to safe diff & atomic argv | `sec-helm-diff-upgrade-argv` |
| CLI performance comparison spec to verified hyperfine argv | `sec-hyperfine-bench-argv` |
| Image resize & EXIF-strip spec to safe vipsthumbnail/magick cmd | `sec-imagemagick-vips-argv` |
| Local rebuild watcher spec to watchexec/entr exclude & debounce | `sec-inotify-fswatch-debounce` |
| Linux ip -j addr & ip -j route JSON to interface & route card | `sec-ip-route-addr-parse` |
| iperf3 -J JSON test result to Gbps, jitter & retransmit card | `sec-iperf3-json-summary` |
| Project dev command matrix to valid justfile with doc comments | `sec-justfile-recipe-gen` |
| Linux perf stat CSV output to IPC, cache-miss & branch card | `sec-perf-stat-flame-parse` |
| CSV headers & sample rows to typed SQLite CREATE TABLE + .import script | `sqlite-cli-import-sql` |
| Generate JSON Schema from sample payloads | `json-schema-from-sample` |
| Sample JSON payloads to compiling Go structs with json tags | `json-to-go-struct-gen` |
| Sample JSONL records to normalized SQLite/Postgres CREATE TABLE DDL | `json-to-sql-ddl-gen` |
| Targeted minimal patch for single lint rule | `lint-fix-explain` |
| Project command list to clean GNU Makefile with .PHONY | `makefile-targets-gen` |
| JSON Schema to deterministic boundary & valid test fixtures | `mock-fixture-gen` |
| package.json exports/main/types/files to ESM+CJS dual-package lint | `npm-package-exports-lint` |

## Extraction Rules

1. Match the ENTIRE memo title (every word, not just the prefix) after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug. Disambiguation: `Generate JSON Schema` -> `json-schema-from-sample`; `JSON Schema to ... fixtures` -> `mock-fixture-gen`; `Sample JSON ... Go structs` -> `json-to-go-struct-gen`; `Sample JSONL ... SQLite/Postgres` -> `json-to-sql-ddl-gen`; `CSV headers ... SQLite` -> `sqlite-cli-import-sql`.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
