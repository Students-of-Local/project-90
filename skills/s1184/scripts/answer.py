from __future__ import annotations


def answer(facts):
    disputed = float(facts["disputed_amount"])
    due = round(float(facts["invoiced_total"]) - float(facts["paid_total"]), 2)
    priority = "urgent" if facts["urgency"] == "urgent" else "routine"
    return {
        "document_type": facts["document_type"],
        "customer": facts["customer"],
        "reference_number": facts["reference_number"],
        "amount_due": due,
        "amount_disputed": disputed,
        "action_date": facts["event_date"],
        "priority": priority,
    }
