"""Answer key for s1325: verify database records against a field scan."""
from __future__ import annotations


def _norm(s):
    return " ".join(str(s).split()).lower()


def answer(facts):
    results = []
    verified = 0
    for r in facts["records"]:
        if r["field_status"] == "not_found":
            d = "not_found_in_field"
        else:
            bad = []
            if _norm(r["db_model"]) != _norm(r["field_model"]):
                bad.append("model_mismatch")
            if _norm(r["db_serial"]) != _norm(r["field_serial"]):
                bad.append("serial_mismatch")
            if _norm(r["db_rack"]) != _norm(r["field_rack"]):
                bad.append("location_mismatch")
            if not bad:
                d = "verified"
            elif len(bad) == 1:
                d = bad[0]
            else:
                d = "multiple_mismatch"
        if d == "verified":
            verified += 1
        results.append({"asset_tag": r["asset_tag"], "decision": d})
    return {
        "site": facts["site_name"],
        "results": results,
        "verified_count": verified,
        "exception_count": len(results) - verified,
    }
