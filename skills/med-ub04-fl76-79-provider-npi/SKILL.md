---
name: med-ub04-fl76-79-provider-npi
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into compact single-line JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Start your reply with `{` and end with `}`. Do NOT solve the calculation yourself. Do NOT emit prose, explanations, `<think>` text, pretty-printing, or markdown fences.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| UB-04 FL 76-79 attending/operating/other provider NPI & role align | `med-ub04-fl76-79-provider-npi` |
| UB-04 structured JSON to X12 837I loop/segment crosswalk verifier | `med-ub04-to-x12-837i-map` |
| Unmatched 835 ERA payment lines (suspense/unidentified) to claim match queue | `med-unreconciled-era-suspense-queue` |
| USP <795>/<797> Master Formulation & Compounding Record mass/vol tie | `med-usp-795-797-mfr-batch-conserve` |
| USP <797> compounded sterile prep Category 1/2/3 & temp to exact BUD | `med-usp-797-bud-category-lookup` |
| X12 271 HSD/III*ZZ/MSG benefit-limit & annual visit-cap extractor | `med-x12-271-hsd-iii-visit-caps` |
| X12 275 / HL7 attachment packet control-number match & PDF/TIFF spec check | `med-x12-275-attachment-pdf-lint` |
| X12 277CA claim acknowledgment STC status-code batch triage table | `med-x12-277ca-stc-triage` |
| X12 278 HCR certification action, auth-number & validity-window parser | `med-x12-278-hcr-response-parse` |
| Scheduled order metadata + provider NPI to valid X12 278 request | `med-x12-278-request-packet` |
| X12 999 acknowledgment IK3/IK4/IK5 error pointer to 837 line locator | `med-x12-999-ik3-ik4-decoder` |
| X12 ISA/IEA, GS/GE & ST/SE control-number & segment-count proof | `med-x12-envelope-count-tie` |
| X12 EDI 106-byte ISA fixed header delimiter & control-number audit | `med-x12-isa-delimiter-extract` |
| Assess the risks and benefits of therapies for allergic and immunologic disorders | `onet-17073-assess-risks-benefits-therapies-allergic` |
| Record patients' health histories | `onet-17078-record-patients-health-histories` |
| Evaluate patients to determine eligibility for cosmetic procedures such as liposuction, laser resurfacing | `onet-17083-evaluate-patients-eligibility-cosmetic-liposuctio` |
| Write patient discharge summaries and send them to primary care physicians | `onet-17099-write-patient-discharge-summaries-send` |
| Document or evaluate patients' medical histories | `onet-17167-document-evaluate-patients-medical-histories` |
| Document or review comprehensive patients' histories with an emphasis on occupation or environmental risks | `onet-17212-document-review-comprehensive-patients-histories` |
| Prepare preventive health reports | `onet-17213-prepare-preventive-health-reports-problem` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from one word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys or sample values from below unless that exact `- key:` line is in the incoming memo.
   - NEVER drop a bullet, invent a bullet from the title line (`+`, `&`, `/`), rename/expand abbreviated keys (`btch_sz` stays `btch_sz`), or misspell any letter of a key name. Copy every key name character-for-character (including `fields`, `fields_n`, `workflow`, `__flag__`).
   - If the incoming memo has N bullets, `"fields"` has ONLY those exact N keys.
   - Unquoted integers/decimals become bare JSON numbers (`8` -> `8`, `-5` -> `-5`, `3.14` -> `3.14`) and unquoted `true`/`false`/`null` become bare JSON booleans/`null`, even if the key name sounds like text.
   - Already-quoted strings (including `""`, `"   "`, `" hi "`, `"true"`, `"false"`, `"null"`, `"07"`, `"a,1;b,2"`, long hex/repeated strings, colon-separated strings, CSV strings with `\n`, and strings containing `\t`) are ALREADY valid JSON string literals: copy ONE single pair of JSON quotes and exact character count.
     - NEVER unquote `"true"` to `true`, `"false"` to `false`, `"null"` to `null`, or `"07"` to `7`.
     - NEVER split a quoted `;` or `|` string (`"a,1;b,2"`) into a JSON array.
     - NEVER add a second pair of escaped quotes (double-quoting), NEVER double-escape `\n` to `\\n` or `\t` to `\\t`, NEVER trim leading/trailing spaces, and NEVER shorten long repeated/hex strings.
   - Do NOT auto-close unbalanced braces/brackets (`"Broken {brace"` stays `"Broken {brace"`), and do NOT fix typos or alter any inner punctuation (`'`, `"`, `^`, `~`, `=`, `?`, `,`, `/`, `|`, `;`).
   - `[...]` arrays (including arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: keep every object intact as ONE object (do NOT split keys into separate dicts) and never wrap an array in quotes.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Output ONLY compact single-line minified JSON starting with `{` and ending with `}`. No prose, no `<think>`, no markdown fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Quoted & Delimited Check
Please review and process the following request details:
- pad_line: " hi "
- flag_str: "true"
- code: "07"
- rows_str: "a,1;b,2"
- raw_title: "Broken {brace"

Output:
{"workflow":"<exact-column-2-slug>","fields":{"pad_line":" hi ","flag_str":"true","code":"07","rows_str":"a,1;b,2","raw_title":"Broken {brace"}}

Input:
Ticket: Sample Array & Escape Import
Incoming operational details below:
- rows_csv: "k,v\n1,a\n2,b"
- tsv_list: ["A\tB"]
- items: [{"a":1,"b":"x","c":true}]

Output:
{"workflow":"<exact-column-2-slug>","fields":{"rows_csv":"k,v\n1,a\n2,b","tsv_list":["A\tB"],"items":[{"a":1,"b":"x","c":true}]}}

Input:
Memo - Sample Typed Field Intake
Recorded parameters from intake:
- opt_a: null
- list_text: ["x","y"]
- num_text: 42
- dec_text: 3.14
- btch_sz: 8

Output:
{"workflow":"<exact-column-2-slug>","fields":{"opt_a":null,"list_text":["x","y"],"num_text":42,"dec_text":3.14,"btch_sz":8}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
