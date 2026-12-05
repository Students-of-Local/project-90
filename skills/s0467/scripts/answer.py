from decimal import Decimal, ROUND_HALF_UP

AMPACITY = {"14": 15, "12": 20, "10": 30, "8": 40, "6": 55}


def _d(x):
    return Decimal(str(x))


def _q(d):
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    all_ok = True
    circuit_reviews = []
    for c in facts["circuits"]:
        max_amps = AMPACITY[c["wire_awg"]]
        if c["breaker_amps"] > max_amps:
            finding = "wire_too_small_for_breaker"
        elif _d(c["load_amps"]) > _d(c["breaker_amps"]) * Decimal("0.8"):
            finding = "load_over_80_percent"
        else:
            finding = "conforms"
        if finding != "conforms":
            all_ok = False
        circuit_reviews.append({"circuit_id": c["circuit_id"], "finding": finding})

    estimate_reviews = []
    stated_sum = Decimal("0")
    corrected_sum = Decimal("0")
    for e in facts["estimate_lines"]:
        qty_check = "matches_drawing" if e["estimate_qty"] == e["drawing_count"] else "differs_from_drawing"
        product = _d(e["estimate_qty"]) * _d(e["unit_cost"])
        if abs(_d(e["stated_amount"]) - product) < Decimal("0.005"):
            amt_check = "amount_correct"
        else:
            amt_check = "amount_wrong"
        corrected = _q(_d(e["drawing_count"]) * _d(e["unit_cost"]))
        if qty_check != "matches_drawing" or amt_check != "amount_correct":
            all_ok = False
        stated_sum += _d(e["stated_amount"])
        corrected_sum += corrected
        estimate_reviews.append({
            "item": e["item"],
            "quantity_check": qty_check,
            "amount_check": amt_check,
            "corrected_amount": float(corrected),
        })

    if abs(_d(facts["stated_total"]) - stated_sum) < Decimal("0.005"):
        total_check = "total_foots"
    else:
        total_check = "total_does_not_foot"
        all_ok = False

    return {
        "drawing_number": facts["drawing_number"],
        "circuit_reviews": circuit_reviews,
        "estimate_reviews": estimate_reviews,
        "stated_total_check": total_check,
        "corrected_total": float(_q(corrected_sum)),
        "overall": "approve" if all_ok else "return_for_correction",
    }
