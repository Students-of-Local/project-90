---
name: n94-general-ops-05
description: Route git submodule/pipeline/mirror/word-diff, alert fatigue, backup RPO, nginx redirects, CI Pareto, oncall gap, release SHA256, renovate, rsyslog, sar/vmstat, skopeo, SQLite WAL, supervisord, systemd mount, Thanos, Vector, and ZFS vdev memos to 1 of 20 deterministic workflows.
---

# N94 General Ops 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| .gitmodules & ls-tree to submodule drift audit JSON | `submodule-pin-audit` |
| bitbucket-pipelines.yml to step image, cache & branch-trigger audit | `sw-git-bitbucket-pipeline-lint` |
| Primary vs mirror ls-remote ref tables to missing/diverged ref report | `sw-git-mirror-sync-check` |
| git diff --word-diff=porcelain docs diff to net terminology change CSV | `sw-git-word-diff-prose-audit` |
| PagerDuty/Opsgenie 30-day alert CSV to auto-resolved & flaky-alert Pareto | `alert-fatigue-noise-audit` |
| Backup job logs CSV + RPO/RTO targets to compliance & gap-window JSON | `db-backup-rpo-rto-audit` |
| URL redirect CSV to verified Nginx/Caddy rules | `nginx-redirect-rules` |
| CI workflow job timing CSV to runner-minute Pareto breakdown | `sec-ci-minutes-pareto` |
| On-call roster shifts JSON/CSV to 24/7 coverage & equity audit | `sec-pagerduty-oncall-gap` |
| Release SHA256SUMS + binary file list to completeness check | `sec-release-checksum-verify` |
| renovate.json to automerge guardrails & cron schedule lint | `sec-renovate-json-validate` |
| rsyslog / syslog-ng config to TLS forwarding & disk-queue lint | `sec-rsyslog-syslogng-lint` |
| vmstat / iostat / mpstat CSV dump to CPU/IO bottleneck report | `sec-sar-vmstat-bottleneck` |
| Airgap image mirror list to skopeo/crane sync YAML manifest | `sec-skopeo-mirror-manifest` |
| SQLite PRAGMA stats & WAL sizes to checkpoint & vacuum plan | `sec-sqlite-wal-checkpoint` |
| supervisord.conf programs to log-rotation & restart lint | `sec-supervisord-conf-lint` |
| NFS/CIFS/disk mount spec to escaped systemd .mount & .automount | `sec-systemd-mount-unit` |
| Thanos/Mimir compaction YAML to downsampling retention audit | `sec-thanos-ruler-retention` |
| Vector vector.toml to acyclic DAG & sink connectivity audit | `sec-vector-toml-pipeline` |
| Disk inventory (/dev/disk/by-id) to balanced ZFS vdev layout | `sec-zfs-pool-vdev-plan` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
