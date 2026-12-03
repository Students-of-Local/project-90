---
name: s0231
description: Verify that a property record matches its legal description or certification and report discrepancies.
---

# Verify Property Against Legal Description

You only extract values. A script compares them and builds the final answer, so do NOT compute discrepancies yourself.

## Output Format

Return one JSON object with exactly these keys:

{"matches": "yes" or "no", "parcel_id": "...", "record_lot": "...", "cert_lot": "...", "record_block": "...", "cert_block": "...", "record_acres": 0.0, "cert_acres": 0.0}

No markdown fences. No extra prose. All 8 keys are always required.

## Steps

1. parcel_id: copy the parcel id character for character, with its original capitalization and dashes (for example `PCL-7001`, `P-2224`). It is the id after the word "parcel", not the subdivision name or the owner. Do not include a trailing period or comma.
2. Decide which values are RECORD and which are CERT by their LABELS, never by their position in the text. The text may mention the certification first, or put the two sides in columns.
   - RECORD labels: "Property record", "Record shows", "Record:", "Property record column", "deed", "county record", "recorded".
   - CERT labels: "Certification on file", "Certification column", "Cert:", "legal description", "certified", "certificate".
   - Each lot, block and acreage belongs to the label right before it (same sentence or same line).
3. record_lot / record_block / record_acres come from the RECORD side. cert_lot / cert_block / cert_acres come from the CERT side. Read each of the six values separately; never copy one side to the other.
4. Lots and blocks are strings. Give only the value, without the word "lot" or "block": `Lot 7` becomes "7", `Block A` becomes "A". Keep suffixes such as "12A" and keep the original capitalization.
5. Acres are JSON numbers, without units: `1.64 acres` becomes 1.64, `3.0 ac` becomes 3.0. Keep every digit exactly as written (`2.05` stays 2.05, not 2.5).
6. matches: "yes" only if record lot = cert lot AND record block = cert block AND record acres = cert acres. If any one of them differs, "no". (The script rechecks this.)

Do not assume that two values are the same, even if they look alike. Never write a value that is not in the text.

## Example 1

Input:
Property record for parcel P-2224 (Harbor View), owner Harbor Supply Co. Record shows Lot 7, Block A, acreage 1.64 acres.
Certification on file: Lot 10, Block A, acreage 2.14 acres.

Output:
{"matches": "no", "parcel_id": "P-2224", "record_lot": "7", "cert_lot": "10", "record_block": "A", "cert_block": "A", "record_acres": 1.64, "cert_acres": 2.14}

## Example 2

Input:
Deed excerpt for Briar Trust: parcel PR-4292, Maple Court.
Record: lot 33 / block D / 2.49 acres.
Cert: lot 33 / block E / 2.49 acres.

Output:
{"matches": "no", "parcel_id": "PR-4292", "record_lot": "33", "cert_lot": "33", "record_block": "D", "cert_block": "E", "record_acres": 2.49, "cert_acres": 2.49}

## Example 3 (certification written first)

Input:
Cert: Lot 5, Block C, 0.8 ac. Parcel PCL-7001 for Harbor Supply Co. Property record: Lot 5, Block C, 0.8 ac.

Output:
{"matches": "yes", "parcel_id": "PCL-7001", "record_lot": "5", "cert_lot": "5", "record_block": "C", "cert_block": "C", "record_acres": 0.8, "cert_acres": 0.8}

## Example 4 (columns, legal description first)

Input:
Parcel Q-118, Pine Row. Legal description column: Lot 12A, Block b, 3.05 acres. Property record column: Lot 12A, Block B, 3.5 acres.

Output:
{"matches": "no", "parcel_id": "Q-118", "record_lot": "12A", "cert_lot": "12A", "record_block": "B", "cert_block": "b", "record_acres": 3.5, "cert_acres": 3.05}

The script prints the final answer. If it prints a FIX line, correct your reply as it says.
