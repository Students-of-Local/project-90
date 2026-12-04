import argparse
import hashlib
import json
import sys

SEED_TASK_ID = "21505"

AREAS = ["revenue", "receivables", "inventory", "payables", "payroll", "fixed_assets", "cash"]
AREA_CUES = {
    "revenue": ["Revenue", "Sales"],
    "receivables": ["Accounts receivable", "A/R"],
    "inventory": ["Inventory", "Stock count"],
    "payables": ["Accounts payable", "A/P"],
    "payroll": ["Payroll", "Wages"],
    "fixed_assets": ["Fixed assets", "Property and equipment"],
    "cash": ["Cash", "Bank"],
}
ENTITIES = ["Harbor Supply Co", "Quillon Tools Ltd", "Ardent Freight Co", "Birch Lane Foods Ltd",
            "Northgate Parts Co", "Silverleaf Dental Ltd", "Keystone Print Co", "Mariner Textiles Ltd"]
DATES = ["2025-12-31", "2026-06-30", "2025-09-30", "2026-03-31"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(x, comma):
    if comma:
        return f"{x:,.2f}" if x != int(x) else f"{int(x):,}"
    return f"{x:.2f}" if x != int(x) else str(int(x))


def build(seed, n):
    k = h(seed, n)
    entity = ENTITIES[k % len(ENTITIES)]
    period = DATES[(k // 7) % len(DATES)]
    materiality = 2000 + (k % 40) * 250
    trivial = max(10, materiality // (10 + (k % 5)))
    count = 3 + (k % 6)
    items = []
    for i in range(count):
        ki = h(seed, n, f"item{i}")
        area = AREAS[ki % len(AREAS)]
        recorded = round(500 + (ki % 90000) + (ki % 100) / 100, 2)
        mode = (ki // 11) % 4
        if mode == 0:
            diff = 0.0
        elif mode == 1:
            diff = trivial * 0.5
        elif mode == 2:
            diff = materiality * 0.4 + (ki % 500)
        else:
            diff = materiality * 1.3 + (ki % 800)
        sign = -1 if (ki // 3) % 2 else 1
        verified = round(recorded + sign * diff, 2)
        items.append({"ref": f"W-{100 + i * 7 + (k % 9)}", "area": area,
                      "recorded": recorded, "verified": verified})
    return entity, period, materiality, trivial, items, k


def render(seed, n, entity, period, materiality, trivial, items, k):
    comma = (k % 2) == 0
    lines = []
    lead = (k // 5) % 2 == 0
    head = f"Audit testing workpaper for {entity}, period ended {period}."
    if lead:
        lines.append(head)
        lines.append(f"Overall materiality {fmt_num(materiality, comma)} dollars; clearly trivial threshold {fmt_num(trivial, comma)} dollars.")
    else:
        lines.append(f"Workpaper header: materiality is {fmt_num(materiality, comma)} dollars and the trivial threshold {fmt_num(trivial, comma)} dollars for {entity}, year end {period}.")
    lines.append("Ref | Account area | Per ledger | Per support")
    for it in items:
        cue = AREA_CUES[it["area"]][(k + len(it["ref"])) % 2]
        lines.append(f"{it['ref']} | {cue} | {fmt_num(it['recorded'], comma)} | {fmt_num(it['verified'], comma)}")
    return "\n".join(lines)


def make_rows(seed, per_task):
    rows = []
    for n in range(per_task):
        entity, period, mat, triv, items, k = build(seed, n)
        text = render(seed, n, entity, period, mat, triv, items, k)
        facts = {
            "entity": entity,
            "period_end": period,
            "materiality": float(mat),
            "trivial_threshold": float(triv),
            "items": items,
        }
        rows.append({
            "id": f"d-s{seed}-t{SEED_TASK_ID}-{n:02d}",
            "sample_no": 221,
            "input": text,
            "facts": facts,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for r in make_rows(a.seed, a.per_task):
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
