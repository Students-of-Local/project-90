import argparse
import hashlib
import json
import sys

SITES = ["Harbor Supply Co", "Northgate Metals LLC", "Pinecrest Fabrication Inc", "Riverbend Components Ltd", "Summit Plastics Corp"]
QUALITY = [
    ("grade_a", ["grade A", "Grade A", "A-grade"]),
    ("grade_b", ["grade B", "Grade B", "B-grade"]),
    ("reject", ["reject", "Reject", "rejected"]),
]
MATERIAL = [
    ("steel", ["steel", "Steel"]),
    ("copper", ["copper", "Copper"]),
    ("polymer", ["polymer", "Polymer"]),
]
TEST = [
    ("pass", ["test: pass", "PASS", "passed"]),
    ("fail", ["test: fail", "FAIL", "failed"]),
    ("pending", ["test: pending", "PENDING", "awaiting"]),
]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def fmt_int(v, use_comma):
    return f"{v:,}" if use_comma else str(v)


def fmt_money(v):
    return f"${v:.2f}"


def make_lot(seed, n, i):
    lot_id = f"LT-{(h(seed, n, 10 + i) % 9000) + 1000}"
    quantity = (h(seed, n, 20 + i) % 4000) + 5
    q_key, q_cues = pick(seed, n, 30 + i, QUALITY)
    m_key, m_cues = pick(seed, n, 40 + i, MATERIAL)
    weight = round(((h(seed, n, 50 + i) % 900000) + 500) / 100.0, 1)
    t_key, t_cues = pick(seed, n, 60 + i, TEST)
    unit_value = round(((h(seed, n, 70 + i) % 4000) + 50) / 100.0, 2)
    return {
        "lot_id": lot_id,
        "quantity": quantity,
        "quality": q_key,
        "quality_cue": pick(seed, n, 80 + i, q_cues),
        "material": m_key,
        "material_cue": pick(seed, n, 90 + i, m_cues),
        "weight_kg": weight,
        "test_result": t_key,
        "test_cue": pick(seed, n, 100 + i, t_cues),
        "unit_value": unit_value,
    }


def render(seed, n, site, lots):
    layout = h(seed, n, 5) % 3
    comma = h(seed, n, 6) % 2 == 0
    lines = []
    if layout == 0:
        lines.append(f"Shipping and production log - {site}")
        lines.append("Lot | Qty | Grade | Material | Net wt (kg) | Test | Unit value")
        for lt in lots:
            lines.append(
                f"{lt['lot_id']} | {fmt_int(lt['quantity'], comma)} units | {lt['quality_cue']} | "
                f"{lt['material_cue']} | {lt['weight_kg']:,.1f} kg | {lt['test_cue']} | {fmt_money(lt['unit_value'])} each"
            )
    elif layout == 1:
        lines.append(f"Receiving notes from {site}.")
        for lt in lots:
            lines.append(
                f"Lot {lt['lot_id']} arrived with {fmt_int(lt['quantity'], comma)} units of {lt['material_cue']} "
                f"stock, quality {lt['quality_cue']}, net weight {lt['weight_kg']} kg. Test status: {lt['test_cue']}. "
                f"Unit value {fmt_money(lt['unit_value'])}."
            )
    else:
        lines.append(f"Packet for {site}, production records.")
        for lt in lots:
            lines.append(f"Record {lt['lot_id']}:")
            lines.append(f"  material: {lt['material_cue']}")
            lines.append(f"  qty: {fmt_int(lt['quantity'], comma)}")
            lines.append(f"  grade: {lt['quality_cue']}")
            lines.append(f"  weight: {lt['weight_kg']} kg")
            lines.append(f"  result: {lt['test_cue']}")
            lines.append(f"  value per unit: {fmt_money(lt['unit_value'])}")
    return "\n".join(lines)


def facts_of(site, lots):
    return {
        "site": site,
        "lots": [
            {
                "lot_id": lt["lot_id"],
                "quantity": lt["quantity"],
                "quality": lt["quality"],
                "material": lt["material"],
                "weight_kg": lt["weight_kg"],
                "test_result": lt["test_result"],
                "unit_value": lt["unit_value"],
            }
            for lt in lots
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    out = sys.stdout
    for n in range(args.per_task):
        site = SITES[h(seed, n, 1) % len(SITES)]
        count = 1 + (h(seed, n, 2) % 3)
        lots = [make_lot(seed, n, i) for i in range(count)]
        text = render(seed, n, site, lots)
        row = {
            "id": f"d-s{seed}-t1202-{n:02d}",
            "sample_no": 1202,
            "input": text,
            "facts": facts_of(site, lots),
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
