from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    clinic_name = facts["clinic_name"]
    booked_slots = set(facts["booked_slots"])

    scheduled_appointments = []
    for req in facts["appointment_requests"]:
        slot = req["requested_slot"]
        if slot in booked_slots:
            status = "conflict_declined"
        else:
            status = "scheduled"
            booked_slots.add(slot)
        scheduled_appointments.append({
            "appointment_id": req["appointment_id"],
            "patient_name": req["patient_name"],
            "booking_status": status,
        })

    payment_reconciliation = []
    for inv in facts["client_invoices"]:
        billed = float(inv["billed_amount"])
        paid = float(inv["amount_paid"])
        bal = round(billed - paid, 2)
        if bal == 0.0:
            rec_status = "settled"
        elif bal > 0.0:
            rec_status = "partial_pending"
        else:
            rec_status = "overpaid"
        payment_reconciliation.append({
            "invoice_id": inv["invoice_id"],
            "client_name": inv["client_name"],
            "balance_due": bal,
            "reconciliation_status": rec_status,
        })

    total_budgeted = round(sum(float(item["budgeted_amount"]) for item in facts["budget_line_items"]), 2)
    total_actual = round(sum(float(item["actual_amount"]) for item in facts["budget_line_items"]), 2)
    net_var = round(total_actual - total_budgeted, 2)
    if net_var < 0.0:
        var_class = "under_budget"
    elif net_var == 0.0:
        var_class = "on_budget"
    else:
        var_class = "over_budget"

    budget_analysis = {
        "budget_period": facts["budget_period"],
        "total_actual": total_actual,
        "total_budgeted": total_budgeted,
        "net_variance": net_var,
        "variance_classification": var_class,
    }

    records_mgmt = []
    for rec in facts["records"]:
        age = int(rec["age_in_years"])
        min_ret = int(rec["minimum_retention_years"])
        action = "archive" if age >= min_ret else "retain"
        records_mgmt.append({
            "record_id": rec["record_id"],
            "document_type": rec["document_type"],
            "retention_action": action,
        })

    return {
        "clinic_name": clinic_name,
        "scheduled_appointments": scheduled_appointments,
        "payment_reconciliation": payment_reconciliation,
        "budget_analysis": budget_analysis,
        "records_management": records_mgmt,
    }
