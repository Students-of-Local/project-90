from __future__ import annotations


def answer(facts):
    encrypted = facts["encryption_status"] == "encrypted"
    ok = facts["unauthorized_access_events"] == 0 and encrypted
    access_bad = facts["unauthorized_access_events"] > 0
    enc_bad = not encrypted
    if not access_bad and not enc_bad:
        rem = "none"
    elif access_bad and enc_bad:
        rem = "both"
    elif access_bad:
        rem = "access_review"
    else:
        rem = "encryption_upgrade"
    return {
        "facility": facts["facility"],
        "records_reviewed": facts["records_reviewed"],
        "unauthorized_access_events": facts["unauthorized_access_events"],
        "encryption_status": facts["encryption_status"],
        "confidentiality_maintained": "yes" if ok else "no",
        "remediation_required": rem,
    }
