---
name: leg-payment-terms-deviation
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---
# Unstructured Memo Router & Field Extractor
Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`: `{"workflow":"<workflow_slug>","fields":{...}}`.
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.
## Subject to `workflow` Mapping
| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Contract billing text + treasury policy to Net-days & late-fee audit JSON | `leg-payment-terms-deviation` |
| Draft privilege log CSV to attorney/domain & non-waiving description lint | `leg-priv-log-waiver-linter` |
| Engineering product RFC Markdown to Privacy-by-Design gate checklist JSON | `leg-privacy-by-design-rfc-gate` |
| Published Privacy Policy text + app SDK inventory to category-gap JSON | `leg-privacy-policy-sdk-gap` |
| Estate asset inventory, receipts & disbursements CSV to fiduciary tie-out | `leg-probate-estate-accounting` |
| Mutual NDA/eval text to unaided-memory residuals & feedback IP risk JSON | `leg-residual-feedback-risk` |
| Secondary share transfer notice + IRA/ROFR text to investor window .ics | `leg-rofr-cosale-notice-calc` |
| Related-party vendor/exec payment CSV vs Audit Committee minutes to gap | `leg-rpt-audit-committee-log` |
| RSU/PSU vest event CSV + tax withholding rates to share-netting ledger | `leg-rsu-tax-netting-tieout` |
| Expert witness report packet to FRCP 26(a)(2)(B) 6-prong audit JSON | `leg-rule26-expert-disclosure` |
| Numbered contract outline text to skipped/duplicate section lint JSON | `leg-section-numbering-sequence` |
| Litigation settlement draft to payment schedule, dismissal & confidentiality | `leg-settlement-agreement-terms` |
| Parent agreement + side letters to section-level concession map JSON | `leg-side-letter-override-map` |
| String citation footnotes to Bluebook R1.2 signal & R1.4 court order | `leg-signal-weight-order-lint` |
| Contract TCV + signer title + DoA matrix CSV to authority pass/fail JSON | `leg-signatory-authority-check` |
| SaaS agreement hyperlink clauses to mutable URL & notice-period risk JSON | `leg-url-terms-unilateral-flag` |
| Unanimous Written Consent PDF text + active director list to sig audit | `leg-uwc-board-all-sigs-audit` |
| Contract data-scope & criticality flags to Tier 1-4 vendor risk score | `leg-vendor-risk-tier-calc` |
| Special verdict form questions & routing rules to DAG reachability audit | `leg-verdict-form-skip-graph` |
| Voting Agreement investor/founder holdings + M&A vote to drag-along QA | `leg-voting-dragalong-threshold` |
## Extraction Rules
1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 and copy the EXACT `workflow` slug from column 2. Never guess from one word or kebab-case the title.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY explicit `- key: value` bullets into `"fields"`:
   - NEVER copy example keys below unless that exact `- key:` line is in the incoming memo.
   - NEVER turn title words/symbols (`+`, `&`, `/`) into keys. Keep the exact bullet count. A `Name: value` phrase INSIDE a bullet value is ordinary text, NEVER a new JSON key: each line starting with `- ` is exactly ONE output key.
   - Unquoted integers become JSON numbers; unquoted `true`/`false`/`null` become JSON booleans/null. Type follows the VALUE syntax, never the key name (`- note_count: 42` -> `"note_count":42`).
   - Unquoted dates like `2026-03-14` stay ONE JSON string under the SAME key (`"eff":"2026-03-14"`): never parse the year as a number and never add a second `date` key.
   - ALREADY-QUOTED bullet values are valid JSON string literals: copy directly (`- cols: "id,name"` -> `"cols":"id,name"`). Never add escaped quotes, double-escape `\n`, or unquote `"24"`.
   - `[...]` arrays (including `[1250]`, arrays of objects) and `{...}` objects are valid JSON values: copy every key and value verbatim; never drop/merge keys or change JSON kinds.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `workflow`, or `__flag__`), never rename/abbreviate keys (`eff` stays `eff`), keep inner characters unchanged. Output minified JSON only, no prose/fences.
## Examples (synthetic format only; never copy sample keys)
Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: id,name,status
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
- eff: 2026-03-14
Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","eff":"2026-03-14"}}
Input:
Ticket: Sample Doc Intake
Incoming operational details below:
- doc_md: Data fields: email. Lawful basis: consent. Retention: 30d.
- note_count: 42
Output:
{"workflow":"<exact-column-2-slug>","fields":{"doc_md":"Data fields: email. Lawful basis: consent. Retention: 30d.","note_count":42}}
Input:
Ticket: Sample Empty Log
Incoming operational details below:
(empty submission)
Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
