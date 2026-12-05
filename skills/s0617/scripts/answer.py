from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "library_name": facts["library_name"],
        "net_circulation": facts["circulation_checkouts"] - facts["circulation_returns"],
        "materials_off_shelf": facts["materials_total"] - facts["materials_on_shelf"],
        "equipment_out_of_service": facts["equipment_total"] - facts["equipment_in_service"],
        "equipment_status": facts["equipment_status"],
    }
