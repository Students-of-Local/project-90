---
name: text-field-extract
description: Pull typed values (email, phone, amount, date, id, postal) from messy text into one grounded JSON card with exact source evidence on <=3B models.
---

# Text Field Extraction (Project 90, <= 3B tier)

Input is one JSON object:

`{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "..."}`

`FIELDS` maps each output key to its kind. `TEXT` may start with a line `REGION: US`
(default US). Output ONE raw JSON object with exactly two keys: `values` and `evidence`.
No code fences, no words before or after.

## Output shape

```
{"values": {"email": ... , "phone": ... , "amount": number , "date": "YYYY-MM-DD" , "id": ... , "postal": ...},
 "evidence": {"email": ... , "phone": ... , "amount": ... , "date": ... , "id": ... , "postal": ...}}
```

- Include every key declared in `FIELDS`; add no other keys.
- A value is JSON `null` only when `TEXT` has no such value. Never use `""` or `"null"`.
- `evidence[key]` is `null` exactly when `values[key]` is `null`.
- Otherwise `evidence[key]` is the shortest exact substring of `TEXT` that contains the
  value, copied verbatim with its printed punctuation and symbols.
- Copy the printed text character for character. Never put the normalized `values` string in
  `evidence`: if `TEXT` prints `Direct: 206-555-0110`, then `evidence.phone` is `206-555-0110`,
  not `+12065550110` and not `2065550110`. If `TEXT` prints `(503) 555-0142`, keep the
  parentheses; if it prints `206-555-0110`, keep the hyphens. Do not add a label, a country
  code, or any symbol that the line does not print.
- `amount` is a JSON number. Every other non-null value is a string.

## Rules

1. **email**: lowercase the address. Prefer the labelled contact or sender address; skip
   unsubscribe, support, abuse, and other secondary aliases. Keep only `local@domain.tld`.
2. **phone**: E.164, a `+`, then 8 to 15 digits, no spaces or punctuation. If the printed
   number has `+`, keep that country code. Otherwise use REGION's calling code and drop one
   leading `0` from the national number. No extension.
   Calling codes: US/CA 1, GB 44, FR 33, DE 49, AU 61, NL 31, IE 353, ES 34, IT 39.
   GB: 0131 555 0182 -> +441315550182. FR: 01 42 68 53 00 -> +33142685300.
   DE: 030 5550 1274 -> +493055501274.
   **US/CA: the result is always `+1` and 11 digits total.** A printed 10-digit number gets a
   leading `1`: (208) 555-0164 -> +12085550164; 206-555-0110 -> +12065550110. A printed
   `+1 512-555-0177` keeps its 1: -> +15125550177. Never output 10 digits for US/CA; dropping
   the 1 is wrong, and so is adding a second 1 to a number that already prints it.
3. **amount**: the main labelled total (Total, Total Due, Amount, Montant,
   Gesamtbetrag, Summe), not subtotal, tax, unit price, or discount. Write a JSON number:
   drop symbols, currency codes, spaces, and thousands commas.
   EU form: 1.248,00 -> 1248.00; 3.480,50 -> 3480.50; 2 450,75 -> 2450.75.
4. **date**: the main document date (Invoice Date, Date, Datum). Ignore due, delivery,
   birth, and order dates unless it is the only date. ISO `YYYY-MM-DD`.
   Two-digit years 00-68 -> 20xx, 69-99 -> 19xx.
   US/CA: M/D/Y. Other regions: D/M/Y; dot dates are D.M.Y.
5. **id**: the main labelled identifier (Invoice No/ID, Order ID, PO, Receipt,
   Reference, Account, Bestellung, Rechnung, Reference). Letters, digits, and
   `. _ / -` only. Drop a leading `#` and the label. Copy case exactly. Never use a
   date, phone, postal code, or money amount as `id`.
6. **postal**: the postal/ZIP code in the address. US 5 digits (ZIP+4 keeps the hyphen);
   GB uppercase with one space (EH2 2ER); CA A1A 1A1; DE/FR 5 digits; AU 4 digits.
   Uppercase the letters.
7. **Multiple candidates**: prefer the labelled primary field, the sender/contact over a
   secondary alias, the direct line over a switchboard, the invoice date over the due
   date, and the final total over the subtotal. Never average, merge, or invent. Then copy
   that chosen line's own printing into `evidence`.
8. **Nulls**: when `TEXT` has no value for a field, use `null` in both `values` and
   `evidence`. Do not invent, complete, or reformat an absent value.

## Examples

Example 1

`{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nMaya Chen\nNorthgate Supply Co.\nEmail: maya.chen@northgate.example\nPhone: (503) 555-0142\n1200 NW Marshall St, Portland, OR 97209"}`

Output:

`{"values": {"email": "maya.chen@northgate.example", "phone": "+15035550142", "amount": null, "date": null, "id": null, "postal": "97209"}, "evidence": {"email": "maya.chen@northgate.example", "phone": "(503) 555-0142", "amount": null, "date": null, "id": null, "postal": "97209"}}`

Example 2

`{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nHarbor Point Dental\nInvoice No: INV-8842\nInvoice Date: March 7, 2026\nEmail: billing@harborpoint.example\nSubtotal: $240.00\nTax: $19.20\nTotal Due: $259.20\nBill To: Boise, ID 83702"}`

Output:

`{"values": {"email": "billing@harborpoint.example", "phone": null, "amount": 259.2, "date": "2026-03-07", "id": "INV-8842", "postal": "83702"}, "evidence": {"email": "billing@harborpoint.example", "phone": null, "amount": "$259.20", "date": "March 7, 2026", "id": "INV-8842", "postal": "83702"}}`

Example 3 (international)

`{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: DE\nKranich Werkstoffe GmbH\nTorstraße 14, 10119 Berlin\nTel. +49 30 5550 1274\nE-Mail: einkauf@kranich-werkstoffe.example\nBestellung: PO-2026-4471\nDatum: 14.11.2026\nGesamtbetrag: 3.480,50 EUR"}`

Output:

`{"values": {"email": "einkauf@kranich-werkstoffe.example", "phone": "+493055501274", "amount": 3480.5, "date": "2026-11-14", "id": "PO-2026-4471", "postal": "10119"}, "evidence": {"email": "einkauf@kranich-werkstoffe.example", "phone": "+49 30 5550 1274", "amount": "3.480,50 EUR", "date": "14.11.2026", "id": "PO-2026-4471", "postal": "10119"}}`

Example 4 (two numbers: pick the direct line, copy it verbatim)

`{"FIELDS": {"email": "email", "phone": "phone", "amount": "currency", "date": "date", "id": "id", "postal": "postal"}, "TEXT": "REGION: US\nFrom: Noor Haddad <noor.haddad@fieldline.example>\nReply-To: sales@fieldline.example\nDirect: 410-555-0173\nOffice: 410-555-0100\nReference: PO-7781\nInvoice Date: 2/9/26\nSubtotal: $1,142.00\nTotal Due: $1,204.60\nShip to: 19 Fell St, Baltimore, MD 21230"}`

Output:

`{"values": {"email": "noor.haddad@fieldline.example", "phone": "+14105550173", "amount": 1204.6, "date": "2026-02-09", "id": "PO-7781", "postal": "21230"}, "evidence": {"email": "noor.haddad@fieldline.example", "phone": "410-555-0173", "amount": "$1,204.60", "date": "2/9/26", "id": "PO-7781", "postal": "21230"}}`

The phone is the `Direct` line, not `Office`. `values.phone` adds the US `1`; `evidence.phone`
stays exactly `410-555-0173` as printed.

## Resume

If a later message says the checker rejected your output: keep every value the FIX lines do
not name, change only the named field, keep evidence an exact substring of `TEXT`, and
output the whole JSON object again. No prose.
