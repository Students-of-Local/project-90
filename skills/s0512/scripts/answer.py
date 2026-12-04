"""Answer key for s0512: acquisition decision per catalog dataset."""


def _decide(d, min_year, budget):
    if d["coverage"] == "outside_area":
        return "skip_no_coverage"
    if d["year"] < min_year:
        return "skip_outdated"
    if d["format"] == "pdf_map":
        return "skip_not_database"
    acc = d["access"]
    if acc == "restricted":
        return "skip_restricted"
    if acc == "paid":
        if d["price_usd"] > budget:
            return "skip_over_budget"
        return "purchase"
    if acc == "on_request":
        return "request_access"
    return "download_now"


def answer(facts):
    min_year = facts["min_year"]
    budget = facts["budget_usd"]
    results = []
    for d in facts["datasets"]:
        results.append({"name": d["name"], "decision": _decide(d, min_year, budget)})
    return {"results": results}
