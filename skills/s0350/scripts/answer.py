from __future__ import annotations


def _pct(num: float, den: float) -> float:
    return round(num / den * 100.0, 2)


def answer(facts: dict) -> dict:
    month = facts["report_month"]
    year, mon = month.split("-")
    devices_in = facts["devices"]
    devices_out = []
    total_min = 0
    total_out = 0
    total_inc = 0
    for d in devices_in:
        mins = int(d["minutes_in_month"])
        out = int(d["outage_minutes"])
        inc = int(d["incidents"])
        total_min += mins
        total_out += out
        total_inc += inc
        devices_out.append({
            "device_name": d["device_name"],
            "availability_percent": _pct(mins - out, mins),
            "status": d["status_note"],
        })
    return {
        "report_month": f"{year}-{mon}-01",
        "network_name": facts["network_name"],
        "devices": devices_out,
        "network_availability_percent": _pct(total_min - total_out, total_min),
        "total_outage_minutes": total_out,
        "total_incidents": total_inc,
    }
