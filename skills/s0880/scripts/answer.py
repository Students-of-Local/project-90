from __future__ import annotations


def answer(facts):
    p = facts["prisoner"]
    return {
        "full_name": p["full_name"],
        "date_of_birth": p["date_of_birth"],
        "sex": p["sex"],
        "booking_number": facts["booking_number"],
        "charges": [
            {"statute": c["statute"], "description": c["description"], "degree": c["degree"]}
            for c in facts["charges"]
        ],
    }
