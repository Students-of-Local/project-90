---
name: n91-general-ops-12
description: Route web, cloud, science, GIS, and legal-ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N91 General Ops 12 (Web, Cloud, Science & Legal Ops)

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Route freshness table to exact RFC 9111 Cache-Control headers | `http-cache-header-gen` | `max_age_s, is_public` |
| GraphQL query + schema to exact nesting depth & complexity score | `graphql-depth-cost-audit` | `depth, max_depth` |
| Endpoint sunset schedule to RFC 8594 Sunset & Deprecation headers | `api-deprecation-headers` | `days_left, has_link` |
| Workload profile (read-heavy/write-heavy/embedded) to SQLite PRAGMAs | `sqlite-pragma-profile` | `profile` |
| AWS/GCP/Azure CUR billing CSV to service & tag cost-spike JSON | `cloud-bill-anomaly-rollup` | `costs_c, cap_c` |
| Cloud resource inventory CSV to missing-tag (owner/env/cost-center) report | `cloud-tag-compliance-audit` | `tags_seen` |
| Unattached EBS/IP/snapshot CSV to monthly savings dry-run manifest | `idle-cloud-resource-audit` | `item_costs_c` |
| Mixed DMS/DM/UTM survey coordinates to verified WGS84 decimal CSV | `coord-dms-to-decimal` | `deg, min` |
| Resistor/capacitor/inductor specs to cutoff frequency, time-constant & E24 match | `rc-rlc-circuit-calc` | `r_ohm, c_uf` |
| Fluid viscosity, flow rate & pipe ID to velocity, Reynolds & Darcy head-loss | `pipe-flow-reynolds-calc` | `re_num` |
| Municipal/well water lab CSV to EPA MCL/secondary-standard compliance JSON | `water-quality-epa-audit` | `lead_ppb, limit_ppb` |
| Fuel & kWh utility CSV + EPA eGRID factors to exact tCO2e inventory | `ghg-scope12-emissions` | `kwh, factor_g` |
| Calibration standard absorbance CSV to linear regression & unknown conc JSON | `spectroscopy-beer-lambert` | `abs_vals` |
| Withheld email/doc metadata to FRCP 26(b)(5) privilege log CSV | `privilege-log-table` | `doc_ids, priv_basis` |
| Law-firm LEDES/UTBMS time-entry CSV to block-billing & math audit | `legal-billing-utbms-audit` | `hrs_x10, rate_c` |
| LLC/Corp state registrations CSV to annual-report & franchise-tax .ics | `entity-annual-report-ics` | `states` |
| FOIA/public-records filing log CSV to 20-business-day statutory SLA audit | `foia-request-tracker` | `bus_days` |
| Draft HIPAA Business Associate Agreement to 45 CFR 164.504 checklist | `hipaa-baa-clause-check` | `clauses` |
| Topic list + total minutes to exact timeboxed meeting schedule | `meeting-agenda-timebox` | `topic_mins, total_min` |
| Subscription start/cancel CSV to monthly logo & MRR retention table | `cohort-churn-table` | `start_n, end_n` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
