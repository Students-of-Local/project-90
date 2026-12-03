from __future__ import annotations


def answer(facts: dict) -> dict:
    status = "open_items" if facts["status"] == "open_items" else "clear"
    return {
        "commitment_no": facts["commitment_no"],
        "parcel_id": facts["parcel_id"],
        "vested_owner": facts["vested_owner"],
        "policy_amount": int(round(facts["purchase_price"])),
        "exceptions": list(facts["exceptions"]),
        "requirements": list(facts["requirements"]),
        "status": status,
    }
