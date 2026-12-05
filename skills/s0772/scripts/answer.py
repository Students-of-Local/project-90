"""Reference answer for s0772: build the patient medication profile."""
from __future__ import annotations

from datetime import date, timedelta

GRACE_DAYS = 30


def answer(facts):
    as_of = date.fromisoformat(facts["as_of_date"])
    allergy_set = {a.strip().lower() for a in facts["allergies"]}
    allergy_set.discard("nkda")
    meds = []
    active_count = 0
    alert_count = 0
    for rx in facts["prescriptions"]:
        last = date.fromisoformat(rx["last_fill_date"])
        days = int(rx["days_supply"])
        end = last + timedelta(days=days)
        active = (
            rx["order_status"] == "active_order"
            and as_of <= end + timedelta(days=GRACE_DAYS)
        )
        alert = rx["drug_class"].strip().lower() in allergy_set
        if active:
            active_count += 1
        if alert:
            alert_count += 1
        meds.append({
            "rx_number": rx["rx_number"],
            "drug": rx["drug"],
            "drug_class": rx["drug_class"],
            "last_fill_date": rx["last_fill_date"],
            "days_supply": days,
            "order_status": rx["order_status"],
            "on_profile_before": rx["profile_entry"],
            "supply_end_date": end.isoformat(),
            "list_status": "active" if active else "inactive",
            "allergy_alert": "yes" if alert else "no",
            "entry_action": "update_entry" if rx["profile_entry"] == "listed" else "add_entry",
        })
    return {
        "patient_name": facts["patient_name"],
        "profile_action": "create_profile" if facts["profile_status"] == "new_patient" else "update_profile",
        "as_of_date": facts["as_of_date"],
        "allergies": list(facts["allergies"]),
        "medications": meds,
        "active_count": active_count,
        "alert_count": alert_count,
    }
