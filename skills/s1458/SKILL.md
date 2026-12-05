---
name: s1458
description: Maintain and audit light truck driver records (vehicle logs, cargo records, billing statements) in accordance with transportation regulations.
---

# Driver Daily Log, Cargo Manifest, and Billing Statement Audit (Project 90, <= 3B Tier)

Audit daily driver trip sheets, cargo manifests, and billing receipts against motor carrier safety and commercial transport regulations. Compute totals, check compliance limits, and generate regulatory audit records.

## Output Format

Return ONLY a single valid JSON object. Do not wrap in ``` fences. Do not output conversational text.
```
{
  "log_id": "LOG-STRING",
  "driver_name": "DRIVER NAME",
  "vehicle_id": "VEHICLE-ID",
  "log_date": "YYYY-MM-DD",
  "total_miles_driven": 0.0,
  "total_on_duty_hours": 0.0,
  "total_driving_hours": 0.0,
  "hours_of_service_status": "compliant",
  "total_cargo_weight_lbs": 0,
  "vehicle_weight_status": "within_limit",
  "hazardous_materials_status": "compliant",
  "total_billed_amount": 0.0,
  "billing_accuracy_status": "correct",
  "overall_compliance": "approved"
}
```

## Step-by-Step Instructions

1. **Copy Identifiers & Date character for character**:
   - Copy `log_id`, `driver_name`, `vehicle_id`, and `log_date` directly from input facts.
2. **Vehicle Log Calculations & Regulations**:
   - `total_miles_driven`: End odometer minus start odometer (round to 1 decimal place).
   - `total_driving_hours`: Driving hours from vehicle log (round to 1 decimal place).
   - `total_on_duty_hours`: Driving hours + non-driving on-duty hours (round to 1 decimal place).
   - `hours_of_service_status`:
     - If `total_driving_hours` > `max_allowed_driving_hours` OR `total_on_duty_hours` > `max_allowed_duty_hours`: "violation".
     - Otherwise: "compliant".
3. **Cargo Records & Weight Limits**:
   - `total_cargo_weight_lbs`: Sum weights of all cargo line items (integer).
   - `vehicle_weight_status`:
     - If `vehicle_empty_weight_lbs` + `total_cargo_weight_lbs` > `gross_vehicle_weight_rating_lbs`: "overweight".
     - Otherwise: "within_limit".
   - `hazardous_materials_status`:
     - If any cargo item has `is_hazardous` = "yes":
       - If `hazmat_placard_displayed` = "yes" AND `shipping_papers_attached` = "yes": "compliant".
       - Otherwise: "violation".
     - If no cargo items are hazardous: "compliant".
4. **Billing Statement Reconciliation**:
   - Sum line billing amounts: for each line in cargo, base charge + fuel surcharge + handling fee. Sum over all cargo lines.
   - `total_billed_amount`: Round to 2 decimal places.
   - `billing_accuracy_status`:
     - If `statement_billed_total` equals calculated total (within $0.01): "correct".
     - Otherwise: "discrepancy".
5. **Overall Regulatory Determination**:
   - If `hours_of_service_status` == "compliant" AND `vehicle_weight_status` == "within_limit" AND `hazardous_materials_status` == "compliant" AND `billing_accuracy_status` == "correct": "approved".
   - Otherwise: "flagged".

## Example (EXAMPLE ONLY - do not copy values into your answer)
Input:
Log ID: "LOG-2026-9041"
Driver: "Marcus Vance Sterling"
Vehicle: "VAN-884"
Date: "2026-04-12"
Odometer: start 42100.0, end 42350.5
Hours: driving 7.5, non-driving on duty 2.5. Limits: max driving 11.0, max duty 14.0
Vehicle empty weight: 8500 lbs, GVWR: 12000 lbs
Hazmat placard displayed: "yes", Shipping papers attached: "yes"
Cargo Items:
- Pallet A: weight 1200 lbs, hazardous "no", base 150.00, fuel 25.00, fee 10.00
- Pallet B: weight 800 lbs, hazardous "yes", base 110.00, fuel 15.00, fee 20.00
Statement billed total: 330.00

Output:
{
  "log_id": "LOG-2026-9041",
  "driver_name": "Marcus Vance Sterling",
  "vehicle_id": "VAN-884",
  "log_date": "2026-04-12",
  "total_miles_driven": 250.5,
  "total_on_duty_hours": 10.0,
  "total_driving_hours": 7.5,
  "hours_of_service_status": "compliant",
  "total_cargo_weight_lbs": 2000,
  "vehicle_weight_status": "within_limit",
  "hazardous_materials_status": "compliant",
  "total_billed_amount": 330.0,
  "billing_accuracy_status": "correct",
  "overall_compliance": "approved"
}
