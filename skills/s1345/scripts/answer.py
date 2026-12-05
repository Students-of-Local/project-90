from __future__ import annotations


def answer(facts):
    milestones = facts["milestones"]
    pcts = [float(m["percent_complete"]) for m in milestones]
    overall = round(sum(pcts) / len(pcts), 1) if pcts else 0
    return {
        "project_id": facts["project"]["project_id"],
        "project_name": facts["project"]["project_name"],
        "site_name": facts["site"]["site_name"],
        "report_date": facts["report_date"],
        "overall_percent_complete": overall,
        "milestones": [
            {
                "name": m["name"],
                "status": m["status"],
                "percent_complete": m["percent_complete"],
            }
            for m in milestones
        ],
        "open_items": list(facts["open_items"]),
    }
