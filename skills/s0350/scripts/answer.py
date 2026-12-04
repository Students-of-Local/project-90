from __future__ import annotations


def answer(facts):
    sites = [{"site": s["name"], "uptime_percent": s["uptime_percent"]} for s in facts["sites"]]
    return {
        "report_month": facts["report_month"],
        "sites": sites,
        "incidents_by_severity": dict(facts["incidents_by_severity"]),
        "peak_link": facts["peak_link_name"],
        "peak_utilization_percent": facts["peak_utilization_percent"],
    }
