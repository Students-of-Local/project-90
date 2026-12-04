---
name: s0162
description: From a customs broker's shipment intake sheet and received-documents log, work out the required import documents, compile the good ones and list what to request from the exporter or carrier, as one JSON object.
---

# Import Documentation: Compile and Request (Project 90, <= 3B Tier)

You get a shipment file: importer, exporter, carrier, transport mode, goods, whether a tariff preference is claimed, and a log of documents already received. You decide which required documents to COMPILE into the entry package and which to REQUEST.

## Output Format

One JSON object, exactly these keys in this order. No ``` fences, no other text.

{"shipment_ref":"...","importer":"...","exporter":"...","carrier":"...","required_documents":[...],"file_review":[{"reference":"...","disposition":"..."}],"compiled_documents":[...],"requests":[{"document":"...","send_to":"...","reason":"..."}],"compiled_count":0,"request_count":0,"ready_to_file":true}

Copy shipment_ref, importer, exporter, carrier and every reference character for character, keeping capital letters (`Harbor Supply Co`, `SH-20418`, `NSL4402917`).

## Document names (use only these)

| Words in the file | Name |
|---|---|
| commercial invoice, customs invoice | commercial_invoice |
| packing list, packing slip | packing_list |
| ocean bill of lading, B/L | bill_of_lading |
| air waybill, AWB | air_waybill |
| truck manifest, cargo control document, CCD | truck_manifest |
| certificate of origin, origin certificate | certificate_of_origin |
| health certificate, phytosanitary certificate | health_certificate |
| mill test certificate, mill cert | mill_certificate |
| pro forma invoice | pro_forma_invoice (never required) |
| insurance certificate, delivery order, anything else | other_document (never required) |

## Steps

1. Write the 4 copied strings.
2. Build required_documents. Always start with commercial_invoice and packing_list. Then add the ONE cargo-control document for the mode: sea = bill_of_lading, air = air_waybill, truck = truck_manifest. Then add certificate_of_origin ONLY if a preference is claimed. Then add health_certificate if goods are food, or mill_certificate if goods are steel. Nothing else. Always list in this fixed order: commercial_invoice, packing_list, bill_of_lading, air_waybill, truck_manifest, certificate_of_origin, health_certificate, mill_certificate.
3. For each required document, find its received copies in the log. The CHOSEN copy is the first copy whose remark is good (checked OK / verified / reviewed - no issues). If no copy is good, the chosen copy is the first copy listed. If there is no copy, nothing is chosen.
4. file_review: one line per log row, in log order, with that row's reference. disposition:
   - compile = this row is the chosen copy of a required document and its remark is good.
   - replace = this row is the chosen copy of a required document but its remark names a problem (unsigned, missing page, incomplete, illegible, no value shown, not stamped). Here "replace" means a corrected copy must be requested.
   - set_aside = every other row: documents that are not required (pro forma invoice, other documents, a bill of lading on an air shipment, a certificate of origin when no preference is claimed) and extra copies of a required document.
5. compiled_documents: the required documents whose chosen copy is good, in the fixed order.
6. requests: every required document NOT in compiled_documents, in the fixed order.
   - reason missing = no copy in the log at all.
   - reason defective = chosen copy has a problem.
   - send_to carrier for bill_of_lading, air_waybill, truck_manifest. send_to exporter for all other documents.
7. compiled_count = number of compiled_documents. request_count = number of requests. ready_to_file = true only if requests is empty, otherwise false (no quotes).
8. Check: each required document appears exactly once, either in compiled_documents or in requests.

## Traps (Do Not Do These)

- Do not require a certificate of origin when no preference is claimed.
- Do not require a pro forma invoice, insurance certificate or delivery order. Set them aside.
- A good later copy beats a defective earlier copy of the same document; the defective one is set_aside.
- Do not drop log rows from file_review, even set_aside ones.
- Do not change reference numbers or names; no added spaces.
- compiled_count and request_count are numbers, not strings.

## Example 1

Input:
SHIPMENT INTAKE - File SH-20418. Importer of record: Harbor Supply Co. Supplier: Lianxing Fasteners Ltd. Carrier: Nordsea Lines (ocean freight, container ship). Goods: hardware. Entry: preferential tariff claimed.
DOCUMENT LOG
1. Commercial invoice INV-77031 - checked OK
2. Packing list PL-77031 - unsigned
3. Ocean bill of lading NSL4402917 - verified
4. Pro forma invoice PF-9920 - verified

Reasoning: sea + hardware + preference claimed gives required = commercial_invoice, packing_list, bill_of_lading, certificate_of_origin. Row 2 chosen but unsigned = replace. Row 4 not required = set_aside. No certificate of origin in the log = missing.

Output:
{"shipment_ref":"SH-20418","importer":"Harbor Supply Co","exporter":"Lianxing Fasteners Ltd","carrier":"Nordsea Lines","required_documents":["commercial_invoice","packing_list","bill_of_lading","certificate_of_origin"],"file_review":[{"reference":"INV-77031","disposition":"compile"},{"reference":"PL-77031","disposition":"replace"},{"reference":"NSL4402917","disposition":"compile"},{"reference":"PF-9920","disposition":"set_aside"}],"compiled_documents":["commercial_invoice","bill_of_lading"],"requests":[{"document":"packing_list","send_to":"exporter","reason":"defective"},{"document":"certificate_of_origin","send_to":"exporter","reason":"missing"}],"compiled_count":2,"request_count":2,"ready_to_file":false}

## Example 2

Input:
File SH-30571 | Importer: Quillon Foods Inc | Exporter: Valle Verde Exports | Carrier: Skyline Air Cargo | Mode: air freight | Goods: processed food | General tariff rate only.
Received so far:
- Customs invoice CI-5521 - missing page
- Customs invoice CI-5521-R - verified
- Packing slip PL-5521 - checked OK
- AWB 176-55501234 - checked OK
- Phytosanitary certificate HC-0097 - reviewed - no issues
- Insurance certificate IC-12 - checked OK

Reasoning: air + food + no preference gives required = commercial_invoice, packing_list, air_waybill, health_certificate. Invoice: CI-5521-R is the first good copy, so it is chosen; CI-5521 is set_aside. IC-12 is not required.

Output:
{"shipment_ref":"SH-30571","importer":"Quillon Foods Inc","exporter":"Valle Verde Exports","carrier":"Skyline Air Cargo","required_documents":["commercial_invoice","packing_list","air_waybill","health_certificate"],"file_review":[{"reference":"CI-5521","disposition":"set_aside"},{"reference":"CI-5521-R","disposition":"compile"},{"reference":"PL-5521","disposition":"compile"},{"reference":"176-55501234","disposition":"compile"},{"reference":"HC-0097","disposition":"compile"},{"reference":"IC-12","disposition":"set_aside"}],"compiled_documents":["commercial_invoice","packing_list","air_waybill","health_certificate"],"requests":[],"compiled_count":4,"request_count":0,"ready_to_file":true}

## Example 3 (nothing received for most documents)

Input: File SH-41190, importer Pinecrest Steel Works, exporter Dorsal Metals GmbH, carrier Redline Freight, truck, steel bars, FTA claim: yes. Log: 1. Mill test certificate MTC-4410 - verified. 2. Cargo control document CCD-88231 - illegible.

Output:
{"shipment_ref":"SH-41190","importer":"Pinecrest Steel Works","exporter":"Dorsal Metals GmbH","carrier":"Redline Freight","required_documents":["commercial_invoice","packing_list","truck_manifest","certificate_of_origin","mill_certificate"],"file_review":[{"reference":"MTC-4410","disposition":"compile"},{"reference":"CCD-88231","disposition":"replace"}],"compiled_documents":["mill_certificate"],"requests":[{"document":"commercial_invoice","send_to":"exporter","reason":"missing"},{"document":"packing_list","send_to":"exporter","reason":"missing"},{"document":"truck_manifest","send_to":"carrier","reason":"defective"},{"document":"certificate_of_origin","send_to":"exporter","reason":"missing"}],"compiled_count":1,"request_count":4,"ready_to_file":false}
