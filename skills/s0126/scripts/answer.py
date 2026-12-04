from __future__ import annotations


def answer(facts):
    assets = facts["total_assets"]
    liab = facts["total_liabilities"]
    equity = facts["total_equity"]
    return {
        "institution": facts["institution"],
        "assets_equal_liabilities_plus_equity": assets == liab + equity,
        "net_operating_income": facts["net_operating_income"],
        "loans_documented": int(facts["loans_documented"]),
        "loans_missing_documentation": int(facts["loans_missing_documentation"]),
        "documentation_status": facts["documentation_status"],
    }
