"""Answer key for s0066: compliance review of a fund offering or marketing document."""
from __future__ import annotations

REQUIRED = {
    "offering_memorandum": ["risk_factors", "fees_and_expenses", "conflicts_of_interest", "redemption_terms"],
    "marketing_material": ["risk_factors"],
}


def answer(facts):
    fee = float(facts["management_fee_pct"])
    fee_f = []
    for it in facts["fee_statements"]:
        same = abs(float(it["stated_fee_pct"]) - fee) < 1e-9
        fee_f.append({"ref": it["ref"], "action": "ok" if same else "correct_fee"})

    perf_f = []
    for it in facts["performance_claims"]:
        if it["basis"] == "gross_of_fees":
            act = "add_net_figure"
        elif int(it["period_months"]) < 12:
            act = "extend_period"
        elif it["disclaimer"] == "absent":
            act = "add_disclaimer"
        else:
            act = "ok"
        perf_f.append({"ref": it["ref"], "action": act})

    stmt_f = []
    for it in facts["statements"]:
        kind = it["kind"]
        bare = it["caveat"] == "without_caveat"
        if kind == "guarantee":
            act = "remove"
        elif kind == "projection" and bare:
            act = "add_caution"
        elif kind == "testimonial" and bare:
            act = "add_disclosure"
        else:
            act = "ok"
        stmt_f.append({"ref": it["ref"], "action": act})

    present = set(s["section_type"] for s in facts["sections"])
    missing = [s for s in REQUIRED[facts["document_type"]] if s not in present]

    issues = len(missing)
    for group in (fee_f, perf_f, stmt_f):
        issues += sum(1 for g in group if g["action"] != "ok")

    return {
        "fund_name": facts["fund_name"],
        "missing_sections": missing,
        "fee_findings": fee_f,
        "performance_findings": perf_f,
        "statement_findings": stmt_f,
        "issue_count": issues,
        "overall": "approve" if issues == 0 else "revise",
    }
