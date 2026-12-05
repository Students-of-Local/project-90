from __future__ import annotations


def answer(facts):
    return {
        "requester": facts["requester"],
        "request_type": facts["request_type"],
        "station": facts["station"],
        "period_start": facts["period_start"],
        "period_end": facts["period_end"],
        "record_count": int(facts["record_count"]),
        "total_volume": facts["total_volume"],
    }
