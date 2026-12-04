from __future__ import annotations


def answer(facts: dict) -> dict:
    out = []
    for f in facts["findings"]:
        out.append({
            "finding_id": f["finding_id"],
            "title": f["title"],
            "affected_asset": f["affected_asset"],
            "severity": f["severity"],
            "status": f["status"],
            "cvss_score": float(f["cvss_base"]),
            "evidence_ref": f["evidence_ref"],
            "remediation": f["fix_category"],
        })
    return {"findings": out}
