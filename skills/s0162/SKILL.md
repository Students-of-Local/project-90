---
name: s0162
description: Read a customs broker's shipment file and decide, for each checklist document (commercial invoice, certificate of origin, cargo-control documents, etc.), whether to request it, compile it, or leave it, and answer as one JSON object.
---

# Import Documentation: Request or Compile (Project 90, <= 3B Tier)

Input: a shipment file with importer, seller, transport mode, an FTA preference line and a document checklist.
Output: ONE JSON object. No ``` fences. No extra words before or after.

## Output Format

{"shipment_ref": "<ref>", "importer": "<importer>", "documents": [{"doc_type": "<type>", "action": "<action>"}], "request_count": 0, "compile_count": 0}

## Steps

1. Copy the shipment reference character for character (example `SHP-48213`) into `shipment_ref`.
2. Copy the importer of record name character for character, keep capital letters and suffix (example `Harbor Supply Co`), into `importer`.
3. Find the transport mode: `ocean` (vessel, container, ocean freight), `air` (air freight, airport), or `truck` (truck, land border).
4. Find the FTA preference line: `preference_claimed` (FTA preference yes, claiming preference, USMCA claim) or `no_preference` (FTA preference no, MFN duty only).
5. Go through the checklist rows from top to bottom. Write one entry per row in the SAME order. Never skip, add, sort or merge rows.
6. For each row, pick `doc_type` from the names table, then pick `action` using the action rules (first rule that fits wins).
7. `request_count` = number of rows whose action is `request_from_seller` or `request_from_carrier`.
   `compile_count` = number of rows whose action is `compile`. Count them one by one.

## doc_type names (copy exactly, lowercase, underscores)

| Row label in the file | doc_type |
|---|---|
| Commercial Invoice | commercial_invoice |
| Packing List | packing_list |
| Certificate of Origin | certificate_of_origin |
| Ocean Bill of Lading | bill_of_lading |
| Air Waybill (AWB) | air_waybill |
| Truck Manifest | truck_manifest |
| ISF 10+2 Filing | isf_filing |
| Cargo Release (CBP Form 3461) | cargo_release |
| Entry Summary (CBP Form 7501) | entry_summary |

## Action rules (apply in this order, stop at the first that fits)

Rule A. Not required (action `not_required`):
- certificate_of_origin when the preference is `no_preference`.
- bill_of_lading when mode is not `ocean`.
- isf_filing when mode is not `ocean`.
- air_waybill when mode is not `air`.
- truck_manifest when mode is not `truck`.
(Even if the row says received, it is still `not_required`.)

Rule B. Complete: the row says received AND complete ("received, complete", "on file and complete") -> `already_on_file`.
Watch out: "received, incomplete", "unsigned", "missing fields" are NOT complete. Anything not clearly complete (not received, outstanding, not started, not filed, incomplete) goes to Rule C.

Rule C. Not complete, so look at the type:
- commercial_invoice, packing_list, certificate_of_origin -> `request_from_seller`
- bill_of_lading, air_waybill, truck_manifest -> `request_from_carrier`
- isf_filing, cargo_release, entry_summary -> `compile` (the broker prepares these in house)

Note: `not_required` has a narrow meaning here. It means Rule A applies. A document that is missing but needed is NOT `not_required`.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add commentary.
- Do not reorder rows. Do not drop rows that are `not_required`; list them.
- Do not invent rows that are not on the checklist.
- Do not change capitalization of the reference or importer name.
- Do not use seller or origin country in the output; only shipment_ref and importer are copied.
- Counts are numbers (3), not text ("3").

## Example

Input:
BROKER FILE - entry prep
Ref: SHP-48213   Importer of record: Harbor Supply Co
Seller: Lian Textile Works (Vietnam). Moves by ocean, 40ft container.
FTA preference: no (MFN duty only)
Checklist:
- Commercial Invoice: received, complete
- Packing List: not received
- Certificate of Origin: not received
- Ocean Bill of Lading: received, unsigned
- ISF 10+2 Filing: not filed
- Cargo Release (CBP Form 3461): not started
- Air Waybill (AWB): not received

Reasoning: mode ocean, no_preference. Commercial Invoice complete -> already_on_file. Packing List -> request_from_seller. Certificate of Origin with no preference -> not_required. Bill of Lading unsigned (not complete) -> request_from_carrier. ISF on ocean, not filed -> compile. Cargo Release -> compile. Air Waybill on ocean -> not_required. Requests 2, compiles 2.

Output:
{"shipment_ref": "SHP-48213", "importer": "Harbor Supply Co", "documents": [{"doc_type": "commercial_invoice", "action": "already_on_file"}, {"doc_type": "packing_list", "action": "request_from_seller"}, {"doc_type": "certificate_of_origin", "action": "not_required"}, {"doc_type": "bill_of_lading", "action": "request_from_carrier"}, {"doc_type": "isf_filing", "action": "compile"}, {"doc_type": "cargo_release", "action": "compile"}, {"doc_type": "air_waybill", "action": "not_required"}], "request_count": 2, "compile_count": 2}

## Second example (truck, preference claimed)

Input lines: Ref: BRK-7731, Importer: Northgate Tool & Die Inc, truck via land border, USMCA claim. Checklist: Certificate of Origin received, missing fields; Commercial Invoice received, incomplete; Truck Manifest received, complete; Entry Summary (CBP Form 7501) received, complete; Ocean Bill of Lading not received.

Output:
{"shipment_ref": "BRK-7731", "importer": "Northgate Tool & Die Inc", "documents": [{"doc_type": "certificate_of_origin", "action": "request_from_seller"}, {"doc_type": "commercial_invoice", "action": "request_from_seller"}, {"doc_type": "truck_manifest", "action": "already_on_file"}, {"doc_type": "entry_summary", "action": "already_on_file"}, {"doc_type": "bill_of_lading", "action": "not_required"}], "request_count": 2, "compile_count": 0}

If the checker prints FIX: lines, change only what they say and answer again with the full JSON object.
