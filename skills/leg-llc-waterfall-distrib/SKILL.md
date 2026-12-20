---
name: leg-llc-waterfall-distrib
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| LLC Operating Agreement waterfall tiers + cash available to K-1 split | `leg-llc-waterfall-distrib` |
| LOI / Term Sheet text to binding vs non-binding clause separation JSON | `leg-loi-binding-clause-split` |
| M&A Funds Flow Memo + cap table payout CSV to zero-cent wire tie-out | `leg-ma-closing-funds-flow` |
| M&A Merger Agreement Reps + Disclosure Schedules + VDR index to audit | `leg-ma-disclosure-sched-xref` |
| M&A earnout agreement formula + post-close GAAP revenue CSV to payout | `leg-ma-earnout-kpi-tieout` |
| Minor content-removal tickets CSV to CA B&P 22581 / AADC compliance JSON | `leg-minor-eraser-button-sla` |
| Corporate minute book index + equity/contract log to missing-consent QA | `leg-minute-book-gap-audit` |
| UFED/iMessage SMS extraction CSV + media folder to handle & hash audit | `leg-mobile-sms-media-audit` |
| Renewal opt-out tracker + termination letter drafts to timely-notice audit | `leg-most-favored-termination` |
| MSA preamble & footer text to legal entity & execution-date JSON | `leg-msa-header-party-extract` |
| Termination & Release agreement text to cutoff, settlement & survival JSON | `leg-mutual-termination-release` |
| Production NATIVES folder + slip-sheet PDF list to Bates-hash bijection | `leg-native-slipsheet-parity` |
| NDA confidentiality definition to 5 standard exception prongs audit JSON | `leg-nda-five-exceptions-audit` |
| NDA text to one-way vs mutual scope, survival & residual-IP JSON | `leg-nda-mutual-classifier` |
| Rounds R1-R4 redline summaries to net give/get concession ledger CSV | `leg-negotiation-concession-log` |
| Office-action amendment markup pairs to claim-scope narrowing ledger | `leg-prosecution-estoppel-log` |
| Professional services agreement text to role rate-card & T&E cap JSON | `leg-psa-rate-card-extract` |
| PST/MBOX export manifest + processing exception log to item-count tie-out | `leg-pst-mbox-ingest-reconcile` |
| State reporter cites + paragraph numbers to medium-neutral format | `leg-public-domain-neutral-cite` |
| Publicity clause text to logo-use opt-in, approval & revocation JSON | `leg-publicity-logo-rights` |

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
