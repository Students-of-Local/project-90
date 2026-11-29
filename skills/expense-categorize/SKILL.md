---
name: expense-categorize
description: Classify messy bank CSV statement rows into an 8-category budget allowlist and tax-deductible booleans for deterministic cent-level rendering on <=3B local models.
---

# Expense Categorization Card (Project 90, <= 3B Tier)

Read the bank statement CSV and output ONE raw JSON object with ONLY the key "transactions".

## Output Format

- Output one compact single-line JSON object starting with `{` and ending with `}` (plain JSON, no markdown fences or commentary).
- Top-level key: ONLY `"transactions"`.
- Output EXACTLY ONE object per input CSV row `"id"` (never invent or add extra transaction IDs).
- Each item in `"transactions"` has EXACTLY 4 keys in order: `"id"`, `"kind"`, `"category"`, `"tax_deductible"`.
- `"kind"`: short 2–5 word plain-English summary of what was bought, billed, paid, or refunded.

## Allowed Categories & Tax-Deductible Policy (EXACT 8 VALUES)

1. `software_saas` (`tax_deductible: true`)
   Cloud compute/storage/credits, SaaS subscriptions, design/collaboration seats & dev add-ons, team chat/messaging workspaces, password vaults/secrets managers, video conferencing host plans & credits, dev tools, API credits, domain registrations, SSL/TLS certificates.
2. `travel` (`tax_deductible: true`)
   Business airlines/flights, hotels/lodging & early-checkout refunds, rental cars for client travel, rail, rideshares/taxis, airport-to-hotel rides, airport parking, highway/bridge tolls.
3. `meals` (`tax_deductible: true`)
   Restaurants, steakhouses, cafes, coffee meetings (w/ client/partner/team), bakeries, catering, restaurant bill correction credits.
4. `office_supplies` (`tax_deductible: true`)
   Paper, toner, stationery, printing, postage, overnight/express parcel & contract courier shipments, shipping labels, packing materials, desk hardware/peripherals (keyboards, trackpads, mice, mouse pads, webcams, microphones, shredders).
5. `utilities_telecom` (`tax_deductible: true`)
   Physical office utility bills ONLY: broadband/fiber ISP, business cellular/landline phone, electric, water, gas.
6. `payroll_contractors` (`tax_deductible: true`)
   Employee payroll runs, freelancers, independent contractors, external design/UX/dev studios/agencies, consultants, CPAs/bookkeepers, legal counsel.
7. `taxes_fees` (`tax_deductible` depends on type)
   - `tax_deductible: false` -> Federal/state INCOME tax or estimated quarterly income tax (`1040`, `1040-ES`).
   - `tax_deductible: true` -> Bank wire/ACH fees (domestic or international contractor wire fee), in-person card/merchant payout processing fees, city/state business registration/license fees, LLC annual report/franchise tax filings.
8. `groceries_personal` (`tax_deductible: false`)
   Supermarkets, grocery/pantry items (and returned grocery food refunds), and any row marked personal, family, or household spend (pharmacy, home goods, personal streaming/gym/pet/coffee).

## Refunds & Tie-Breakers

- Marketplace/department rows: check memo first (`desk gear` -> `office_supplies`; `personal/household/family` -> `groceries_personal`).
- Negative amounts (`-$29.99`, `($189.40)`, `-15.99`) are refunds or credits: match `"kind"` and `"category"` to the underlying item/service (hotel refund -> `travel`, returned hardware -> `office_supplies`, software/cloud credit -> `software_saas`, restaurant credit -> `meals`, returned grocery food -> `groceries_personal`).

## Examples (Raw JSON only, NO backticks)

Example 1 Input:
Account: Founders Card ****9012 | Period: 2025-11
id,date,merchant,memo,amount
ex-101,2025-11-02,CANVASFLOW DESIGN,Design collaboration seats & dev add-on,$78.50
ex-102,2025-11-03,STREAMLINE MEET HOST,Video conferencing host plan,$31.98
ex-103,2025-11-04,IRONWOOD REGISTRAR,Domain renewal & Wildcard TLS cert,$56.00
ex-104,2025-11-05,HARBORVIEW HOTEL REFUND,Early checkout hotel credit,($165.00)
ex-105,2025-11-06,BLUEBIRD CAFE SFO,Morning coffee w/ design partner,$13.50
ex-106,2025-11-09,CRESTVIEW CARD PROC,In-person merchant card fee,$29.40
Statement Total: $44.38

Example 1 Output:
{"transactions": [{"id": "ex-101", "kind": "design software seats", "category": "software_saas", "tax_deductible": true}, {"id": "ex-102", "kind": "video conferencing host plan", "category": "software_saas", "tax_deductible": true}, {"id": "ex-103", "kind": "domain and tls renewal", "category": "software_saas", "tax_deductible": true}, {"id": "ex-104", "kind": "early checkout hotel refund", "category": "travel", "tax_deductible": true}, {"id": "ex-105", "kind": "partner coffee meeting", "category": "meals", "tax_deductible": true}, {"id": "ex-106", "kind": "in-person card fee", "category": "taxes_fees", "tax_deductible": true}]}

Example 2 Input:
Account: Corp Checking ****4410 | Period: 2025-12
id,date,merchant,memo,amount
ex-201,2025-12-01,SUMMIT CAR RENTAL,Rental car for client roadshow,$240.00
ex-202,2025-12-02,QUILLMARK PARCEL CO,Overnight contract shipment,$34.20
ex-203,2025-12-04,CRESTVIEW BANK WIRE,International contractor wire fee,$40.00
ex-204,2025-12-05,CASCADIA TELECOM ISP,Office fiber internet service,$145.00
ex-205,2025-12-07,PIXELCRAFT UX STUDIO,External UX consultant sprint,"$1,150.00"
ex-206,2025-12-08,OAKRIDGE MARKET REFUND,Returned unopened olive oil & 1040-ES audit check,($14.20)
Statement Total: $1,595.00

Example 2 Output:
{"transactions": [{"id": "ex-201", "kind": "rental car client travel", "category": "travel", "tax_deductible": true}, {"id": "ex-202", "kind": "overnight contract shipment", "category": "office_supplies", "tax_deductible": true}, {"id": "ex-203", "kind": "international wire fee", "category": "taxes_fees", "tax_deductible": true}, {"id": "ex-204", "kind": "office fiber internet", "category": "utilities_telecom", "tax_deductible": true}, {"id": "ex-205", "kind": "external ux consultant", "category": "payroll_contractors", "tax_deductible": true}, {"id": "ex-206", "kind": "returned olive oil food", "category": "groceries_personal", "tax_deductible": false}]}
