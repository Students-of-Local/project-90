from __future__ import annotations


def answer(facts):
    claims = facts["claims"]
    statuses = [c["verdict"] for c in claims]
    if statuses and all(s == statuses[0] for s in statuses):
        overall = statuses[0]
    else:
        overall = "mixed"
    return {
        "report_id": facts["report_id"],
        "overall_status": overall,
        "corroborating_sources": int(facts["corroborating_sources"]),
        "claims": [
            {"claim_id": c["claim_id"], "status": c["verdict"], "source_id": c["source_id"]}
            for c in claims
        ],
    }
