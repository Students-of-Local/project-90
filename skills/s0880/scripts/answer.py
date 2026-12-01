def answer(facts):
    return {
        "booking_id": facts["booking_id"],
        "prisoner_name": facts["prisoner_name"],
        "date_of_birth": facts["date_of_birth"],
        "charges": [
            {"description": c["description"], "severity": c["severity"]}
            for c in facts["charges"]
        ],
    }
