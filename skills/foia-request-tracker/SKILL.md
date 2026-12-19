---
name: foia-request-tracker
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| FOIA/public-records filing log CSV to 20-business-day statutory SLA audit | `foia-request-tracker` |
| Draft HIPAA Business Associate Agreement to 45 CFR 164.504 checklist | `hipaa-baa-clause-check` |
| Software procurement accessibility text to WCAG level & VPAT SLA JSON | `leg-accessibility-vpat-clause` |
| Global MSA + local affiliate joinders to entity hierarchy & cap-pool JSON | `leg-affiliate-joinder-lineage` |
| Stockholder ballot CSV + record-date share ledger to Inspector report | `leg-agm-proxy-inspector-tally` |
| AI/Data clause text to input/output ownership & training restriction JSON | `leg-ai-training-optout-clause` |
| Construction subcontract text to progress billing, retainage % & lien JSON | `leg-aia-subcontract-retainage` |
| State appellate citations to ALWD Guide dual-parallel local-rule JSON | `leg-alwd-parallel-cite-format` |
| Base MSA + Amendments 1..N text to current consolidated effective terms | `leg-amendment-chain-rollup` |
| Down-round priced financing terms + prior preferred classes to BBWA math | `leg-antidilution-bbwa-calc` |
| Biometric privacy notice & release text to Illinois BIPA 5-element audit | `leg-bipa-biometric-policy-lint` |
| Raw federal & state case citations to Bluebook 21st Ed. JSON & lint | `leg-bluebook-case-cite-norm` |
| Constitutional, Restatement & UCC references to Bluebook T1/R11/R12 | `leg-bluebook-const-ucc-format` |
| Congressional bill, report & Fed. Reg. metadata to Bluebook citations | `leg-bluebook-legis-history-fmt` |
| Legal brief text to broken Id., supra & hereinafter anchor audit JSON | `leg-bluebook-shortcite-id-lint` |
| Treaty, UN resolution & ICJ/ECtHR metadata to Bluebook Rule 21 format | `leg-bluebook-treaty-icj-format` |
| Statute & regulation strings to Bluebook U.S.C., C.F.R. & Pub. L. JSON | `leg-bluebook-usc-cfr-format` |
| Bylaws notice/quorum rules + board meeting attendance to validity JSON | `leg-board-notice-quorum-audit` |
| Outsourcing agreement benchmarking text to trigger, panel & fee-reset JSON | `leg-bpo-benchmarking-extract` |
| Marketing/partner asset metadata JSON to TM/R symbol & brand-guideline QA | `leg-brand-usage-trademark-qa` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, IDs starting with digits, and CSV strings with `\n`), `[...]` arrays, and `{...}` objects are valid JSON values: copy their exact JSON value unchanged.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Biometric privacy notice & release text to Illinois BIPA 5-element audit
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"leg-bipa-biometric-policy-lint","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Marketing/partner asset metadata JSON to TM/R symbol & brand-guideline QA
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"leg-brand-usage-trademark-qa","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: FOIA/public-records filing log CSV to 20-business-day statutory SLA audit
Reference parameters:
- site: s1
- code: "24"
- win: 90
- consent: "yes"

Output:
{"workflow":"foia-request-tracker","fields":{"site":"s1","code":"24","win":90,"consent":"yes"}}
