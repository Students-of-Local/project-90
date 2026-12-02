import argparse
import hashlib
import json

LIBRARIES = ["Northside Branch", "Riverside Library", "Eastgate Annex", "Central Hall", "Harbor Branch"]
PERIODS = ["2026-01", "2026-02", "2026-03", "Q1 2026", "March 2026", "2025-Q4"]
TITLES = {
    "book": ["Atlas of Rivers", "Garden Basics", "History of Maps", "Night Sky Guide", "Poetry Anthology", "Local Birds"],
    "dvd": ["Film Archive Set", "Documentary Pack", "Classic Cinema Disc", "Science Series Disc", "Music Concerts"],
    "equipment": ["Projector A2", "Laptop L5", "Camera Kit C1", "Microphone Set M3", "Tablet T9"],
}
CATS = ["book", "dvd", "equipment"]


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def fmt_num(v, style):
    if style % 2 == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def build(seed, n):
    lib = LIBRARIES[h(seed, n, 0) % len(LIBRARIES)]
    period = PERIODS[h(seed, n, 1) % len(PERIODS)]
    style = h(seed, n, 2)
    nlines = 2 + h(seed, n, 3) % 4
    log = []
    used = set()
    for i in range(nlines):
        cat = CATS[(h(seed, n, 10 + i) + i) % 3]
        titles = TITLES[cat]
        title = titles[h(seed, n, 20 + i) % len(titles)]
        k = 0
        while title in used:
            k += 1
            title = titles[(h(seed, n, 20 + i) + k) % len(titles)]
            if k > len(titles):
                title = f"{title} {i}"
                break
        used.add(title)
        checkouts = h(seed, n, 30 + i) % 60 + 1
        overdue = h(seed, n, 40 + i) % (checkouts + 1)
        log.append({"item": title, "category": cat, "checkouts": checkouts, "overdue": overdue})
    facts = {"library": lib, "period": period, "log": log}

    lines = []
    if style % 3 == 0:
        lines.append(f"{lib} circulation log, period {period}.")
    else:
        lines.append(f"Activity log for the period {period}; branch: {lib}.")
    for j, row in enumerate(log):
        ck = fmt_num(row["checkouts"], style + j)
        ov = row["overdue"]
        if (style + j) % 2:
            lines.append(f"- {row['item']} ({row['category']}): {ck} checkouts, {ov} overdue (qty checkouts {ck}).")
        else:
            lines.append(f"- {row['item']} | {row['category']} | checkouts {ck} | overdue {ov}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t617-{n:02d}",
            "sample_no": 617,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
