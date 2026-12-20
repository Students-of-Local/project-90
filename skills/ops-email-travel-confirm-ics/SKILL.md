---
name: ops-email-travel-confirm-ics
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare or direct preparation of financial statements, business activity reports, financial position forecasts | `onet-8856-prepare-direct-preparation-financial-statements` |
| Maintain current knowledge of organizational policies and procedures, federal and state policies and directives | `onet-8859-maintain-current-knowledge-organizational-policies` |
| Conduct or coordinate audits of company accounts and financial transactions to ensure compliance | `onet-8860-conduct-coordinate-audits-company-accounts` |
| Receive, record, and authorize requests for disbursements in accordance with company policies and procedures | `onet-8861-receive-record-authorize-requests-disbursements` |
| Monitor and evaluate the performance of accounting and other financial staff | `onet-8863-monitor-evaluate-performance-accounting-financial` |
| Develop internal control policies, guidelines, and procedures for activities | `onet-8866-develop-internal-control-policies-guidelines` |
| Analyze the financial details of past, present | `onet-8867-analyze-financial-details-past-present` |
| Compute, withhold, and account for all payroll deductions | `onet-8873-compute-withhold-account-payroll-deductions` |
| Perform tax planning work | `onet-8874-perform-tax-planning` |
| Determine depreciation rates to apply to capitalized items and advise management | `onet-8875-depreciation-rates-apply-capitalized-advise` |
| Prepare budgets and approve budget expenditures | `onet-9-prepare-budgets-approve-budget-expenditures` |
| Conduct special studies to develop and establish standard hour and related cost data or to reduce cost | `onet-91-conduct-special-studies-develop-establish` |
| Airline, rail & hotel confirmation emails to TZ-exact .ics itinerary | `ops-email-travel-confirm-ics` |
| Marketing email HTML + brand registry to CAN-SPAM footer & link audit | `ops-email-unsubscribe-compliance` |
| Bulk email headers dump to RFC 8058 one-click vs mailto unsubscribe table | `ops-email-unsubscribe-rfc8058` |
| LIN 2.x LDF frame IDs, byte lengths & schedule slots to bus load audit | `sw-fw-lin-bus-frame-sched-audit` |
| WS2812/SK6812 LED count, bpp & SPI/PWM clock to DMA RAM & max FPS | `sw-fw-neopixel-dma-buffer-calc` |
| GPS GGA/RMC fields to valid NMEA-0183 sentences & XOR checksum suite | `sw-fw-nmea0183-checksum-vectors` |
| NTC thermistor R25/Beta + pullup + ADC bits to C int16 LUT & max error | `sw-fw-ntc-steinhart-lut-gen` |
| Optocoupler min CTR %, aging derate, LED If & pullup to saturation proof | `sw-fw-optocoupler-ctr-margin` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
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
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}

Input:
Example Intake: Pressure + Temp/Flow/Valve Calibration Table
Reference parameters:
- psi_in: 45

Output:
{"workflow":"<matching-workflow-slug>","fields":{"psi_in":45}}
