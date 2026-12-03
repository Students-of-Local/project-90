"""Reference answer for s0512: locate matching geographic databases and name how to obtain each."""
from __future__ import annotations

ACTIONS = {
    "open_download": "download",
    "request_required": "submit_request",
    "paid_license": "buy_license",
    "unavailable": "none",
}


def answer(facts):
    areas = {facts["study_area"], facts["state_name"], facts["country_name"]}
    out = []
    count = 0
    for d in facts["datasets"]:
        ok = (
            d["coverage_area"] in areas
            and d["theme"] == facts["required_theme"]
            and d["release_year"] >= facts["min_year"]
        )
        if ok:
            count += 1
            action = ACTIONS[d["access"]]
        else:
            action = "none"
        out.append({"name": d["name"], "match": "match" if ok else "no_match", "action": action})
    return {"datasets": out, "match_count": count}
