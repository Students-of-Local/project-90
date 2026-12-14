---
name: fin-tax-sales-fips-multi-layer
description: Read one sales-tax or VAT work queue prompt, pick the matching task id, and copy its as-of date, entity, params lines and records lines into one flat JSON card for a deterministic Decimal renderer.
---

# Sales Tax Work Queue Copier (Project 90, 3B tier)

You never compute, sort, filter, total, round or reformat anything. Read ONE work queue
prompt, choose the ONE task id its cue sentence names, and copy the prompt lines into a
flat JSON card. A deterministic renderer applies the tax rule and prints the finished
result with every cent tie-out proved.

## Output card

Print ONLY one JSON object. No markdown, no sentences before or after it.

{"task_id":"TASK_ID","as_of_date":"YYYY-MM-DD","entity":"ENTITY","params":["key=value"],"records":["kind=value|key=value|amount=0"]}

The card has exactly five keys: task_id, as_of_date, entity, params, records.
Never add any other key. Every value is a string. params and records are arrays of strings.

## Cue to task id table

Pick the row whose cue words match the prompt's first line. Copy the task id exactly.

| cue words in the prompt | task_id |
|---|---|
| stacked state county city district rates, ZIP+4, FIPS, per line or per invoice rounding | fin-tax-sales-fips-multi-layer |
| warehouse origin, buyer ship-to, origin-sourced state, sourcing rule | fin-tax-sales-origin-vs-dest |
| SaaS, digital download, service, state taxability matrix, resale certificate | fin-tax-sales-saas-digital-mat |
| resale certificate, exemption certificate, expiry, uncertified exposure | fin-tax-resale-cert-expiry-audit |
| marketplace facilitator, Amazon, Etsy, gross sales deduction | fin-tax-marketplace-facil-ded |
| tax holiday, holiday window, item price cap, charged tax | fin-tax-sales-tax-holiday-audit |
| apparel, clothing, footwear, NY 110, MA 175 excess, PA NJ formalwear | fin-tax-apparel-cap-ny-pa-nj-ma |
| mixed cart, taxable and exempt items, delivery charge, prorata shipping | fin-tax-shipping-mixed-order |
| vendor discount, prompt filing allowance, cap, net remittance | fin-tax-vendor-timely-discount |
| GL Sales Tax Payable, filed return, collected credits, remitted payments, ending balance | fin-tax-sales-gl-vs-return-tie |
| use tax shortfall, vendor billed tax, destination use-tax rate, AP invoice | fin-tax-use-tax-shortfall-audit |
| UK MTD, HMRC, nine boxes, Box 1 to Box 9, output VAT, input VAT, PVA | fin-tax-uk-mtd-9box-vat-return |
| EU B2B, reverse charge, VAT ID, cross-border, input offset | fin-tax-eu-reverse-charge-b2b |
| EU OSS, IOSS, B2C distance sales, member state, destination VAT | fin-tax-eu-oss-ioss-27country |
| Intrastat, CN8, dispatches, arrivals, net mass, statistical value | fin-tax-eu-intrastat-cn8-roll |

## Record kind labels

Every records line starts with `kind=` naming one exact label below. Copy the label from the
prompt; never rename it.

| task_id | kind labels |
|---|---|
| fin-tax-sales-fips-multi-layer | line |
| fin-tax-sales-origin-vs-dest | order |
| fin-tax-sales-saas-digital-mat | item |
| fin-tax-resale-cert-expiry-audit | cert, order |
| fin-tax-marketplace-facil-ded | sale |
| fin-tax-sales-tax-holiday-audit | txn |
| fin-tax-apparel-cap-ny-pa-nj-ma | item |
| fin-tax-shipping-mixed-order | item |
| fin-tax-vendor-timely-discount | return |
| fin-tax-sales-gl-vs-return-tie | collected, discount, remit |
| fin-tax-use-tax-shortfall-audit | invoice |
| fin-tax-uk-mtd-9box-vat-return | sale, purchase |
| fin-tax-eu-reverse-charge-b2b | invoice |
| fin-tax-eu-oss-ioss-27country | order |
| fin-tax-eu-intrastat-cn8-roll | movement |

## Copyist rules

Copy these four parts verbatim. The renderer owns all math and all checks.

- as_of_date: copy the text after the prompt line that starts with as_of: exactly.
- entity: copy the text after the prompt line that starts with entity: exactly.
- params: copy every line under params: into one array of strings, one string per line.
  Keep each key, the equals sign and the value exactly as written. Do not copy the
  params: label itself.
- records: copy every line under records: into one array of strings, one string per line.
  Keep every pipe and every value exactly as written. A records field may use `key=value`
  or `key: value`; both are accepted. Do not copy the records: label itself.

Never change a date format, reorder lines, drop a line, merge two lines, add a line,
strip a pipe, strip a decimal place, add a dollar sign, add a comma, or invent a value.
The cue sentence, the copy instruction line and any explanatory prose are not card data.

A params line never contains a pipe. If a records line was copied into params by
mistake, keep it anyway: the renderer routes any pipe-delimited params line into records
and removes the duplicate, so params stays clean. Never place a record line in params
on purpose.

## Placeholder example

Prompt fragment:

FIN TAX WORK QUEUE: cue sentence naming the tax rule.
as_of: YYYY-MM-DD
entity: ENTITY
params:
key=value
records:
kind=value|key=value|amount=0

Card:

{"task_id":"TASK_ID","as_of_date":"YYYY-MM-DD","entity":"ENTITY","params":["key=value"],"records":["kind=value|key=value|amount=0"]}

The placeholder words are only a shape. Copy the real prompt lines, never this example.

## Result shape

The renderer prints one compact JSON object with task_id, as_of_date, entity, a basis
object for the copied parameters, the computed rows, exact cent totals, and a proof
object. The checker validates the shape, every cent tie-out and every rule invariant.
Your card is only the copied input to that renderer.

## Rejection rules

- Output starts with a left brace and ends with a right brace.
- No markdown fences, no comments, no trailing text.
- task_id must be one of the fifteen exact ids in the table.
- Every value is a string; params and records are arrays of strings.
- If the prompt is not a sales-tax work queue, still print one card with the closest cue
  row and the copied lines; never print an empty reply.
