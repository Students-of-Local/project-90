---
name: n90-general-ops-07
description: Route engineering review & office spreadsheet QA memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 07

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Read blueprints, wiring diagrams, schematic drawings | `onet-21978-read-blueprints-wiring-diagrams-schematic` |
| Create or interpret engineering drawings, schematic diagrams, formulas | `onet-22028-create-interpret-engineering-drawings-schematic` |
| Read blueprints, schematics, diagrams, or technical orders | `onet-22099-read-blueprints-schematics-diagrams-technical` |
| Evaluate technical specifications and economic factors relating to process or product design objectives | `onet-9005-evaluate-technical-specifications-economic-factors` |
| Perform managerial functions, such as preparing proposals and budgets, analyzing labor costs, and writing reports | `onet-9007-perform-managerial-functions-preparing-proposals` |
| Review new product plans, and make recommendations for material selection | `onet-9010-review-new-product-plans-make` |
| Evaluate data and provide recommendations regarding the feasibility of municipal projects | `onet-9113-evaluate-data-provide-recommendations-regarding` |
| Review applications for site plans and permits and recommend approval, denial, modification | `onet-9118-review-applications-site-plans-permits` |
| Evaluate research data in terms of its impact on issues such as soil and water conservation | `onet-9119-evaluate-research-data-terms-its` |
| Compile and evaluate hydrologic information to prepare navigational charts and maps and | `onet-9122-compile-evaluate-hydrologic-prepare-navigational` |
| Mail-merge template + recipient CSV to missing-column & blank-cell audit | `mail-merge-csv-qa` |
| Mixed Excel serials (45678), US/EU dates CSV to strict ISO-8601 CSV | `excel-date-serial-fix` |
| Mixed currency CSV ($1,234.50 / (45.00) / 1.234,50 EUR) to integer cents | `csv-currency-symbol-norm` |
| Two CSV sheets + join key to orphan-key & duplicate-lookup QA report | `spreadsheet-vlookup-audit` |
| Google Forms / Typeform CSV exports to latest-submission-per-email CSV | `form-response-dedupe` |
| Hybrid desk requests + floor capacity to collision-free desk plan CSV | `office-hotdesk-booking` |
| Vendor SaaS seats & renewal CSV to monthly cash-outflow & seat audit | `recurring-billing-calendar` |
| Workshop/CEU attendance CSV to credit-hour certificate eligibility list | `sign-in-sheet-tally` |
| Full-name column CSV to prefix, first, middle, last & suffix columns | `name-split-normalize` |
| US mailing address CSV to USPS Pub 28 uppercase abbreviation format | `usps-address-standardize` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
