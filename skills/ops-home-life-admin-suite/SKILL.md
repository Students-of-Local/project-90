---
name: ops-home-life-admin-suite
description: Route unstructured home/life admin memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Home & Life Admin Memo Router

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute answers. An audited script computes and verifies from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Monthly utility bills CSV (kWh/therms/CCF) to rate-jump & usage YoY audit | `ops-home-utility-kwh-trend-audit` |
| Appliance purchase & extended-warranty CSV to active coverage-expiry JSON | `ops-home-warranty-claim-dossier` |
| Home/auto/umbrella policies CSV to deductible exposure & renewal .ics | `ops-home-insurance-policy-gap` |
| Vehicle tire tread-depth (32nds) & rotation CSV to wear-delta alerts | `ops-home-vehicle-tire-rotate-log` |
| Batch-cooked pot ingredients + container count to per-portion macro CSV | `ops-home-meal-prep-macro-split` |
| Store item sizes (oz/lb/g/ct) & prices CSV to $/100g & $/oz value rank | `ops-home-grocery-unit-price-rank` |
| Prescription fill-date, day-supply & refills CSV to T-7d refill .ics | `ops-home-medication-refill-ics` |
| Home filter dimensions & change intervals CSV to .ics & annual order | `ops-home-hvac-filter-interval-ics` |
| Deep-freezer inventory CSV + shelf-life months to FIFO eat-first queue | `ops-home-freezer-fifo-rotation` |
| Wardrobe garment care-label CSV to color/temp/cycle load-batch rules | `ops-home-laundry-care-sort-rules` |
| Houseplant inventory CSV (species, cadence days) to grouped care .ics | `ops-home-houseplant-water-ics` |
| Insurance EOB allowed-cents vs medical provider bill CSV to mismatch audit | `ops-home-medical-eob-bill-check` |
| Family clothing sizes, allergies & past gift log CSV to no-repeat matrix | `ops-home-gift-size-preference-db` |
| Household vital-documents inventory CSV to missing & expired scan audit | `ops-home-important-docs-vault-qa` |
| Weekly meal recipes + ingredient labels + allergen list to safe menu CSV | `ops-home-pantry-allergen-filter` |
| Travel loyalty points CSV (last activity, expiry rules) to .ics alerts | `ops-home-airline-miles-expiry-ics` |
| Seasonal property shutdown rules & valves CSV to ordered shutoff steps | `ops-home-snowbird-winterize-list` |
| Tax-year deductible receipts CSV to IRS schedule bucket & cent tie-out | `ops-home-tax-receipt-folder-sort` |
| Personal book & tool loan log CSV to >30-day overdue borrower digest | `ops-home-book-lending-tracker` |
| Pantry spices & baking staples CSV to potency-expired restock list | `ops-home-kitchen-spice-expiry` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Copy every bullet key character-for-character.
4. Keep values typed as written: integers -> JSON numbers; `true`/`false` -> booleans; quoted strings stay strings. A quoted string containing `|`, `,`, `;`, `=`, or `:` MUST stay ONE single JSON string verbatim (NEVER split into an array or object!).
5. Standalone `(no details provided)` -> `{"workflow":"<slug>","fields":null}`; bullet `- key: (no details provided)` -> `"key":null`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Ledger Intake
- tag_name: "alpha-svc"
- records: "r1:10:a|r2:20:b"
- pair_map: "k1=v1;k2=v2"
- cap_val: 10
=> {"workflow":"<exact-slug>","fields":{"tag_name":"alpha-svc","records":"r1:10:a|r2:20:b","pair_map":"k1=v1;k2=v2","cap_val":10}}

Subject: Sample Partial Intake
- id_tag: "T-1"
=> {"workflow":"<exact-slug>","fields":{"id_tag":"T-1"}}
```
