"""Compute the expected answer for s0894 from facts."""


def answer(facts):
    claims_out = []
    confirmed = 0
    for c in facts["claims"]:
        corr = c["corroborating_sources"]
        contr = c["contradicting_sources"]
        if corr >= 1 and contr == 0:
            status = "confirmed"
            confirmed += 1
        elif contr >= 1 and corr == 0:
            status = "contradicted"
        else:
            status = "unverified"
        claims_out.append({
            "claim_id": c["claim_id"],
            "status": status,
            "corroborating_sources": corr,
        })
    total = len(claims_out)
    if total and confirmed == total:
        overall = "validated"
    elif confirmed == 0:
        overall = "not_validated"
    else:
        overall = "partially_validated"
    return {
        "report_id": facts["report_id"],
        "overall_status": overall,
        "claims": claims_out,
    }
