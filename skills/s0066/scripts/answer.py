"""Answer key for s0066: compliance review of draft offering or marketing items."""


def answer(facts):
    filed = {
        "expense_ratio": facts["filed_expense_ratio"],
        "return_1y": facts["filed_return_1y"],
        "return_5y": facts["filed_return_5y"],
        "return_10y": facts["filed_return_10y"],
    }
    limit = facts["max_data_age_days"]
    out_items = []
    flagged = 0
    prohibited = False
    for it in facts["items"]:
        if it["wording"] == "guarantee_claim":
            finding = "prohibited_claim"
            prohibited = True
        elif abs(float(it["stated_value"]) - float(filed[it["metric"]])) > 0.0049:
            finding = "figure_mismatch"
        elif it["legend"] == "missing":
            finding = "missing_legend"
        elif it["data_age_days"] > limit:
            finding = "stale_data"
        else:
            finding = "ok"
        if finding != "ok":
            flagged += 1
        out_items.append({"item_id": it["item_id"], "finding": finding})
    if prohibited:
        overall = "do_not_release"
    elif flagged > 0:
        overall = "revise_and_resubmit"
    else:
        overall = "cleared"
    return {
        "fund_name": facts["fund_name"],
        "document_type": facts["document_type"],
        "items": out_items,
        "items_flagged": flagged,
        "overall_decision": overall,
    }
