---
name: fin-gl-fifo-lifo-wavg-costing
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Inventory receipt & issue log to FIFO, periodic/perpetual LIFO & WAVG COGS | `fin-gl-fifo-lifo-wavg-costing` |
| Prior vs current period TB + $/% materiality rules to required flux queue | `fin-gl-flux-materiality-thresh` |
| Self-insured medical/WC paid claims triangle to monthly IBNR accrual JE | `fin-gl-ibnr-lag-triangle-accrual` |
| Comparative BS + IS + non-cash & capex notes to indirect SCF (CFO/CFI/CFF) | `fin-gl-indirect-cashflow-bridge` |
| Multi-entity trial balances + IC matrix to reciprocal elimination & diffs | `fin-gl-interco-due-to-from-elim` |
| Square POS settlement CSV (sales, tax, tips, gift cards) to closing JE | `fin-gl-square-pos-tip-gift-je` |
| Corporate bank wire vs USDC/PYUSD mint-redeem ledger to 1:1 cash equiv | `fin-gl-stablecoin-usdc-1to1-tie` |
| Unreconciled bank-vs-book open items across 3 closes to stale escalation | `fin-gl-stale-bank-recon-escalate` |
| BOM standard vs actual qty/price & labor hours/rate to PPV & efficiency JE | `fin-gl-std-cost-variance-decomp` |
| Shareholder cap ledger + split/reverse-split ratio to fractional cash-in-lieu | `fin-gl-stock-split-cash-in-lieu` |
| Operating lease payment stream, escalations & IBR to ROU/liability sched | `fin-lease-asc842-operating-sched` |
| Advance lease rent paid pre-commencement to Day-1 ROU without double-cnt | `fin-lease-asc842-prepaid-no-dup` |
| Gross vs triple-net real estate tax & insurance pass-throughs to var cost | `fin-lease-asc842-re-tax-ins-var` |
| Lease subledger schedules to risk-free-rate vs IBR policy-election audit | `fin-lease-asc842-rfr-vs-ibr-audit` |
| Impaired operating lease ROU carrying value to post-impairment amort | `fin-lease-asc842-rou-impair-360` |
| Equipment residual value guarantee max vs expected value to PV inclusion | `fin-lease-asc842-rvg-shortfall` |
| Lease residual guarantee vs reasonably-certain BPO to ROU dep life & base | `fin-lease-asc842-rvg-vs-bpo-base` |
| Failed sale-leaseback with fixed repurchase option to financing liab | `fin-lease-asc842-sale-lease-fail` |
| Operating vs finance lease cash/interest/ROU movements to SCF footnote | `fin-lease-asc842-scf-supplement` |
| Short-term equipment rentals (<=12m + renewal opts) to exemption audit | `fin-lease-asc842-shortterm-exempt` |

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
