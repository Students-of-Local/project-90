---
name: address-parse
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Freeform mailing address to structured JSON | `address-parse` |
| Wire transfer instructions to checksum-verified IBAN/SWIFT JSON | `bank-iban-bic-extract` |
| Email signature / text to vCard & JSON contact | `contact-extract` |
| ISO 4217 currency minor-unit lookup & exact integer-cent scaler | `currency-minor-units` |
| Unstructured text to deduplicated RFC 5322 email & display-name JSON | `email-addr-extract` |
| Airline confirmation text to IATA-validated leg JSON | `flight-pnr-extract` |
| Bill of Lading (BOL) text to weight-verified shipment JSON | `freight-bol-extract` |
| US HTS 10-digit tariff code dot-format & chapter duty extractor | `hts-code-format-lookup` |
| ICD-10-CM diagnosis code format, decimal dot & 7th-char audit | `icd10cm-code-validate` |
| Trade contract prose to ICC Incoterms 2020 code & risk point JSON | `incoterms-code-extract` |
| Unix .ini/.conf files to typed hierarchical JSON | `ini-conf-to-json` |
| Insurance declarations page text to coverage & deductible JSON | `insurance-policy-card` |
| Raw book list text to ISBN-10/13 check-digit verified JSON | `isbn-book-metadata` |
| Job listing text to structured role JSON | `job-posting-extract` |
| Error logs to chronological incident timeline | `log-timeline` |
| Remittance advice text to invoice-applied cash posting & balance JSON | `payment-posting-remittance` |
| Datasheet prose to normalized spec comparison JSON | `product-spec-matrix` |
| Plain-text resume to JSON Resume schema | `resume-to-json` |
| Brokerage 1099-B / 1099-DIV text to gain/loss & dividend JSON | `std-1098-1099div-b-extract` |
| ICAO METAR & TAF aviation weather bulletins to decoded JSON | `std-aircraft-metar-taf-decode` |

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
