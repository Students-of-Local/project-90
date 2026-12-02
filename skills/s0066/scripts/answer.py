from __future__ import annotations


def answer(facts):
    missing = []
    if facts["risk_disclosure_present"] == "no":
        missing.append("risk_disclosure")
    if facts["performance_disclaimer_present"] == "no":
        missing.append("performance_disclaimer")
    if facts["fee_disclosure_present"] == "no":
        missing.append("fee_disclosure")
    excess = round(facts["total_return_pct"] - facts["benchmark_return_pct"], 1)
    return {
        "fund_name": facts["fund_name"],
        "compliant": "no" if missing else "yes",
        "missing_elements": missing,
        "excess_return_pct": excess,
    }
