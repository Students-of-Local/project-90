---
name: shipping-tracking-extract
description: Extract merchant, order ID, carrier, tracking number, ETA phrase, and date order from order emails into bounded JSON for deterministic normalization on <=3B local models.
---

# Shipping Tracking Extraction (Project 90, <= 3B Tier)

Read the shipping or order message and output ONE raw JSON object with these EXACT 6 keys:
merchant, order_id, carrier, tracking_number, eta_text, date_order

## Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- Keep output pure JSON with plain text values and zero markdown wrappers or surrounding prose.
- A deterministic script normalizes casing, spacing, prefixes, and date formatting into final ISO JSON.

## Field Rules (Apply in Order)

1. Override rule: When a later correction, replacement, or update supersedes an earlier value, extract ONLY the final active value for each field and leave out voided or prior return entries.
2. merchant: Copy the store, shop, or merchant name sending the order in its normal mixed-case spelling (prefer mixed-case text over ALL-CAPS banners; distinct from customer/recipient name, warehouse ID, or shipping carrier).
3. order_id: Copy the explicit active order ID in uppercase with any leading # or label removed (distinct from return, invoice, account, SKU, ticket, or promo codes).
4. carrier: Select ONE exact value from "UPS", "FedEx", "USPS", or "DHL":
   - UPS: United Parcel Service, UPS Ground/SurePost/Air, or 1Z + 16 alphanumeric characters.
   - FedEx: Federal Express, FedEx Ground/Home/Express/2Day, or 12-digit / 15-digit / 96-prefix 20-22 digit tracking.
   - USPS: US Postal Service, United States Postal Service, Priority Mail, Ground Advantage, 20-22 digit tracking starting with 91-95, or XX#########US.
   - DHL: DHL Express/eCommerce/Parcel, 10-digit waybill, or JD/JJD + 16-18 digits.
5. tracking_number: Copy the active shipment tracking or waybill code matching the selected carrier.
6. eta_text: Copy the active estimated delivery or arrival date phrase (such as "2026-08-19", "Oct 15, 2026", "29/02/2024", "19.06.2026", or "18 Nov 2026"). When the ETA is pending, TBD, N/A, or absent, output "". Use ONLY the active estimated arrival/delivery date, keeping order placed, ship, and prior return dates separate.
7. date_order: Select ONE exact value from "MDY" or "DMY":
   - Output "DMY" when the message contains UK/EU cues (EUR, GBP, VAT, UK, €, £, a European country name such as France or Spain, or DD.MM.YYYY dot dates).
   - Output "MDY" for US, North American, or standard messages.

## Examples

Example 1 Input:
From: "Solstice Cycle Works" <orders@solsticecycles.example>
Hi Nadia Volkov, your order #SC-5019 (Carbon Bottle Cage) shipped on 2026-08-16!
Carrier: United Parcel Service | Tracking #: 1Z 408 BW2 03 9182 7741
Estimated Delivery: 2026-08-19

Example 1 Output:
{"merchant": "Solstice Cycle Works", "order_id": "SC-5019", "carrier": "UPS", "tracking_number": "1Z 408 BW2 03 9182 7741", "eta_text": "2026-08-19", "date_order": "MDY"}

Example 2 Input:
Bramble & Pine Paper | Order #BP-8830
Initial label: USPS 9400111899220001122334
UPDATE: Disregard voided label above. Corrected Order ID: #BP-8834 for Owen Takahashi (Linen Notebook Set). Shipped via FedEx, tracking 6482-9103-7745, new ETA: Oct 15, 2026.

Example 2 Output:
{"merchant": "Bramble & Pine Paper", "order_id": "BP-8834", "carrier": "FedEx", "tracking_number": "6482-9103-7745", "eta_text": "Oct 15, 2026", "date_order": "MDY"}

Example 3 Input:
Redwood Audio Lab (London, UK)
Order Date: 02/09/2026 | Order #RA-22910 | Customer: Carmen Delgado
Item: Braided XLR Cable | Total: £49.00 (incl. VAT)
Shipped via US Postal Service: 9400 1118 9922 7310 4482 19
Estimated Arrival: Pending carrier scan (TBD)

Example 3 Output:
{"merchant": "Redwood Audio Lab", "order_id": "RA-22910", "carrier": "USPS", "tracking_number": "9400 1118 9922 7310 4482 19", "eta_text": "", "date_order": "DMY"}
