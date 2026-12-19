---
name: gov-edu-classroom-cap-ada-fit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Course section requests + building room inventory to conflict-free room grid | `gov-edu-classroom-cap-ada-fit` |
| Graduating senior audit CSV to diploma name, Latin-honors cord & seat manifest | `gov-edu-commencement-honors-roll` |
| Study-guide concept dependency CSV to cycle-free topological study order JSON | `gov-edu-concept-graph-dag-check` |
| Conference abstract draft + submission rules to word/char cap & blind-leak QA | `gov-edu-conf-abstract-blind-lint` |
| Study-abroad consortium budget + home/host bills to financial-aid disbursement | `gov-edu-consortium-aid-disburse` |
| PhD/MS defense form, committee roster & notice date to grad-school clearance | `gov-edu-dissertation-defense-chk` |
| Academic term census & tuition-refund schedule (100/75/50/25%) to deadline .ics | `gov-edu-drop-add-refund-ics` |
| High-school + dual-enrollment college schedule to state max combined load audit | `gov-edu-dual-enroll-load-cap` |
| Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping | `gov-edu-ects-us-credit-convert` |
| Faculty/staff Personnel Activity Report (PAR) CSV to 100% FTE & cost-share audit | `gov-edu-effort-par-100pct-audit` |
| Research international travel & foreign-collaborator log to EAR/ITAR screening | `gov-edu-export-control-travel-log` |
| Raw LMS scores + bonus items CSV to capped extra-credit ceiling reconciliation | `gov-edu-extra-credit-cap-audit` |
| Faculty teaching roster CSV (credits, enrollment, releases) to overload stipend | `gov-edu-faculty-load-overload-pay` |
| FAFSA SAI, Cost of Attendance (COA) & outside aid to federal financial need | `gov-edu-fafsa-sai-coa-need-math` |
| Investigator Significant Financial Interest (SFI) CSV to PHS $5k FCOI gate | `gov-edu-fcoi-5k-disclosure-audit` |
| IRB approved-protocol registry CSV to exempt/expedited/full category & expiry .ics | `gov-edu-irb-continuing-review-ics` |
| Department textbook adoption CSV to ISBN-13 check-digit & HEOA OER price audit | `gov-edu-isbn13-oer-booklist-qa` |
| Joint Services Transcript (JST) ACE recommendations to degree credit mapping | `gov-edu-jst-ace-military-credit` |
| Dichotomous/polytomous exam response matrix CSV to KR-20 & Cronbach alpha | `gov-edu-kr20-cronbach-alpha` |
| Assignment submission timestamps + slip-day bank policy to adjusted grade CSV | `gov-edu-late-grace-bank-penalty` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Research international travel & foreign-collaborator log to EAR/ITAR screening
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"gov-edu-export-control-travel-log","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Assignment submission timestamps + slip-day bank policy to adjusted grade CSV
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"gov-edu-late-grace-bank-penalty","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Course section requests + building room inventory to conflict-free room grid
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"gov-edu-classroom-cap-ada-fit","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
