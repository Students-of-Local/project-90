def answer(facts):
    chart = facts["chart"]
    lines = facts["cargo_lines"]
    totals = {row["compartment_code"]: 0.0 for row in chart}
    for line in lines:
        code = line["compartment_code"]
        if code in totals:
            totals[code] += line["quantity"] * line["unit_weight_lb"]
    out = []
    for row in chart:
        code = row["compartment_code"]
        total = round(totals[code], 1)
        max_load = row["max_load_lb"]
        if total > max_load:
            status = "over_limit"
        elif total == max_load:
            status = "at_limit"
        else:
            status = "within_limit"
        out.append({
            "compartment_code": code,
            "total_load_lb": total,
            "max_load_lb": max_load,
            "status": status
        })
    return {
        "aircraft_registration": facts["aircraft_registration"],
        "compartments": out
    }