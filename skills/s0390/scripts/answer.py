#!/usr/bin/env python3
from __future__ import annotations


def answer(facts: dict) -> dict:
    return {
        "part_number": facts["part_number"],
        "material": facts["material"],
        "length_mm": float(facts["length_mm"]),
        "tolerance_mm": float(facts["tolerance_mm"]),
    }
