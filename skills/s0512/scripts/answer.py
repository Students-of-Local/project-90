"""Reference answer for s0512: locate usable geographic databases and decide how to obtain them."""

USABLE_FORMATS = ("shapefile", "geodatabase", "geotiff", "geojson")
OBTAIN = {
    "open_download": "download",
    "request_form": "submit_request",
    "paid": "purchase",
    "agreement": "sign_agreement",
}


def _decide(facts, d):
    if d["theme"] != facts["required_theme"]:
        return "reject_theme"
    if d["coverage_area"] not in (facts["project_area"], facts["project_state"], facts["project_country"]):
        return "reject_area"
    if d["data_year"] < facts["min_year"]:
        return "reject_year"
    if d["resolution_m"] > facts["max_resolution_m"]:
        return "reject_resolution"
    if d["format"] not in USABLE_FORMATS:
        return "reject_format"
    if d["fee"] > facts["fee_limit"]:
        return "reject_fee"
    return "select"


def answer(facts):
    rows = []
    selected = []
    total = 0.0
    for i, d in enumerate(facts["datasets"]):
        dec = _decide(facts, d)
        step = OBTAIN[d["access"]] if dec == "select" else "none"
        rows.append({
            "dataset_id": d["dataset_id"],
            "provider": d["provider"],
            "decision": dec,
            "obtain_step": step,
        })
        if dec == "select":
            selected.append(i)
            total += float(d["fee"])
    best = 0
    best_res = None
    for i in selected:
        r = facts["datasets"][i]["resolution_m"]
        if best_res is None or r < best_res:
            best_res = r
            best = i + 1
    return {
        "datasets": rows,
        "selected_count": len(selected),
        "total_fee": round(total, 2),
        "best_pick": best,
    }
