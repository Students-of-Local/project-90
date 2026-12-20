---
name: cookie-banner-consent-map
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Third-party script list to strict consent-category gating config | `cookie-banner-consent-map` |
| Stylesheet CSS to !important & high-specificity selector report | `css-specificity-audit` |
| Design-token JSON to validated CSS custom properties | `css-tokens-from-figma` |
| HTML email template to Outlook/Gmail CSS compatibility checklist | `email-html-inline-audit` |
| Generated icon asset list to minimal modern HTML <head> icon tags | `favicon-head-tags-gen` |
| HTML document to H1-H6 hierarchy & landmark accessibility audit | `html-heading-outline-lint` |
| ICU MessageFormat translation strings to brace & plural syntax audit | `i18n-icu-message-lint` |
| Interactive HTML snippet to tabindex & keyboard-trap audit JSON | `keyboard-focus-audit` |
| Lighthouse JSON report + budgets to pass/fail perf regression card | `lighthouse-budget-audit` |
| Evaluate code to ensure that it is valid, is properly structured, meets industry standards | `onet-14700-evaluate-code-valid-properly-structured` |
| Write supporting code for Web applications or Web sites | `onet-14707-write-supporting-code-web-applications` |
| Document test plans, testing procedures, or test results | `onet-14726-document-test-plans-testing-test` |
| Develop Web site performance metrics | `onet-14745-develop-web-site-performance-metrics` |
| Document installation or configuration procedures to allow maintenance and repetition | `onet-14747-document-installation-configuration-allow-mainten` |
| Document application and Web site changes or change procedures | `onet-14753-document-application-web-site-changes` |
| Develop or document style guidelines for Web site content | `onet-14759-develop-document-style-guidelines-web` |
| Check and analyze operating system or application log files regularly to verify proper system performance | `onet-14761-check-analyze-operating-application-log` |
| Test new software packages for use in Web operations or other applications | `onet-14765-test-new-software-packages-use` |
| Develop or configure document management system features | `onet-16240-develop-configure-document-management-features` |
| Develop, validate, and document test routines and schedules | `onet-21698-develop-validate-document-test-routines` |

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
