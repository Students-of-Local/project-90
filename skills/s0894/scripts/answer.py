"""Computes the expected validation result from facts. No randomness, no I/O."""
from __future__ import annotations


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def answer(facts: dict) -> dict:
    claims_out = []
    for claim in facts["claims"]:
        subj = _norm(claim["subject"])
        assertion = claim["assertion"]
        stated = _norm(claim["stated_value"])
        support = 0
        contra = 0
        for src in facts["sources"]:
            for obs in src["observations"]:
                if _norm(obs["subject"]) != subj or obs["assertion"] != assertion:
                    continue
                if _norm(obs["observed_value"]) == stated:
                    support += 1
                else:
                    contra += 1
        if contra > 0:
            status = "contradicted"
        elif support > 0:
            status = "corroborated"
        else:
            status = "unverifiable"
        claims_out.append({
            "claim_id": claim["claim_id"],
            "status": status,
            "supporting_source_count": support,
            "contradicting_source_count": contra,
        })
    statuses = [c["status"] for c in claims_out]
    if statuses and all(s == "corroborated" for s in statuses):
        overall = "validated"
    elif not any(s == "corroborated" for s in statuses):
        overall = "not_validated"
    else:
        overall = "partially_validated"
    return {"report_id": facts["report_id"], "claims": claims_out, "overall_status": overall}
