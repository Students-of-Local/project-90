from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "work_order_id": facts["work_order_id"],
        "client": facts["client"],
        "report_type": facts["report_type"],
        "result": facts["result"],
        "interval_days": int(facts["interval_days"]),
    }
