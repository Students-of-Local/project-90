from __future__ import annotations


def answer(facts):
    readings = facts["readings"]
    mean = round(sum(readings) / len(readings), 2)
    return {
        "station_id": facts["station_id"],
        "parameter": facts["parameter"],
        "period_start": facts["period_start"],
        "period_end": facts["period_end"],
        "unit": facts["unit"],
        "record_count": len(readings),
        "mean_value": mean,
        "recipient_category": facts["recipient_category"],
    }
