from __future__ import annotations


def answer(facts):
    bs = facts["balance_sheet"]
    inc = facts["income_statement"]
    total_assets = bs["cash"] + bs["loans_net"] + bs["securities"] + bs["other_assets"]
    total_liabilities = bs["deposits"] + bs["borrowings"] + bs["other_liabilities"]
    nii = inc["interest_income"] - inc["interest_expense"]
    pretax = nii + inc["noninterest_income"] - inc["noninterest_expense"]
    reconciles = "yes" if total_assets == total_liabilities + bs["equity"] else "no"
    return {
        "institution": facts["institution"]["name"],
        "total_assets": int(total_assets),
        "total_liabilities": int(total_liabilities),
        "net_interest_income": int(nii),
        "net_income_before_tax": int(pretax),
        "balance_sheet_reconciles": reconciles,
        "loan_review_status": facts["loan_file"]["review_status"],
    }
