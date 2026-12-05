"""Answer key for s1325: database verification against field readings."""
from __future__ import annotations


def _same(a, b):
    return str(a).strip().lower() == str(b).strip().lower()


def _decide(r):
    if r["field_check"] == "not_found":
        return "missing_in_field" if r["db_status"] == "active" else "verified"
    if r["db_status"] == "retired":
        return "retired_but_present"
    serial_ok = _same(r["db_serial"], r["field_serial"])
    loc_ok = _same(r["db_location"], r["field_location"])
    if serial_ok and loc_ok:
        return "verified"
    if loc_ok:
        return "serial_mismatch"
    if serial_ok:
        return "location_mismatch"
    return "both_mismatch"


def answer(facts):
    results = []
    for r in facts["records"]:
        results.append({"asset_tag": r["asset_tag"], "decision": _decide(r)})
    verified = sum(1 for x in results if x["decision"] == "verified")
    exceptions = len(results) - verified
    return {
        "results": results,
        "verified_count": verified,
        "exception_count": exceptions,
        "database_status": "clean" if exceptions == 0 else "needs_correction",
    }
