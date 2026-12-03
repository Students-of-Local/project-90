from __future__ import annotations


def answer(facts):
    return {
        "project_name": facts["project_name"],
        "site_id": facts["site_id"],
        "phase": facts["phase"],
        "percent_complete": facts["percent_complete"],
        "open_items": facts["open_items"],
        "next_milestone_date": facts["next_milestone_date"],
    }
