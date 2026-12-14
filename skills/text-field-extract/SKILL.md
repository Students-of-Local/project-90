---
name: text-field-extract
description: Pull typed values (email, phone, amount, date, id, postal) from messy text into one grounded JSON card with exact source evidence on <=3B models.
---

# Text Field Extraction (Project 90, <= 3B tier)

Input is one JSON object:

{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "..."}

`FIELDS` maps each output key to its kind. `TEXT` may start with a line `REGION: US`
(default US). Output ONE raw JSON object with exactly two keys: `region` and `values`.
No prose, no code fences.

## Output shape

{"region": "US", "values": {"email": "...", "phone": "...", "amount": "...", "date": "...", "id": "...", "postal": "..."}}

- `region` is the two-letter code from the REGION line; use `"US"` when no line prints one.
- `values` includes every key declared in `FIELDS`; add no other keys.
- Every non-null value is copied character for character from `TEXT`, with its printed
  punctuation, symbols, and case. Do not normalize anything.
- A value is JSON `null` only when `TEXT` has no such value. Never use `""`.
- After your reply, a tool lowercases the email, turns the phone into E.164, parses the
  amount as a number, turns the date into ISO format, uppercases the postal code, and
  copies each printed value into `evidence`. Do none of that work yourself.

## How to pick each value

1. **email**: copy the address as printed. Prefer the labelled contact or sender
   address; skip unsubscribe, support, abuse, and other secondary aliases.
2. **phone**: copy the printed number exactly, with parentheses, hyphens, spaces, and a
   leading `+` when printed. No label, no extension. If two lines print a number, copy
   the direct/contact line, not the switchboard. Do not add or drop a country code.
3. **amount**: copy the printed main total (Total, Total Due, Amount, Montant,
   Gesamtbetrag, Summe), including its currency symbol or code, such as `$259.20`,
   `3.480,50 EUR`, or `2 450,75 €`. Never copy the subtotal, tax, unit price, or
   discount. Do not remove symbols, spaces, or commas.
4. **date**: copy the printed main document date (Invoice Date, Date, Datum) exactly as
   printed, such as `March 7, 2026`, `03/14/26`, or `14.11.2026`. Ignore due, delivery,
   birth, and order dates unless it is the only date.
5. **id**: copy the printed identifier itself, such as `INV-8842` or `PO-2026-4471`,
   without its label and without a leading `#`. Never use a date, phone, postal code, or
   money amount as `id`.
6. **postal**: copy the printed postal or ZIP code with its printed spacing, such as
   `97209`, `EH2 2ER`, or `K1A 0B1`. Copy only the code, not the city or state.
7. **Multiple candidates**: prefer the labelled primary field, the sender/contact over a
   secondary alias, the direct line over the switchboard, the invoice date over the due
   date, and the final total over the subtotal. Never average, merge, or invent.
8. **Nulls**: when `TEXT` has no value for a field, use `null`. Do not invent, complete,
   or reformat an absent value.

## Examples

Example 1

{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nMaya Chen\nNorthgate Supply Co.\nEmail: maya.chen@northgate.example\nPhone: (503) 555-0142\n1200 NW Marshall St, Portland, OR 97209"}

Output:

{"region": "US", "values": {"email": "maya.chen@northgate.example", "phone": "(503) 555-0142", "amount": null, "date": null, "id": null, "postal": "97209"}}

Example 2

{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nHarbor Point Dental\nInvoice No: INV-8842\nInvoice Date: March 7, 2026\nEmail: billing@harborpoint.example\nSubtotal: $240.00\nTax: $19.20\nTotal Due: $259.20\nBill To: Boise, ID 83702"}

Output:

{"region": "US", "values": {"email": "billing@harborpoint.example", "phone": null, "amount": "$259.20", "date": "March 7, 2026", "id": "INV-8842", "postal": "83702"}}

Example 3 (international)

{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: DE\nKranich Werkstoffe GmbH\nTorstraße 14, 10119 Berlin\nTel. +49 30 5550 1274\nE-Mail: einkauf@kranich-werkstoffe.example\nBestellung: PO-2026-4471\nDatum: 14.11.2026\nGesamtbetrag: 3.480,50 EUR"}

Output:

{"region": "DE", "values": {"email": "einkauf@kranich-werkstoffe.example", "phone": "+49 30 5550 1274", "amount": "3.480,50 EUR", "date": "14.11.2026", "id": "PO-2026-4471", "postal": "10119"}}

Example 4 (two numbers: copy the direct line)

{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nFrom: Noor Haddad <noor.haddad@fieldline.example>\nReply-To: sales@fieldline.example\nDirect: 410-555-0173\nOffice: 410-555-0100\nReference: PO-7781\nInvoice Date: 2/9/26\nSubtotal: $1,142.00\nTotal Due: $1,204.60\nShip to: 19 Fell St, Baltimore, MD 21230"}

Output:

{"region": "US", "values": {"email": "noor.haddad@fieldline.example", "phone": "410-555-0173", "amount": "$1,204.60", "date": "2/9/26", "id": "PO-7781", "postal": "21230"}}

The phone is the `Direct` line, not `Office`, and it stays `410-555-0173` as printed.

## Resume

If a later message says the checker rejected your output: keep every value the FIX lines do
not name, change only the named field, copy that field again from `TEXT` exactly as
printed, and output the whole JSON object again. No prose.
