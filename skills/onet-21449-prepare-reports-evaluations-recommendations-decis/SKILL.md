---
name: onet-21449-prepare-reports-evaluations-recommendations-decis
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Prepare reports of activities, evaluations, recommendations, or decisions | `onet-21449-prepare-reports-evaluations-recommendations-decis` |
| Report law or regulation violations to appropriate boards or agencies | `onet-21450-report-law-regulation-violations-boards` |
| Issue licenses to individuals meeting standards | `onet-21452-issue-licenses-individuals-meeting-standards` |
| Collect fees for licenses | `onet-21453-collect-fees-licenses` |
| Prepare correspondence to inform concerned parties of licensing decisions or appeals processes | `onet-21457-prepare-correspondence-inform-concerned-parties` |
| Conduct network and security system audits, using established criteria | `onet-21746-conduct-network-security-audits-established` |
| Develop security penetration testing processes | `onet-21752-develop-security-penetration-testing-wireless` |
| Prepare and submit reports describing the results of security fixes | `onet-21762-prepare-submit-reports-describing-results` |
| Monitor current reports of computer viruses to determine when to update virus protection systems | `onet-5316-monitor-current-reports-computer-viruses` |
| Monitor use of data files and regulate access to safeguard information in computer files | `onet-5319-monitor-use-data-files-regulate` |
| Perform risk assessments and execute tests of data processing system | `onet-5320-perform-risk-assessments-execute-tests` |
| Document computer security and emergency measures policies, procedures, and tests | `onet-5322-document-computer-security-emergency-measures` |
| Develop or implement policies, standards, or procedures for the architectural, scientific | `onet-7211-develop-implement-policies-standards-architectural` |
| Develop and implement records management program for filing, protection, and retrieval of records | `onet-7279-develop-implement-records-management-program` |
| Prepare manuals and train workers in use of new forms, reports, procedures or equipment | `onet-7283-prepare-manuals-train-use-new` |
| Design, analyze, and decipher encryption systems designed to transmit military, political, financial | `onet-7375-design-analyze-decipher-encryption-designed` |
| Analyze and modify compensation and benefits policies to establish competitive programs and ensure compliance | `onet-988-analyze-modify-compensation-benefits-policies` |
| Raw text/logs to deterministically PII-redacted output + audit map | `pii-text-redactor` |
| npm/cargo/pip audit JSON to actionable upgrade plan | `pkg-advisory-triage` |
| Multi-scanner SARIF reports to deduplicated triage queue | `sarif-findings-dedupe` |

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
