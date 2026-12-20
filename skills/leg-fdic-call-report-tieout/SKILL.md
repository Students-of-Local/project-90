---
name: leg-fdic-call-report-tieout
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Bank FFIEC 031/041 Call Report Schedule RC/RI CSV to balance-sheet tie | `leg-fdic-call-report-tieout` |
| FEC Form 3/3X donor receipts CSV to $200 itemization & cycle-cap audit | `leg-fec-pac-limit-itemize-qa` |
| FedRAMP monthly POA&M CSV to 30d/90d/180d overdue & deviation report | `leg-fedramp-poam-aging-audit` |
| FedRAMP SSP CIS table vs Customer Responsibility Matrix to orphan check | `leg-fedramp-ssp-crm-parity` |
| Federal Register proposed-rule metadata JSON to comment deadline .ics | `leg-fedreg-comment-window-ics` |
| M&A deal consideration + party revenue/assets to HSR filing & 30d .ics | `leg-hsr-size-of-tx-threshold` |
| Public housing waitlist & voucher lease-up CSV to HUD 120d port & audit | `leg-hud-fair-housing-affh-csv` |
| Municipal joint-powers agreement + population table to exact member shares | `leg-interlocal-jpa-cost-split` |
| ITC Section 337 investigation notice to target date, 100d & bond JSON | `leg-itc-sec337-target-schedule` |
| Enacted state bills log CSV to constitutional effective-date calendar | `leg-legislative-effective-cal` |
| Corporate subsidiary tree + GLEIF LEI JSON to annual renewal & Level 2 | `leg-lei-gleif-level2-audit` |
| Executive/legislative official gift & meal log CSV to statutory limit QA | `leg-lobbyist-gift-threshold` |
| WIPO Madrid Protocol IR portfolio CSV to 5-year basic-mark risk audit | `leg-madrid-mm2-central-attack` |
| Medicaid/MA prior-authorization queue CSV to CMS 72h urgent / 7d standard | `leg-medicaid-cms-prior-auth` |
| Tax-exempt bond proceeds & investment yield CSV to IRS 5yr rebate calc | `leg-muni-bond-arbitrage-rebate` |
| Code enforcement inspection & cure-notice CSV to daily fine accrual JSON | `leg-muni-code-violation-fines` |
| Criminal/traffic docket arrest, arraignment & continuance CSV to speedy clock | `leg-muni-court-speedy-trial` |
| Municipal water/sewer/assessment balances CSV to closing payoff cert | `leg-muni-lien-payoff-cert` |
| Public bid award notice log to statutory debrief & protest cutoff .ics | `leg-muni-procurement-protest` |
| Municipal TIF tax-increment receipts + debt service CSV to covenant ratio | `leg-muni-tif-coverage-ratio` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words from the title line into fields!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"req":"^1.2.0","tag":"d4"}}

Input:
Ticket: Sample Table Import
Incoming operational details below:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Memo - Sample Spec Audit
Recorded parameters from intake:
- site: s1
- code: "24"
- cfg_yaml: "k='a'|v=x; k='b'|v=y?="
- nums: [1250]
- win: 90

Output:
{"workflow":"<exact-column-2-slug>","fields":{"site":"s1","code":"24","cfg_yaml":"k='a'|v=x; k='b'|v=y?=","nums":[1250],"win":90}}

Input:
Work Request: Pressure + Temp/Flow/Valve Calibration Table
Submitted values for verification:
- psi_in: 45

Output:
{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}
