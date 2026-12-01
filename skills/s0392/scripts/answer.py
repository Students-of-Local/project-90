from __future__ import annotations


def answer(facts: dict) -> dict:
    length = float(facts["length_m"])
    width = float(facts["width_m"])
    height = float(facts["height_m"])
    material = facts["material"]
    if material == "concrete":
        quantity = round(length * width * height, 2)
        unit = "m3"
    else:
        quantity = round(length * width, 2)
        unit = "m2"
    return {
        "structure": facts["structure"],
        "dimensions": {"length_m": length, "width_m": width, "height_m": height},
        "materials": [{"material": material, "quantity": quantity, "unit": unit}],
    }
