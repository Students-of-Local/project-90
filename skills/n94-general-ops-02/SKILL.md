---
name: n94-general-ops-02
description: Route SQL RLS, cache TTL, CBOR, OpenAPI, board KPI, sponsor ROI, HR vendor SLA/COI, inventory, retainer, SaaS seat true-up, CAD, DynamoDB, quota, RI/SP, and cardinality memos to 1 of 20 workflows.
---

# N94 General Ops 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Multi-tenant table DDL + access matrix to Postgres RLS SQL policies | `sql-rls-policy-gen` |
| Cache key namespace specs + QPS to per-key TTL jitter & stale bounds | `sw-api-cache-stampede-ttl-jitter` |
| CDDL / binary CBOR payload specs to canonical tag & int-key audit | `sw-api-msgpack-cbor-schema-check` |
| OpenAPI 3.1 paths to unique camelCase/snake_case operationId audit | `sw-api-openapi-sdk-operationid` |
| Monthly finance & ops CSVs to verified executive KPI summary JSON | `board-kpi-packet-json` |
| Event spend CSV + attributed pipeline CSV to exact CPL & ROI scorecard | `conference-sponsor-roi` |
| Background screening vendor monthly orders CSV to turnaround & bill QA | `hr-biz-background-vendor-sla` |
| Annual L&D budget ledger + conference/course claims CSV to per-emp cap | `hr-biz-conference-l-and-d-roi` |
| RPO vendor monthly fee + req-fill SLA metrics CSV to penalty/bonus tie | `hr-biz-rpo-recruiter-sla-invoice` |
| Active staffing/consulting vendors + ACORD COI CSV to expiry & WC gate | `hr-biz-vendor-coi-staffing-audit` |
| Stock CSV to reorder purchase list | `inventory-reorder-alert` |
| Monitor operations to ensure that standards for sound and image projection quality are met | `onet-8030-monitor-operations-standards-sound-image` |
| Monthly client retainer cap + time-log CSV to rollover & overage invoice | `retainer-hours-burn-report` |
| Active user CSV vs contracted seat tiers to quarterly true-up invoice | `saas-seat-trueup-calc` |
| Use computer-aided design (CAD) software to prepare or evaluate network diagrams, floor plans | `onet-16067-use-computer-aided-design-cad` |
| Prepare detailed network specifications | `onet-18982-prepare-detailed-network-specifications-diagrams` |
| DynamoDB hourly RCU/WCU CSV to On-Demand vs Provisioned cost | `sec-aws-dynamodb-capacity` |
| Cloud service quota limits vs current usage CSV to >80% alerts | `sec-cloud-quota-headroom` |
| Hourly compute spend CSV + SP/RI rates to optimal $/hr commit | `sec-cloud-ri-savings-plan` |
| Custom metric tag schema CSV to high-cardinality explosion math | `sec-datadog-metric-cardinality` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that exact `workflow` slug (read to the final words of the title).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> JSON string `"a:1|b:2"` with NO inner backslash quotes (NEVER `"\"a:1|b:2\""`, never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`, never drop duplicate items, and never change letter case). Keep empty `""` bullets verbatim: `- k: ""` -> `{"k":""}`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
