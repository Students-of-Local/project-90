from __future__ import annotations


def answer(facts: dict) -> dict:
    cls = facts["customer_class"]
    if cls == "residential":
        billable = float(facts["winter_avg_kgal"])
    else:
        billable = float(facts["metered_kgal"])
    service = round(billable * float(facts["service_rate"]) + float(facts["base_charge"]), 2)
    capacity = round(float(facts["connection_units"]) * float(facts["capacity_rate"]), 2)
    total = round(service + capacity, 2)
    return {
        "customer_class": cls,
        "billable_water_kgal": round(billable, 2),
        "service_charge": service,
        "capacity_fee": capacity,
        "total_charge": total,
    }
