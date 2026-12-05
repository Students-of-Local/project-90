def answer(facts):
    total = facts["claims_total"]
    v = facts["validated_count"]
    c = facts["contradicted_count"]
    u = facts["unverified_count"]
    if c > 0 and v == 0:
        status = "contradicted"
    elif c > 0:
        status = "partially_validated"
    elif v == total:
        status = "validated"
    elif v > 0:
        status = "partially_validated"
    else:
        status = "unverified"
    return {
        "report_id": facts["report_id"],
        "overall_status": status,
        "validated_claims": v,
        "contradicted_claims": c,
        "unverified_claims": u,
    }
