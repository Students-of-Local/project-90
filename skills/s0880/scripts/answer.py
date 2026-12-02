"""Deterministic answer derived from facts."""


def answer(facts):
    p = facts["prisoner"]
    return {
        "full_name": p["full_name"],
        "booking_number": p["booking_number"],
        "date_of_birth": p["date_of_birth"],
        "sex": p["sex"],
        "charges": [
            {"statute": c["statute"], "description": c["description"], "degree": c["degree"]}
            for c in facts["charges"]
        ],
    }
