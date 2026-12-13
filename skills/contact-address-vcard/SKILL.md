---
name: contact-address-vcard
description: Read one contact block (email signature, vendor card, CRM lead, shipping address) into a bounded 12-key JSON card; a script normalizes phone, region, country, postal, email, and website and writes the vCard.
---

# Contact, Address and vCard Card (Project 90, <= 3B tier)

Read one contact block: an email signature, a vendor card, a CRM lead, a directory entry,
or a shipping address. Output ONE raw JSON object with these 12 keys and no others:

{"full_name": "", "role": "", "company": "", "email": "", "phone_raw": "", "street": "", "unit": "", "city": "", "state_region": "", "postal_code": "", "country_code": "", "website": ""}

Output only the JSON object. No code fences, no words before or after it. A script then
normalizes the phone, region, country, postal code, email, and website, and writes the
vCard 3.0 block. You copy; the script formats.

## How to fill each key

- full_name: the person's name. Drop Mr, Mrs, Ms, Miss, Dr, Prof and trailing credentials
  such as PhD, MBA, CPA, PE. Copy the spelling and capitals exactly as printed.
- role: the job title (Title, Role, Position, Funktion, Designation, Chargé). "" when none.
- company: the organization name, exactly as printed, including Pte Ltd, GmbH, SARL, Co.
- email: the person's own address. Prefer a named person over info@, sales@, support@, or a
  second address lower in the block. Copy it as printed, including forms like [at] and [dot].
- phone_raw: the direct line (Direct, DID, Tel, Tél, Mob, Mobile, Phone, T), copied with its
  punctuation and extension. Prefer the direct line over a main office, switchboard, toll
  free, or fax number. Do not convert, split, or tidy the digits.
- street: the street line with its building number. No unit part.
- unit: the suite, apt, unit, flat, floor, level, building, or room part, as printed.
- city: the city or town on the address lines.
- state_region: the state, province, county, or region on the address lines.
- postal_code: copy every printed character of the postal code (ZIP+4 keeps its hyphen,
  Canadian and UK codes keep their letters).
- country_code: the country as printed: "USA", "United States", "Deutschland",
  "United Kingdom", "Singapore". The script maps it to two letters.
- website: the site printed in the block, with or without www, http://, or https://.

## Address rules

- Order varies. The postal code may come before the city ("10119 Berlin") or after it
  ("Portland, OR 97209"). Lines can hold only a unit ("#12-04").
- A one-line address splits on its commas: street first, then city, then state, then postal
  ("815 W Fulton Market, Chicago, Illinois 60607" gives street, city, state, postal).
- When a block starts with a line like TARGET: DELIVER TO, use the address under that
  label. Ignore return addresses, ship-from addresses, and other people's addresses.
- When several contacts appear, use the one the block is about or names first.

## Empty and forbidden values

- role, email, phone_raw, unit, website may be "" when the block has none.
- full_name, company, street, city, state_region, postal_code, country_code are always
  printed in the block; copy them.
- Copy only what is printed. Do not invent a domain, a postal code, a state, a country, a
  phone digit, or a unit.

## Examples

Example 1. Input:

Juniper Point Studio
Avery Sinclair
Studio Manager
77 Alder Row, Ste 5
Bristol, England BS1 4TR
United Kingdom
Tel: 0117 496 0123
Direct: 0117 496 0199
avery@juniperpoint.example
www.juniperpoint.example

Output:

{"full_name": "Avery Sinclair", "role": "Studio Manager", "company": "Juniper Point Studio", "email": "avery@juniperpoint.example", "phone_raw": "0117 496 0199", "street": "77 Alder Row", "unit": "Ste 5", "city": "Bristol", "state_region": "England", "postal_code": "BS1 4TR", "country_code": "United Kingdom", "website": "www.juniperpoint.example"}

Example 2. Input:

CRM LEAD
Company: Bleu Rivage SARL
Contact: Teo Marchand
Address: 9 Quai des Carmes, Nantes, Pays de la Loire 44000
Country: France
Phone: +33 2 40 55 01 18
Email: teo@bleurivage.example

Output:

{"full_name": "Teo Marchand", "role": "", "company": "Bleu Rivage SARL", "email": "teo@bleurivage.example", "phone_raw": "+33 2 40 55 01 18", "street": "9 Quai des Carmes", "unit": "", "city": "Nantes", "state_region": "Pays de la Loire", "postal_code": "44000", "country_code": "France", "website": ""}

## What the script does for you

- phone_raw becomes E.164: one plus sign, country code, digits, extension dropped, a
  national trunk 0 dropped where the country uses one.
- State and province names become US, Canadian, and Australian codes. Country names and
  spellings become ISO two-letter codes. Postal codes get canonical spacing and case.
- email becomes lowercase with [at] resolved. website becomes https:// plus the host.
- The vCard lines (BEGIN, VERSION, N, FN, ORG, TITLE, EMAIL, TEL, ADR, URL, END) are built
  from your card, so do not output them yourself.

## Resume

If a later message says the checker rejected your output, its FIX lines name a field.
Keep every other key, change only the named field in your 12-key card, and output the
whole raw JSON object again. No fences, no explanation.
