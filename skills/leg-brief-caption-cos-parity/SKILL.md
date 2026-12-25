---
name: leg-brief-caption-cos-parity
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Motion, Proposed Order & Certificate of Service to docket & party lint | `leg-brief-caption-cos-parity` |
| Court brief body pages + Table of Authorities to page & category audit | `leg-brief-toa-page-reconcile` |
| Appellate brief text by section to FRAP 32(a)(7) Type-Volume cert JSON | `leg-brief-wordcount-frap32` |
| SMS/email opt-in log CSV + copy to TCPA PEWC & CAN-SPAM 10d audit | `leg-canspam-tcpa-consent-audit` |
| Cap table ledger CSV (common, preferred, options, warrants) to 100% tie | `leg-captable-fully-diluted-tie` |
| Agent-submitted DSAR packet JSON to CCPA POA / signed-permission check | `leg-ccpa-authorized-agent-poa` |
| Multi-PDF counterpart signature pages to unified execution ledger JSON | `leg-counterpart-sig-reconcile` |
| Prior ACV + CPI index + cap clause to verified renewal price JSON | `leg-cpi-uplift-cap-calc` |
| Consumer loyalty-program terms text to CPRA Financial Incentive audit JSON | `leg-cpra-loyalty-notice-audit` |
| Loan/credit agreement text to DSCR floor, leverage max & reporting JSON | `leg-credit-facility-covenants` |
| China/APAC outbound data-transfer inventory to PIPL volume & SCC audit | `leg-crossborder-pipl-scc-audit` |
| Termination section text to convenience, breach cure & refund matrix JSON | `leg-cure-period-matrix` |
| Cross-border pricing schedule to currency, FX source & wire-fee JSON | `leg-currency-fx-fee-extract` |
| Market/alt-data feed license text to redistribution ban & attribution JSON | `leg-data-feed-license-rules` |
| Cloud contract hosting clause + region policy to residency pass/fail JSON | `leg-data-residency-allowlist` |
| Email collection JSON with Message-ID/References to inclusive dedupe map | `leg-email-thread-inclusive-map` |
| Integration clause text to PO-terms override & anti-clickwrap audit JSON | `leg-entire-agreement-check` |
| Contract party header + entity master CSV to exact name & EIN parity | `leg-entity-ein-registry-parity` |
| Hardware/equipment lease schedule to serial, buyout & payment tie-out | `leg-equipment-lease-schedule` |
| Remedies clause text to injunctive-relief & bond-waiver flags JSON | `leg-equitable-relief-bond-waiver` |

## Extraction Rules

1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row above and copy the EXACT `workflow` slug. Never guess from one word and never kebab-case the title.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets into `"fields"`:
   - NEVER copy example keys unless that exact `- key:` line is in the memo. NEVER turn title words or symbols (`+`, `&`, `/`) into keys, and NEVER split a prose bullet into extra keys.
   - Unquoted integers become JSON numbers (`8` -> `8`); unquoted `true`/`false`/`null` become JSON literals. Already-quoted values (`"..."`) are valid JSON strings: copy the inner text ONCE, keep inner escapes verbatim. A memo `\n` (backslash + n) stays `\n` (one backslash + n): never `\\n`, never a real newline, never a second pair of quotes, never unquote `"24"`.
   - `[...]` arrays and `{...}` objects are valid JSON: copy EVERY key/value verbatim; keep each `{...}` inside an array as one object. `(empty submission)` -> `{}`; `(no details provided)` -> `null`; `Raw payload note: <json>` -> `<json>`.
3. Copy EVERY `- key:` bullet from the memo into `"fields"` in order, spelling keys character-for-character (`btch_sz` stays `btch_sz`). Dropping any bullet is an error, including a middle bullet or one named `fields`, `workflow`, `note_text`, or `__flag__`. Keep inner characters (`'`, `^`, `~`, `=`, `?`, `;`, `|`, `,`) unchanged.
4. Output minified JSON only, starting `{` and ending `}`. No prose, no thinking, no markdown fences.

## Examples (synthetic; never copy these keys into real outputs)

```
Subject: Sample Ledger Export
- rows_export: "k,v\n1,a\n2,b"
- memo_note: "x; y|z"
=> {"workflow":"<exact-column-2-slug>","fields":{"rows_export":"k,v\n1,a\n2,b","memo_note":"x; y|z"}}

Ticket: Sample Mid-Key Check
- alpha: 1
- beta_q: "2x"
- gamma: true
- delta: 4
=> {"workflow":"<exact-column-2-slug>","fields":{"alpha":1,"beta_q":"2x","gamma":true,"delta":4}}

Memo - Sample Object Array Intake
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
=> {"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24"}}
```
