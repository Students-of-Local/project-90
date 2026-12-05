from __future__ import annotations


def _iso(mdy: str) -> str:
    m, d, y = mdy.split("/")
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def answer(facts: dict) -> dict:
    charges = []
    for c in facts["charges"]:
        charges.append({
            "statute": c["statute"],
            "description": c["description"],
            "severity": c["severity"],
            "status": c["status"],
        })
    return {
        "booking_number": facts["booking_number"],
        "prisoner_name": facts["prisoner_name"],
        "date_of_birth": _iso(facts["date_of_birth"]),
        "facility": facts["facility"],
        "charges": charges,
        "charge_count": len(charges),
    }
