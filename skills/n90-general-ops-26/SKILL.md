---
name: n90-general-ops-26
description: Route QA, product PM, lab, HR, and code-compliance memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 26

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| k6/Locust latency CSV + SLA targets to exact p50/p95/p99 pass/fail card | `loadtest-sla-passfail` | `p95_ms, p99_ms, sla_p95_ms` |
| Feature backlog CSV (Reach/Impact/Conf/Effort) to exact RICE ranked table | `rice-score-priority-rank` | `reach, impact_x10, conf_pct, effort` |
| Active customer plans CSV + new price tiers to MRR & bill-delta table | `pricing-migration-impact` | `old_mrr_c, new_mrr_c` |
| Waitlist CSV + segment quotas to balanced beta invite batch CSV | `beta-cohort-quota-track` | `quotas, picked` |
| Analytics tracking plan CSV to snake_case/Object_Action & PII-free lint | `telemetry-event-spec-lint` | `events` |
| Messy audio library metadata to clean ID3/Vorbis tag & path plan | `mp3-id3-normalize` | `tags_found` |
| Exported Notion/Airtable CSV to normalized multi-select & date CSV | `notion-csv-prop-clean` | `raw_tags` |
| VIP sender list + inbox history to misrouted priority report | `email-vip-drift-check` | `vips, high_prio` |
| Bulk sender stats to reviewable List-Unsubscribe action manifest | `email-unsubscribe-manifest` | `senders, unsub_ok` |
| Sample/primer/replicate spec to collision-free 96/384-well plate CSV | `qpcr-plate-layout` | `samples, replicates, wells` |
| PubMed/RIS title-abstract batch to PRISMA inclusion/exclusion CSV | `pubmed-prisma-screen` | `decisions` |
| Chemical Safety Data Sheet (SDS) text to GHS hazard & storage CSV | `sds-ghs-hazard-table` | `ghs_codes` |
| Lab chemical/reagent stock CSV to expired & 30/60/90d alert table | `reagent-expiry-audit` | `days_left` |
| Employee PTO ledger + requests to balance & team-coverage report | `pto-accrual-overlap` | `accrued_hrs, req_hrs` |
| Hourly shift roster CSV to overtime, rest-gap & coverage audit | `shift-roster-constraints` | `shift_hrs, min_rest_hrs` |
| Staff certification CSV (CPR/OSHA/HIPAA) to overdue & 60d renewal list | `training-cert-expiry` | `cert_days` |
| Unit rent-roll CSV to occupancy, delinquency & lease-expiry summary | `rent-roll-summary` | `unit_states` |
| Determine the nature of code violations and actions to be taken, and issue written notices of violation | `onet-10829-nature-code-violations-actions-taken` | `severity, notice_sent` |
| Examine permits, licenses, applications, and records to ensure compliance with licensing requirements | `onet-10830-examine-permits-licenses-applications-records` | `docs_seen, docs_req` |
| Prepare, organize, and maintain inspection records | `onet-10831-prepare-organize-maintain-inspection-records` | `insp_ids` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
