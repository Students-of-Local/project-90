---
name: ticket-multichannel-dedupe
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| ISO 3779 17-char Vehicle Identification Number Mod-11 decoder | `vin-check-digit` |
| journalctl JSON logs to per-unit restart, OOM & exit-code summary | `std-systemd-journal-unit-extract` |
| TEI P5 XML manuscript encoding to header, folios & entity index JSON | `std-tei-xml-manuscript-extract` |
| terraform show -json plan to resource action & attribute-diff table | `std-terraform-plan-delta-extract` |
| macOS APFS (NFD) vs Linux ext4 (NFC) paths audited for collisions | `std-unicode-nfd-nfc-path-collide` |
| USPS ZIP+4 & 65-bar Intelligent Mail Barcode (IMB) F/A/D/T decoder | `std-usps-imb-zip9-check` |
| Legacy vCard 2.1/3.0 contact exports upgraded to RFC 6350 vCard 4.0 | `std-vcard-v3-to-v4-rfc6350-upgrade` |
| VCF 4.3 Variant Call Format lines to typed allele & INFO JSONL | `std-vcf-variant-record-extract` |
| IRS Form W-9 text to entity tax-class & masked EIN/SSN JSON | `std-vendor-1099-w9-tin-extract` |
| IRS Form W-2 box text (Boxes 1-20) to FICA-checked payroll JSON | `std-w2-wage-tax-extract` |
| ANSI X12 835 ERA remittance (CLP/CAS/SVC/PLB) to balanced claim JSON | `std-x12-835-837-health-extract` |
| ANSI X12 850 PO & 810 Invoice segments (ISA/ST/PO1/TDS/SE) to JSON | `std-x12-850-810-edi-extract` |
| Multi-doc YAML stream split into deterministic kind/namespace files | `std-yaml-k8s-manifest-split-sort` |
| ZIP central-directory dump audited for zip-slip, symlinks & collisions | `std-zip-central-dir-path-audit` |
| Raw RFC 3164/5424 syslog lines to structured JSONL | `syslog-rfc5424-parse` |
| Email/chat/web ticket queue to duplicate-ticket merge plan | `ticket-multichannel-dedupe` |
| Long support transcript to structured Tier-2 engineering handoff | `tier2-escalation-brief` |
| Markdown/Obsidian vault tagger & link-safe mover | `vault-note-organize` |
| Apple/Google vCard export to non-destructive contact merge plan | `vcard-contact-dedupe` |
| Legacy XML feed to clean typed JSON with attribute mapping | `xml-to-typed-json` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.

## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3

Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}

Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="

Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}

