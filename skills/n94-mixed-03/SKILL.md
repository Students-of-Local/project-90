---
name: n94-mixed-03
description: N94 Mixed 03
---

# N94 Mixed 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| Prose SOP/runbook Markdown to numbered role-owner verification CSV | `ops-sop-markdown-to-checklist` | `steps` |
| Customer account CSV to canonicalized duplicate-entity review cluster CSV | `ops-spreadsheet-dup-fuzzy-rows` | `names` |
| Vendor master CSV + AP payout totals to W-9 & $600 1099-NEC audit | `ops-vendor-w9-tin-format-qa` | `payout, has_w9` |
| Campus/building permit CSV to lot-capacity & duplicate-plate audit | `parking-permit-roster-qa` | `plates, cap` |
| Project risk notes to Likelihood x Impact (1-5) scored register CSV | `project-risk-register-csv` | `like, impact` |
| Country holiday calendar + date ranges to exact business-day count CSV | `quarterly-holiday-bizdays` | `weekdays, holidays` |
| Slide deck prose numbers vs source CSV to exact figure-parity audit | `slide-chart-number-audit` | `slide_n, csv_n` |
| Multi-section financial table CSV to verified subtotal & grand-total audit | `spreadsheet-subtotal-verify` | `parts, reported` |
| Multi-response survey CSV to canonicalized categorical & 'Other' bucket CSV | `survey-open-text-dedupe` | `vals, known` |
| Mixed-unit column CSV (kg/lbs, cm/in, MB/GB) to single canonical unit CSV | `table-unit-column-norm` | `val, unit` |
| Submitted employee expense report CSV + policy caps to exception list | `travel-expense-policy-qa` | `amt, cap` |
| Account emails & contracts to unified Vendor-Owner-Support-Renewal CSV | `vendor-contact-matrix` | `vendor, email` |
| Monitor systems for intrusions or denial of service attacks, and report security breaches to appropriate personnel | `onet-14734-monitor-intrusions-denial-service-attacks` | `rps, limit` |
| Test issues such as system integration, performance | `onet-14750-test-issues-integration-performance-security` | `tests_n, pass_n` |
| Review sustainability program objectives, progress, or status to ensure compliance with policies, standards | `onet-15374-review-sustainability-program-objectives-progress` | `target_pct, actual_pct` |
| OCI image digest + Cosign bundle JSON to Rekor identity audit | `sec-docker-cosign-verify` | `digest, issuer` |
| Vehicle odometer & last-service CSV to overdue PM & DOT inspection list | `fleet-pm-maintenance-due` | `odo, last_pm, interval` |
| Diagram supply chain models to help facilitate discussions with customers | `onet-15681-diagram-supply-chain-models-help` | `nodes` |
| Prepare graphs, charts, diagrams, or other aids to illustrate observations or conclusions | `onet-8645-prepare-graphs-charts-diagrams-aids` | `series` |
| CSS stylesheets to oversized inline data:image URI bundle bloat audit | `sw-ui-css-data-uri-bloat-scan` | `uri_kb, cap_kb` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO inner backslash quotes and NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
