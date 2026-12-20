---
name: bates-stamp-index-plan
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Discovery document folder + page counts to gap-free Bates range index | `bates-stamp-index-plan` |
| Numbered contract/bylaw text to broken Section/Exhibit cross-ref audit | `contract-crossref-audit` |
| Contract draft text to undefined & unused Capitalized Term audit JSON | `contract-defined-terms-lint` |
| Triggering filing date + FRCP rule offsets to court-holiday-adjusted .ics | `court-docket-deadlines` |
| Residential lease text to rent & notice schedule | `lease-key-dates` |
| Creative asset prompt/edit provenance log to human-authorship summary | `leg-ai-authorship-human-log` |
| Property deed metes-and-bounds bearings/distances to polygon closure math | `leg-deed-metes-bounds-closure` |
| Full contract text to alphabetical defined-term & section-ref JSON | `leg-defined-term-glossary-sort` |
| Legitimate Interest Assessment text to Purpose, Necessity & Balancing JSON | `leg-lia-three-part-test-audit` |
| Requested liability cap + playbook floors to numeric gap & approval JSON | `leg-liability-cap-deviation` |
| Enterprise software order metrics to standardized license-unit enum JSON | `leg-license-metric-normalize` |
| Delay SLA clause + late delivery days to capped liquidated damages JSON | `leg-liquidated-damages-calc` |
| Subcontractor first-furnish & completion dates to preliminary & lien .ics | `leg-mechanics-lien-notice-ics` |
| Music/stock media sync license text to territory, term & media rights JSON | `leg-media-sync-license-matrix` |
| Most Favored Nation clause text to trigger scope, lookback & audit JSON | `leg-mfn-price-protect-extract` |
| Consumer health app flows + notice text to Washington MHMDA checklist | `leg-mhmda-health-auth-check` |
| Restrictive covenant text to non-solicit duration, scope & carve-out JSON | `leg-nonsolicit-scope-extract` |
| Novation agreement text to assignor, assignee, obligor & release JSON | `leg-novation-assignment-audit` |
| Outside counsel LEDES 1998B lines + OCG rules to disallowed fee audit | `leg-ocg-billing-guidelines-qa` |
| Subcontracting clause text to prior-consent, list & vicarious-liability JSON | `leg-subcontracting-flowdown` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line directly to the single matching `workflow` slug above (jump straight to the matching row; never list non-matching rows). NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`; copy every character verbatim including trailing `=` or `?`.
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
- cfg_yaml: "k=:a|v=x; k=:b|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k=:a|v=x; k=:b|v=y?=","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
