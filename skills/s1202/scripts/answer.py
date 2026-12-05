"""Reference answer for s1202: build the record entry for a receiving/shipping/production document."""
from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _q2(d):
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def answer(facts):
    out_lines = []
    tot_counted = 0
    tot_accepted = 0
    tot_weight = Decimal("0")
    tot_value = Decimal("0")
    out_of_limits = 0
    for ln in facts["lines"]:
        counted = int(ln["quantity_counted"])
        rejected = int(ln["quantity_rejected"])
        accepted = counted - rejected
        weight = _q2(_d(counted) * _d(ln["unit_weight"]))
        value = _q2(_d(accepted) * _d(ln["unit_value"]))
        reading = _d(ln["test_reading"])
        if reading < _d(ln["spec_min"]):
            status = "below_min"
        elif reading > _d(ln["spec_max"]):
            status = "above_max"
        else:
            status = "within_limits"
        if status != "within_limits":
            out_of_limits += 1
        if rejected == 0:
            disp = "accept_all"
        elif rejected == counted:
            disp = "reject_all"
        else:
            disp = "partial_accept"
        tot_counted += counted
        tot_accepted += accepted
        tot_weight += weight
        tot_value += value
        out_lines.append({
            "item_code": ln["item_code"],
            "description": ln["description"],
            "material_type": ln["material_type"],
            "quantity_counted": counted,
            "quantity_rejected": rejected,
            "quantity_accepted": accepted,
            "quality_grade": ln["quality_grade"],
            "test_reading": float(reading),
            "test_status": status,
            "line_weight": float(weight),
            "line_value": float(value),
            "disposition": disp,
        })
    return {
        "record_type": facts["record_type"],
        "document_number": facts["document_number"],
        "party": facts["party"],
        "weight_unit": facts["weight_unit"],
        "lines": out_lines,
        "total_counted": tot_counted,
        "total_accepted": tot_accepted,
        "total_weight": float(_q2(tot_weight)),
        "total_value": float(_q2(tot_value)),
        "lines_out_of_limits": out_of_limits,
    }
