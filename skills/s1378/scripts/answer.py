from __future__ import annotations


def answer(facts):
    batch_id = facts["batch_id"]
    calc_type = facts["calc_type"]
    target = float(facts["target_quantity_kg"])
    yield_pct = float(facts["yield_percent"])
    ratio = float(facts["feed_ratio"])
    if calc_type == "requirement":
        value = target * ratio / (yield_pct / 100.0)
    else:
        value = target * (yield_pct / 100.0)
    return {"batch_id": batch_id, "calc_type": calc_type, "value_kg": round(value, 2)}
