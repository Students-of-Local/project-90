---
name: n91-cloud-sec-03
description: Route SRE runbook, backup audit, CLI data-pipeline & git-ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 Cloud Sec 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| SRE runbook Markdown bash blocks to destructive-command audit | `sec-runbook-command-lint` |
| Deploy schedule CSV + blackout windows to freeze-conflict list | `sec-change-freeze-calendar` |
| restic snapshots & stats JSON to stale-host & size audit | `sec-restic-repo-stats-audit` |
| Velero Schedule & BackupStorageLocation YAML to TTL & cron lint | `sec-velero-backup-schedule` |
| systemd-resolved resolved.conf to DoT, DNSSEC & fallback lint | `sec-systemd-resolved-lint` |
| Traefik / Caddy JSON access logs to per-route p99 & 5xx card | `sec-traefik-accesslog-p99` |
| NDJSON event stream spec to streaming jq -c aggregation filter | `sec-jq-ndjson-rollup` |
| Nested JSON fixture + target values to exact jq/gron path query | `sec-jless-gron-path-extract` |
| Multi-CSV join & filter spec to verified qsv/xsv CLI pipeline | `sec-xsv-qsv-csv-pipeline` |
| Tabular CSV/JSONL transform spec to verified Miller mlr chain | `sec-miller-mlr-transform` |
| Parquet/CSV paths + query goal to read-only duckdb CLI command | `sec-duckdb-cli-parquet-sql` |
| Encoding & CRLF spec to safe iconv/dos2unix conversion plan | `sec-iconv-bom-lineend-fix` |
| Large CSV/log split spec to header-preserving split/awk argv | `sec-split-csplit-chunk-argv` |
| HTML fixture + target fields to verified htmlq/pup CSS selector | `sec-htmlq-pup-selector` |
| Shell arithmetic spec to scale-verified bc -l / awk expression | `sec-bc-dc-awk-fixed-math` |
| Repo history query spec to exact git log --format & filter argv | `sec-git-log-format-argv` |
| Branch divergence spec to safe git rev-list ahead/behind cmd | `sec-git-revlist-ahead-behind` |
| Repo path/blob purge spec to dry-run git filter-repo arguments | `sec-git-filter-repo-args` |
| Multi-branch workspace spec to collision-free git worktree cmds | `sec-git-worktree-ops-argv` |
| Regression check command to deterministic git bisect run script | `sec-git-bisect-run-script` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
