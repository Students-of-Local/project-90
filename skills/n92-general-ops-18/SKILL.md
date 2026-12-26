---
name: n92-general-ops-18
description: Route API key rotation, SQL null trap, EOQ, IFTA, freight, SPC, bend calc, OEE, HACCP, CSA, and spoken voice-log memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N92 General Ops 18

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| API key / IAM access-key metadata CSV to >90d rotation-overdue worklist | `key-rotation-age-audit` |
| SQL query text to NOT IN (nullable) & fan-out JOIN trap audit JSON | `sql-null-join-trap-audit` |
| Unknown CSV table to minimal unique candidate-key & null-rate profile | `csv-primary-key-finder` |
| SKU demand & lead-time CSV to EOQ, safety stock & reorder point table | `eoq-safety-stock-calc` |
| Truck trip mileage & fuel receipt CSV to state-by-state IFTA tax table | `fleet-ifta-fuel-rollup` |
| Carrier invoice CSV vs contracted rate/BOL to overcharge dispute JSON | `freight-invoice-audit` |
| Subgroup measurement CSV to X-bar/R limits, Cp/Cpk & Western Electric flags | `spc-control-chart-audit` |
| Flange dims, thickness, bend radius & K-factor to exact flat-pattern length | `sheet-metal-bend-calc` |
| Shop-floor defect tickets to Pareto defect-code & scrap-cost summary | `ncr-capa-triage-log` |
| Electronics BOM + supplier certs CSV to RoHS/REACH compliance gaps | `rohs-reach-bom-audit` |
| Shift machine run/downtime/good-part CSV to exact OEE scorecard | `oee-production-rollup` |
| Kitchen cooler/hot-hold log CSV to FDA danger-zone (41-135F) audit | `haccp-temp-log-audit` |
| Member share sizes (S/M/L) + weekly crop weights to pack-sheet CSV | `csa-harvest-pack-list` |
| 60-second spoken standup WAV to Yesterday/Today/Blockers JSON | `voice-standup-update` |
| Spoken car maintenance note to odometer, cost & service-log CSV | `voice-car-service-entry` |
| Spoken cooking steps to ordered step-duration timer manifest JSON | `voice-recipe-timers-json` |
| Spoken real-estate showing recap to property pros/cons/defect JSON | `voice-property-showing` |
| Spoken roll-call audio + roster CSV to Present/Absent/Tardy CSV | `voice-attendance-roll` |
| Technician hands-free voice wrap-up to parts, hours & work-order JSON | `voice-field-ticket-log` |
| Spoken new-contact intro memo to RFC 6350 vCard & CRM JSON | `voice-contact-capture` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a|b"`) -> JSON string `"a|b"` with NO inner backslash quotes (never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
