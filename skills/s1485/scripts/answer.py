from __future__ import annotations


def answer(facts):
    findings = []
    for req in facts["requirements"]:
        status = "compliant" if req["meets_standard"] == "yes" else "non_compliant"
        findings.append({"item_id": req["item_id"], "status": status})
    return {
        "carrier": facts["carrier"],
        "document_type": facts["document_type"],
        "regulation": facts["regulation"],
        "findings": findings,
    }
