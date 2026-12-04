---
name: s0162-import-documents
description: Read a customs broker's shipment intake note with a document log and output one JSON object saying, for each logged document, whether it is not required, on file, to compile, or to request, and from whom.
---

# Import Document Request/Compile Checklist (Project 90, <= 3B Tier)

## Output Format

Reply with ONE JSON object and nothing else. No ``` fences, no prose.

{"shipment_ref":"<copy>","importer":"<copy>","documents":[{"doc_type":"<value>","action":"<value>","request_from":"<value>"}],"open_items":<integer>}

- Keys in exactly that order. One entry in `documents` for EVERY log line, in the SAME order as the input. Never skip or reorder a line.
- `shipment_ref` and `importer`: copy character for character (capitalization, dashes, suffix like `Co` or `Ltd`).
- `open_items` is a bare integer (no quotes).

## Steps

1. Find the header facts:
   - shipment_ref: the shipment/file reference (like `SH-48213`).
   - importer: the importer's company name (like `Harbor Supply Co`).
   - transport mode: `ocean` (sea freight, vessel, container ship), `air` (air freight, air cargo, by air), or `truck` (road freight, highway). Use the mode the header STATES. Do NOT guess it from which documents are listed (a log may list all three kinds of cargo document).
   - preference: `yes` if the note says preferential rate claimed / FTA claim: yes / claiming preference. `no` if it says no preferential claim / FTA claim: no / general rate only. Check for "no" wording first.
2. For each log line, in order, set `doc_type` with this table (use the snake_case value):
   - Commercial Invoice, customs invoice -> `commercial_invoice`
   - Packing List -> `packing_list`
   - Certificate of Origin, COO -> `certificate_of_origin`
   - Bill of Lading, B/L -> `bill_of_lading`
   - Air Waybill, AWB -> `air_waybill`
   - Truck Manifest, cargo manifest, e-manifest -> `truck_manifest`
   - Power of Attorney, POA -> `power_of_attorney`
   - Importer Security Filing, ISF -> `importer_security_filing`
3. Read that line's status:
   - `received`: words received, on file, in folder.
   - `not_received`: words not received, missing, outstanding.
   - `data_only`: words data only, details only, not yet drafted (we hold the facts but nobody has made the document).
   - "not received" CONTAINS the word "received" but is `not_received`. A date or note on the line ("requested 3/2", "chased") does not change this: if it is not received, it is `not_received`.
4. Is the document REQUIRED on this shipment?
   - `commercial_invoice`, `packing_list`, `power_of_attorney`: always required.
   - `certificate_of_origin`: required only if preference = yes.
   - `bill_of_lading`: required only if mode = ocean.
   - `importer_security_filing`: required only if mode = ocean.
   - `air_waybill`: required only if mode = air.
   - `truck_manifest`: required only if mode = truck.
5. Set `action` (note: a document that is not required is `not_required` even if it is already received):
   - not required -> `not_required`
   - required and `received` -> `on_file`
   - required and `data_only` -> `compile` (the broker builds it in-house from the data held)
   - required and `not_received` -> `request`
6. Set `request_from`:
   - action `request` -> by document: commercial_invoice `seller`; packing_list `seller`; certificate_of_origin `exporter`; bill_of_lading `carrier`; air_waybill `carrier`; truck_manifest `carrier`; power_of_attorney `importer`; importer_security_filing `importer`.
   - any other action (`not_required`, `on_file`, `compile`) -> `none`.
7. `open_items` = number of entries whose action is `compile` or `request`.
8. Re-read: same number of entries as log lines, same order, valid JSON.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanation.
- Do not drop log lines that are not required; output them as `not_required`.
- Do not use the words "required" or "requested" as an action; the four actions are exactly `not_required`, `on_file`, `compile`, `request`.
- Do not count `on_file` or `not_required` in `open_items`.
- Do not change the case of the importer name or shipment_ref.

## Examples

### Example 1
Input:
BROKER FILE NOTE - entry intake
Shipment: SH-48213    Importer: Harbor Supply Co
Moved by sea freight. Duty: preferential rate claimed.
Document log
- Customs invoice ........ received
- Packing List ........... not received
- Certificate of Origin .. data only
- Bill of Lading ......... received
- Air Waybill ............ not received
- Power of Attorney ...... missing
- ISF .................... not received

Output:
{"shipment_ref":"SH-48213","importer":"Harbor Supply Co","documents":[{"doc_type":"commercial_invoice","action":"on_file","request_from":"none"},{"doc_type":"packing_list","action":"request","request_from":"seller"},{"doc_type":"certificate_of_origin","action":"compile","request_from":"none"},{"doc_type":"bill_of_lading","action":"on_file","request_from":"none"},{"doc_type":"air_waybill","action":"not_required","request_from":"none"},{"doc_type":"power_of_attorney","action":"request","request_from":"importer"},{"doc_type":"importer_security_filing","action":"request","request_from":"importer"}],"open_items":4}

Why: ocean + preference yes, so the B/L, ISF and COO are required; the Air Waybill is not. Open = packing list, COO, POA, ISF = 4.

### Example 2
Input:
File FILE-7740 / importer Maple Ridge Trading Ltd. Truck crossing, highway. Goods enter at the general rate only.
Docs checklist:
  Truck Manifest: details only, not yet drafted
  Commercial Invoice: outstanding
  COO: not received
  ISF: received
  POA: on file

Output:
{"shipment_ref":"FILE-7740","importer":"Maple Ridge Trading Ltd","documents":[{"doc_type":"truck_manifest","action":"compile","request_from":"none"},{"doc_type":"commercial_invoice","action":"request","request_from":"seller"},{"doc_type":"certificate_of_origin","action":"not_required","request_from":"none"},{"doc_type":"importer_security_filing","action":"not_required","request_from":"none"},{"doc_type":"power_of_attorney","action":"on_file","request_from":"none"}],"open_items":2}

Why: truck + no preference, so the COO is not required and the ISF (ocean only) is not required even though it was received.
