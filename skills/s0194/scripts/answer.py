from __future__ import annotations

import datetime

DESIGNATION_SUMMARY = {
    "general_fund": "general fund gift received",
    "capital_campaign": "capital campaign gift received",
    "scholarship": "scholarship gift received",
    "program": "program gift received",
}


def answer(facts: dict) -> dict:
    gift_date = datetime.date.fromisoformat(facts["gift"]["date"])
    send = gift_date + datetime.timedelta(days=7)
    method = "email" if facts["donor"]["salutation_style"] == "informal" else "mail"
    return {
        "salutation": facts["donor"]["name"],
        "gift_summary": DESIGNATION_SUMMARY[facts["gift"]["designation"]],
        "send_date": send.isoformat(),
        "delivery_method": method,
        "signature": {
            "name": facts["sender"]["name"],
            "title": facts["sender"]["title"],
        },
    }
