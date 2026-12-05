#!/usr/bin/env python3
"""Compute the carpentry cost estimate from facts."""
from __future__ import annotations


def _r2(x: float) -> float:
    return round(x + 0.0, 2)


def answer(facts: dict) -> dict:
    materials_total = 0.0
    for m in facts["materials"]:
        materials_total += float(m["quantity"]) * float(m["unit_cost"])
    labor_total = float(facts["labor_hours"]) * float(facts["labor_rate"])
    subtotal = materials_total + labor_total
    markup_amount = subtotal * float(facts["markup_percent"]) / 100.0
    total = subtotal + markup_amount
    return {
        "client": facts["client"],
        "job": facts["job"],
        "materials_total": _r2(materials_total),
        "labor_total": _r2(labor_total),
        "subtotal": _r2(subtotal),
        "markup_amount": _r2(markup_amount),
        "total": _r2(total),
    }
