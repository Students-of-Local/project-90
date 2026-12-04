from __future__ import annotations


def answer(facts: dict) -> dict:
    counted = facts["units_counted"]
    logged = facts["units_logged"]
    if counted < logged:
        reordered = logged - counted
        status = "short"
    elif counted > logged:
        reordered = 0
        status = "over"
    else:
        reordered = 0
        status = "matches"
    return {
        "facility": facts["facility"],
        "report_date": facts["report_date"],
        "animals_recorded": facts["animals_recorded"],
        "animals_fed": facts["animals_fed"],
        "supply_item": facts["supply_item"],
        "units_on_hand": counted,
        "units_reordered": reordered,
        "reconciled": status,
    }
