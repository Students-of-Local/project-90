"""Answer key for s0467: review a panel schedule and cost estimate."""
from __future__ import annotations

from fractions import Fraction

AMPACITY = {"14 AWG": 15, "12 AWG": 20, "10 AWG": 30, "8 AWG": 40,
            "6 AWG": 55, "4 AWG": 70, "3 AWG": 85, "2 AWG": 95}
RESISTANCE = {"14 AWG": "3.14", "12 AWG": "1.98", "10 AWG": "1.24", "8 AWG": "0.778",
              "6 AWG": "0.491", "4 AWG": "0.308", "3 AWG": "0.245", "2 AWG": "0.194"}
HALF_CENT = Fraction(1, 200)


def _f(x) -> Fraction:
    return Fraction(str(x))


def _money(x: Fraction) -> float:
    cents = (x * 100 + Fraction(1, 2)).__floor__()
    return round(cents / 100, 2)


def _circuit(c: dict, limit: Fraction) -> str:
    wire = c["wire"]
    breaker = _f(c["breaker_amps"])
    amps = _f(c["load_va"]) / _f(c["volts"])
    if breaker > AMPACITY[wire]:
        return "wire_too_small_for_breaker"
    needed = amps * Fraction(5, 4) if c["duty"] == "continuous" else amps
    if breaker < needed:
        return "breaker_too_small_for_load"
    vd = 2 * _f(RESISTANCE[wire]) * _f(c["run_ft"]) / 1000 * amps / _f(c["volts"]) * 100
    if vd > limit:
        return "voltage_drop_too_high"
    return "ok"


def _line(l: dict) -> str:
    if abs(_f(l["qty"]) * _f(l["unit_price"]) - _f(l["ext_stated"])) > HALF_CENT:
        return "extension_wrong"
    if _f(l["qty"]) != _f(l["dwg_qty"]):
        return "quantity_differs_from_drawing"
    if _f(l["unit_price"]) != _f(l["book_price"]):
        return "price_differs_from_book"
    return "ok"


def answer(facts: dict) -> dict:
    limit = _f(facts["vd_limit_percent"])
    markup = _f(facts["markup_percent"])
    circuits = facts["circuits"]
    lines = facts["estimate_lines"]

    c_find = [_circuit(c, limit) for c in circuits]
    l_find = [_line(l) for l in lines]

    va_sum = sum(int(c["load_va"]) for c in circuits)
    panel = "panel_total_correct" if va_sum == int(facts["panel_total_va_stated"]) else "panel_total_wrong"

    ext_sum = sum((_f(l["ext_stated"]) for l in lines), Fraction(0))
    sub = "subtotal_correct" if abs(ext_sum - _f(facts["subtotal_stated"])) <= HALF_CENT else "subtotal_wrong"

    expected_total = _f(facts["subtotal_stated"]) * (1 + markup / 100)
    tot = "total_correct" if abs(expected_total - _f(facts["total_stated"])) <= HALF_CENT else "total_wrong"

    corrected = sum((_f(l["dwg_qty"]) * _f(l["book_price"]) for l in lines), Fraction(0)) * (1 + markup / 100)

    fc = sum(1 for f in c_find if f != "ok")
    fl = sum(1 for f in l_find if f != "ok")
    clean = fc == 0 and fl == 0 and panel == "panel_total_correct" and sub == "subtotal_correct" and tot == "total_correct"

    return {
        "project": facts["project"],
        "sheet": facts["sheet"],
        "circuit_reviews": [{"circuit_id": c["circuit_id"], "finding": f} for c, f in zip(circuits, c_find)],
        "panel_total_finding": panel,
        "estimate_reviews": [{"item": l["item"], "finding": f} for l, f in zip(lines, l_find)],
        "subtotal_finding": sub,
        "total_finding": tot,
        "corrected_total": _money(corrected),
        "failed_circuits": fc,
        "failed_lines": fl,
        "disposition": "approve" if clean else "return_for_correction",
    }
