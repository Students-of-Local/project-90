from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "master_title": facts["master_title"],
        "printer_name": facts["printer_name"],
        "method": facts["method"],
        "date_sent": facts["date_sent"],
        "confirmed": facts["confirmed"],
    }
