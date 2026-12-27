---
name: n94-general-ops-03
description: N94 General Ops 03
---

# N94 General Ops 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| OpenSearch/Elastic daily GB & retention to shard & heap plan | `sec-elastic-shard-sizing` | `daily_gb, ret_days` |
| Fly.io fly.toml to internal_port, healthcheck & scale bounds | `sec-fly-toml-config-lint` | `int_port, has_hc` |
| Pod requests + VM machine types to bin-packed node-pool plan | `sec-gcp-gke-nodepool-binpack` | `pod_cpu, node_cpu` |
| GCP Organization Policy YAML bundle to baseline security audit | `sec-gcp-org-policy-audit` | `policies, enforced` |
| Discord/Forum moderation log CSV to rule-code & action-count summary | `community-mod-log-rollup` | `actions, rule_code` |
| Speaker & cue list to minute-exact Run of Show schedule CSV | `event-run-of-show` | `durs_min, buffer_min` |
| Raw ranked-choice or multi-vote poll CSV to verified tally JSON | `poll-results-tally` | `votes, quorum` |
| Raw RSVP replies/CSV to exact attendance & dietary count table | `rsvp-headcount-rollup` | `yes_cnt, diet_list` |
| Support ticket queue routing & severity | `support-routing` | `sev, area` |
| Concrete batch & 7/28-day cylinder break PSI CSV to ACI 318 strength audit | `mfg-concrete-cylinder-aci318-qa` | `spec_psi, avg_psi` |
| Dwelling/commercial connected loads CSV to NEC Article 220 demand amperes | `mfg-nec220-service-demand-load` | `va_total, volts` |
| Construction RFI register CSV to architect SLA overdue & critical-path log | `mfg-rfi-aging-cost-impact-log` | `open_days, sla_days` |
| Annual RPZ/DCVA backflow assembly differential-gauge CSV to pass/fail audit | `mfg-rpz-backflow-test-log-qa` | `diff_psi, asm_type` |
| Issue permits for construction, relocation, demolition, or occupancy | `onet-875-issue-permits-construction-relocation-demolition` | `permit_type, fee_usd` |
| Monitor installation of plumbing, wiring, equipment | `onet-878-monitor-installation-plumbing-wiring-equipment` | `trade, pass_chk` |
| Examine work orders and converse with equipment operators to detect equipment problems and | `onet-883-examine-orders-converse-equipment-detect` | `wo_id, fault_code` |
| Maintain equipment logs that record performance problems, repairs, calibrations, or tests | `onet-892-maintain-equipment-logs-record-performance` | `unit_id, status_tag` |
| Maintain archive of images, photos, or previous work products | `onet-15228-maintain-archive-images-photos-previous` | `asset_cnt, tagged` |
| Create two-dimensional and three-dimensional images depicting objects in motion or illustrating a process | `onet-6883-create-two-dimensional-three-dimensional` | `dim_mode, frames` |
| Docs Markdown image refs vs assets directory to broken & orphan asset list | `ops-docs-image-orphan-unused` | `refs, assets` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Disambiguation (shared suffixes)

- **RSVP / attendance / dietary** -> `rsvp-headcount-rollup` (`yes_cnt`, `diet_list`) — NEVER `poll-results-tally`!
- **ranked-choice / multi-vote poll** -> `poll-results-tally` (`votes`, `quorum`) — only when title says `poll`.
