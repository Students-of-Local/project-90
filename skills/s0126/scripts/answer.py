from __future__ import annotations


def _r(x):
    return round(float(x), 6)


def answer(facts):
    bs = facts["balance_sheet"]
    ln = facts["loans"]
    ie = facts["income_expense"]
    assets = bs["cash_and_due"] + bs["securities"] + bs["net_loans_stated"] + bs["premises"] + bs["other_assets"]
    liabs = bs["deposits"] + bs["borrowings"] + bs["other_liabilities"]
    balanced = (assets == liabs + bs["equity_stated"]) and (assets == bs["total_assets_stated"])
    loan_net = ln["loan_file_gross_total"] - ln["allowance"]
    recon = "reconciled" if loan_net == bs["net_loans_stated"] else "difference"
    ni = ie["interest_income"] - ie["interest_expense"] + ie["noninterest_income"] - ie["noninterest_expense"]
    ta_ok = assets == bs["total_assets_stated"]
    tl_ok = liabs == bs["total_liabilities_stated"]
    ni_ok = ni == ie["net_income_stated"]
    findings = [
        {"item": "total_assets", "status": "confirmed" if ta_ok else "not_confirmed"},
        {"item": "total_liabilities", "status": "confirmed" if tl_ok else "not_confirmed"},
        {"item": "balance_identity", "status": "confirmed" if balanced else "not_confirmed"},
        {"item": "loan_file_total", "status": "confirmed" if recon == "reconciled" else "not_confirmed"},
        {"item": "documentation", "status": "confirmed" if ln["documentation_status"] == "complete" else "not_confirmed"},
        {"item": "collateral", "status": "confirmed" if ln["collateral_status"] == "perfected" else "not_confirmed"},
        {"item": "net_income", "status": "confirmed" if ni_ok else "not_confirmed"},
    ]
    return {
        "institution": facts["institution"]["name"],
        "total_assets_recomputed": _r(assets),
        "total_liabilities_recomputed": _r(liabs),
        "balance_identity": "balanced" if balanced else "unbalanced",
        "loan_reconciliation": recon,
        "net_income_recomputed": _r(ni),
        "findings": findings,
    }
