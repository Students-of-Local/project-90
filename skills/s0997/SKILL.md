# Technical & Scientific Sales: Customer Product & Fulfillment Advisory Notice

Generate a structured customer delivery, warranty, service contract, and product notice advisory for technical/scientific equipment sales orders.

## Output Format
Return ONLY a raw JSON object matching this skeleton (no markdown fences, no extra text):
{
  "order_id": "...",
  "customer_name": "...",
  "customer_contact_email": "...",
  "estimated_delivery_date": "YYYY-MM-DD",
  "delivery_status": "on_schedule" | "delayed" | "expedited",
  "shipping_carrier": "...",
  "tracking_reference": "...",
  "service_contract": {
    "contract_tier": "basic" | "preventive_maintenance" | "comprehensive_calibration" | "none",
    "response_time_hours": 0,
    "service_start_date": "YYYY-MM-DD",
    "service_end_date": "YYYY-MM-DD"
  },
  "warranty": {
    "warranty_type": "manufacturer_standard" | "extended_limited" | "full_system",
    "coverage_months": 0,
    "warranty_expiration_date": "YYYY-MM-DD"
  },
  "regulatory_compliance": {
    "certification": "iso_17025" | "glp_gmp" | "ce_ivd" | "rohs_reach" | "none",
    "hazmat_classification": "non_hazardous" | "class_7_radioactive" | "class_8_corrosive" | "class_9_misc_dry_ice"
  },
  "notification_channel": "email" | "customer_portal" | "electronic_data_interchange",
  "communication_status": "notice_prepared"
}

## Rules & Calculations
1. Copy `order_id`, `customer_name`, `customer_contact_email`, `shipping_carrier`, and `tracking_reference` exactly character-for-character as given.
2. Dates:
   - `estimated_delivery_date`: parsed from dispatch date + delivery transit days (ISO date `YYYY-MM-DD`).
   - `service_start_date`: equals `estimated_delivery_date` if service is included, else base order date.
   - `service_end_date`: `service_start_date` + `service_duration_months` (calendar months; if duration is 0, same as start date).
   - `warranty_expiration_date`: `estimated_delivery_date` + `coverage_months`.
3. Determine `delivery_status`:
   - `delayed` if delay flagged or transit exceeds contract promised days.
   - `expedited` if express courier/expedited routing specified.
   - `on_schedule` otherwise.
4. Ensure communication status is `notice_prepared`.

## Example (EXAMPLE ONLY - do not copy IDs or numbers into answer)
Input:
Purchase Order: PO-LAB-4491
Client: Pacific BioTech Solutions LLC
Contact: procurement@pacificbiotech.org
Order Date: 2026-05-10
Carrier: Nova Express Global (Track: NX-884210)
Dispatch Date: 2026-05-12, Transit Days: 4 (Standard Schedule, no delay)
Service Package: comprehensive_calibration (Duration: 24 months, SLA: 4 hours)
Warranty: full_system coverage for 36 months
Compliance: glp_gmp certification, Class 9 dry ice packaging
Channel: email notification requested

Output:
{
  "order_id": "PO-LAB-4491",
  "customer_name": "Pacific BioTech Solutions LLC",
  "customer_contact_email": "procurement@pacificbiotech.org",
  "estimated_delivery_date": "2026-05-16",
  "delivery_status": "on_schedule",
  "shipping_carrier": "Nova Express Global",
  "tracking_reference": "NX-884210",
  "service_contract": {
    "contract_tier": "comprehensive_calibration",
    "response_time_hours": 4,
    "service_start_date": "2026-05-16",
    "service_end_date": "2028-05-16"
  },
  "warranty": {
    "warranty_type": "full_system",
    "coverage_months": 36,
    "warranty_expiration_date": "2029-05-16"
  },
  "regulatory_compliance": {
    "certification": "glp_gmp",
    "hazmat_classification": "class_9_misc_dry_ice"
  },
  "notification_channel": "email",
  "communication_status": "notice_prepared"
}
