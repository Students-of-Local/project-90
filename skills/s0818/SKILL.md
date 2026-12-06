---
name: s0818
description: Perform veterinary clinic administrative and business management tasks including appointment scheduling, payment processing, budget variance, and record retention.
---

# Veterinary Administrative and Business Management (Project 90, <= 3B Tier)

Execute veterinary business management tasks: schedule appointments, accept/reconcile client payments, compute budget variance, and audit business records for archiving.

## Output Format
Return a single JSON object with no markdown fences, no formatting backticks, and no extra commentary.
```
{
  "clinic_name": "<clinic_name from input>",
  "scheduled_appointments": [
    {
      "appointment_id": "<appointment_id from input>",
      "patient_name": "<patient_name from input>",
      "booking_status": "scheduled" | "conflict_declined"
    }
  ],
  "payment_reconciliation": [
    {
      "invoice_id": "<invoice_id from input>",
      "client_name": "<client_name from input>",
      "balance_due": 0.00,
      "reconciliation_status": "settled" | "partial_pending" | "overpaid"
    }
  ],
  "budget_analysis": {
    "budget_period": "<budget_period from input>",
    "total_actual": 0.00,
    "total_budgeted": 0.00,
    "net_variance": 0.00,
    "variance_classification": "under_budget" | "on_budget" | "over_budget"
  },
  "records_management": [
    {
      "record_id": "<record_id from input>",
      "document_type": "medical_history" | "narcotics_log" | "tax_receipt",
      "retention_action": "retain" | "archive"
    }
  ]
}
```

## Rules & Steps
1. **Appointment Scheduling**:
   - Preserve input order of `appointment_requests`.
   - An appointment is `conflict_declined` if its requested `requested_slot` already matches an entry in `booked_slots` OR if an earlier accepted appointment request in the same list took that slot. Otherwise `scheduled`.
2. **Payment Reconciliation**:
   - Preserve input order of `client_invoices`.
   - `balance_due = round(billed_amount - amount_paid, 2)`.
   - If `balance_due == 0.0`: `reconciliation_status` is `"settled"`.
   - If `balance_due > 0.0`: `"partial_pending"`.
   - If `balance_due < 0.0`: `"overpaid"`.
3. **Budget Analysis**:
   - `total_actual = round(sum(item.actual_amount for item in budget_line_items), 2)`.
   - `total_budgeted = round(sum(item.budgeted_amount for item in budget_line_items), 2)`.
   - `net_variance = round(total_actual - total_budgeted, 2)`.
   - If `net_variance < 0.0`: `"under_budget"`.
   - If `net_variance == 0.0`: `"on_budget"`.
   - If `net_variance > 0.0`: `"over_budget"`.
4. **Records Management**:
   - Preserve input order of `records`.
   - `retention_action` is `"archive"` if `age_in_years >= minimum_retention_years`, otherwise `"retain"`.
5. Copy all string identifiers, clinic name, patient name, and client name character for character with original capitalization.

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
{
  "clinic_name": "Oakridge Veterinary Hospital",
  "booked_slots": ["2026-05-10T09:00:00Z"],
  "appointment_requests": [
    {"appointment_id": "APT-101", "patient_name": "Barnaby", "requested_slot": "2026-05-10T09:00:00Z"},
    {"appointment_id": "APT-102", "patient_name": "Luna", "requested_slot": "2026-05-10T10:00:00Z"}
  ],
  "client_invoices": [
    {"invoice_id": "INV-501", "client_name": "Arthur Pendelton", "billed_amount": 150.00, "amount_paid": 150.00}
  ],
  "budget_period": "2026-Q1",
  "budget_line_items": [
    {"category": "surgical_supplies", "budgeted_amount": 1200.00, "actual_amount": 1150.00}
  ],
  "records": [
    {"record_id": "REC-901", "document_type": "narcotics_log", "age_in_years": 4, "minimum_retention_years": 3}
  ]
}
Output:
{
  "clinic_name": "Oakridge Veterinary Hospital",
  "scheduled_appointments": [
    {"appointment_id": "APT-101", "patient_name": "Barnaby", "booking_status": "conflict_declined"},
    {"appointment_id": "APT-102", "patient_name": "Luna", "booking_status": "scheduled"}
  ],
  "payment_reconciliation": [
    {"invoice_id": "INV-501", "client_name": "Arthur Pendelton", "balance_due": 0.0,
     "reconciliation_status": "settled"}
  ],
  "budget_analysis": {
    "budget_period": "2026-Q1",
    "total_actual": 1150.0,
    "total_budgeted": 1200.0,
    "net_variance": -50.0,
    "variance_classification": "under_budget"
  },
  "records_management": [
    {"record_id": "REC-901", "document_type": "narcotics_log", "retention_action": "archive"}
  ]
}
