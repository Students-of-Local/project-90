from __future__ import annotations

SENTENCES = {
    "met": "Objective met at target criterion.",
    "progressing": "Objective progressing toward target criterion.",
    "not_progressing": "Objective not progressing toward target criterion.",
}


def answer(facts):
    objectives = []
    for obj in facts["objectives"]:
        status = obj["status"]
        objectives.append({
            "objective_id": obj["objective_id"],
            "status": status,
            "documentation": SENTENCES[status],
        })
    return {"client_code": facts["client_code"], "objectives": objectives}
