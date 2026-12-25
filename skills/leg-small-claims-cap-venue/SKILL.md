---
name: leg-small-claims-cap-venue
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Small-claims intake batch CSV + state limit table to cap & venue audit | `leg-small-claims-cap-venue` |
| Registered agent resignation notices CSV to 31-day state lapse alert | `leg-sos-agent-resignation-sla` |
| SSA disability denial dates CSV to 60-day + 5-day mail presumption .ics | `leg-ssa-appeals-60plus5-calc` |
| Subsidiary balance sheet, revenue & FTE CSV to EU/UK statutory audit gate | `leg-stat-audit-size-threshold` |
| Nonprofit/charity state financial threshold matrix to audited-FS trigger | `leg-state-benefit-report-audit` |
| Nonprofit fundraising states CSV + gross revenue to URS & audit gate | `leg-state-charitable-reg-audit` |
| Entity corporate annual report fees & late-penalty CSV to 50-state tie | `leg-state-charity-annual-audit` |
| State court e-filing rejection logs & IFP fee waivers to cure checklist | `leg-state-efiling-ifp-triage` |
| Franchise registration states + FDD delivery log CSV to 14-day rule QA | `leg-state-franchise-reg-14d` |
| Grant expenditure + in-kind match ledger CSV to 25% match-ratio tie-out | `leg-state-grant-match-verify` |
| Regulated batch transfer manifests CSV vs state track-trace export diff | `leg-state-seed-to-sale-audit` |
| State/local cloud RFP contract to FedRAMP/StateRAMP ATO & continuous audit | `leg-stateramp-ato-clause-check` |
| Subaward execution ledger CSV to FFATA >=$30k next-month-end filing .ics | `leg-subaward-ffata-reporting` |
| Municipal board meeting packet & timestamp log to Sunshine Act 72h audit | `leg-sunshine-open-meetings-chk` |
| IRS Notice of Deficiency mailing dates to 90d/150d Tax Court petition | `leg-tax-court-90day-petition` |
| UK subsidiary PSC register & shareholdings CSV to CS01 Confirmation audit | `leg-uk-companies-house-cs01` |
| UK Modern Slavery / CA Transparency Act PDF metadata to board & link QA | `leg-uk-modern-slavery-stmt` |
| Stale check & credit-balance ledger CSV to state escheat dormancy & due | `leg-unclaimed-escheat-dormancy` |
| Copyright infringement takedown log CSV to 512(c)(3) 6-element valid QA | `leg-usco-dmca-takedown-stat` |
| Photo/short-online-literary batch manifest CSV to USCO Group Reg limits | `leg-usco-group-reg-eligibility` |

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
