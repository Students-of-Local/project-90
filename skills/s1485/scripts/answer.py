from __future__ import annotations


def answer(facts):
    findings = []
    compliant = 0
    non_compliant = 0
    for req in facts["requirements"]:
        if req["meets_standard"] == "yes":
            status = "compliant"
            compliant += 1
        else:
            status = "non_compliant"
            non_compliant += 1
        if req["program_coverage"] == "absent":
            status = "not_addressed"
        findings.append({
            "requirement_id": req["requirement_id"],
            "program_element": req["program_element"],
            "status": status,
        })
    return {
        "program_name": facts["program"]["name"],
        "findings": findings,
        "compliant_count": compliant,
        "non_compliant_count": non_compliant,
    }
