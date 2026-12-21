---
name: std-base85-ascii85-z85
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Binary payload <-> Adobe Ascii85, RFC 1924 Base85 & ZeroMQ Z85 | `std-base85-ascii85-z85` |
| 32-bit BGP ASN converter between RFC 5396 asplain & asdot notation | `std-bgp-asn-format-convert` |
| BGP standard (RFC 1997) & Large Community (RFC 8092) parser | `std-bgp-community-parse` |
| CalVer (YYYY.0M.MICRO / YY.MM.DD) release tag parser & sequence check | `std-calver-format-validate` |
| PCI-DSS log/CSV scanner redacting Track-1/Track-2 & CVV tokens | `std-card-cvv-track-redact` |
| RFC 6797 Strict-Transport-Security parser & preload readiness lint | `std-http-hsts-header-parse` |
| RFC 8288 Web Linking Link header parser for rel & pagination URIs | `std-http-link-rfc8288-parse` |
| RFC 7578 multipart/form-data splitter preserving headers & bytes | `std-http-multipart-boundary-parse` |
| RFC 9457 application/problem+json validator & status-code audit | `std-http-problem-rfc9457` |
| RFC 9110 Range: bytes=... & Content-Range slice resolver | `std-http-range-header-resolve` |
| Apache Maven ComparableVersion qualifier & token comparator | `std-maven-version-order` |
| ISO 10383 4-char Market Identifier Code (MIC) format & type check | `std-mic-iso10383-lookup` |
| MQTT v5.0 topic filter wildcard (+ and #) subscription matcher | `std-mqtt-topic-filter-match` |
| MessagePack binary hex frame decoder preserving int/bin/ext types | `std-msgpack-wire-inspect` |
| NDJSON / JSON Lines stream validator with per-line byte offsets | `std-ndjson-jsonl-strict-lint` |
| MIME RFC 2231 filename*0* parameter continuation reassembler | `std-rfc2231-param-continuation` |
| RFC 9309 robots.txt longest-match Allow/Disallow URL evaluator | `std-robots-txt-rfc9309-eval` |
| OASIS SARIF 2.1.0 static-analysis JSON to normalized finding table | `std-sarif-v21-findings-extract` |
| RFC 9116 security.txt field validator & future Expires date check | `std-security-txt-rfc9116-lint` |
| 7-char UK/Ireland SEDOL security ID validator & 1-3-1-7-3-9 check | `std-sedol-check-digit` |

## Extraction Rules

1. Match the memo's opening `Subject:` / `Ticket:` / `Memo -` / `Work Request:` title line to the single matching row in the table above and copy the EXACT `workflow` slug from column 2 (jump straight to the matching row; never list non-matching rows; NEVER invent or kebab-case the subject title into a slug!). NEVER turn words or symbols (`+`, `&`, `/`) from the title line into fields -- if a memo has 1 bullet, `"fields"` has ONLY 1 key; if `(empty submission)`, `"fields"` is `{}`!
2. Ignore the lead-in phrase line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets below it into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, `:`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split or parse quoted strings into objects/arrays even when a key ends in `_yaml`, `_spec`, `_csv`, or `_cfg`. Keep one single pair of JSON quotes around each string value (never add extra outer quotes) and keep every inner character unchanged (including every single quote `'`, `^`, `~`, trailing `=` or `?`, and spaces).
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys (or `null` fields) from words in the title line, never drop or filter ANY `- key: value` bullet (even keys literally named `fields`, `fields_n`, `workflow`, or `__bad__`), never rename or expand abbreviated keys (`btch_sz` stays `btch_sz`, never `batch_size`), never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Subject: Sample Quota Check
Please review and process the following request details:
- __flag__: 1
- fields: 16
- btch_sz: 8
- req: ^1.2.0
- tag: d4

Output:
{"workflow":"<exact-column-2-slug>","fields":{"__flag__":1,"fields":16,"btch_sz":8,"req":"^1.2.0","tag":"d4"}}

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

Input:
Ticket: Tank A & B + Pressure/Temp Log to Net Flow
Incoming operational details below:
(empty submission)

Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
