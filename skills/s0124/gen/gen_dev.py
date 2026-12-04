import argparse
import hashlib
import json

TASK_SAMPLE = 124

ENTS = ["c_corporation", "s_corporation", "partnership", "sole_proprietorship", "tax_shelter"]
METHS = ["cash", "accrual", "hybrid"]
BOOKS = ["same", "different"]
CHANGES = ["none", "approved", "unapproved"]
INVS = ["material", "none"]

CUES = {
    "entity_type": {
        "c_corporation": ["C corporation", "C corp"],
        "s_corporation": ["S corporation", "S corp"],
        "partnership": ["partnership"],
        "sole_proprietorship": ["sole proprietorship", "Schedule C filer"],
        "tax_shelter": ["tax shelter"],
    },
    "inventory": {
        "material": ["carries merchandise inventory", "inventory is an income-producing factor"],
        "none": ["no inventory", "services only, no inventory"],
    },
    "method_used": {
        "cash": ["cash method", "cash receipts and disbursements"],
        "accrual": ["accrual method", "accrual basis"],
        "hybrid": ["hybrid method", "combination method"],
    },
    "books_method": {
        "same": ["books kept on the same method as the return", "books agree with return"],
        "different": ["books kept on a different method from the return", "books do not agree with return"],
    },
    "method_change": {
        "none": ["no change in method", "same method as prior year"],
        "approved": ["change filed with consent", "Form 3115 consent granted"],
        "unapproved": ["change made without consent", "no Form 3115 filed"],
    },
}

LIMITS = {2018: 25000000, 2019: 26000000, 2020: 26000000, 2021: 26000000,
          2022: 27000000, 2023: 29000000, 2024: 30000000, 2025: 31000000}
YEARS = sorted(LIMITS)

FIRST = ["Harbor", "Quillon", "Brightwater", "Copperfield", "Alder", "Northgate",
         "Tamarack", "Redwood", "Silverline", "Pinecrest"]
SECOND = ["Supply", "Design", "Machine", "Logistics", "Foods", "Consulting",
          "Builders", "Textile", "Dental", "Print", "Hardware"]
SUFFIX = {
    "c_corporation": ["Inc", "Co"],
    "s_corporation": ["Inc", "Co"],
    "partnership": ["LLC", "LP"],
    "sole_proprietorship": ["Co", "LLC"],
    "tax_shelter": ["LP", "LLC"],
}


def H(seed, n, tag=""):
    s = f"{seed}-{n}" + (f"-{tag}" if tag else "")
    return int(hashlib.sha256(s.encode()).hexdigest()[:10], 16)


def pick(lst, h):
    return lst[h % len(lst)]


def build(seed, n, N):
    idx = seed * N + n

    def hs(tag):
        return H(seed, n, tag)

    entity = ENTS[idx % 5]
    used = METHS[idx % 3]
    books = BOOKS[(idx // 3) % 2]
    inventory = INVS[hs("inv") % 2]
    change = CHANGES[hs("chg") % 3]
    year = YEARS[hs("year") % len(YEARS)]
    limit = LIMITS[year]

    # receipts mode, with boundary cases on both sides
    r = n % 5
    if r == 3:
        mode = "equal"
    elif r == 1:
        mode = "slight_over"
    elif r == 4:
        mode = "slight_under"
    else:
        mode = pick(["under", "far_over", "under", "over"], hs("mode"))
    if mode == "equal":
        avg = limit
    elif mode == "slight_over":
        avg = limit + 1000 * (1 + hs("so") % 7)
    elif mode == "slight_under":
        avg = limit - 1000 * (1 + hs("su") % 7)
    elif mode == "under":
        pct = pick([1, 3, 10, 25, 48, 70, 92], hs("pu"))
        avg = (limit * pct // 100) // 1000 * 1000
    elif mode == "over":
        pct = pick([104, 110, 125], hs("po"))
        avg = (limit * pct // 100) // 1000 * 1000
    else:
        pct = pick([130, 160, 220, 400], hs("pf"))
        avg = (limit * pct // 100) // 1000 * 1000
    u = avg // 100
    k1 = hs("k1") % 9 - 4
    k2 = hs("k2") % 9 - 4
    ys = [avg + u * k1, avg + u * k2, avg - u * (k1 + k2)]
    yrs = [year - 3, year - 2, year - 1]

    name = (pick(FIRST, idx) + " " + pick(SECOND, idx) + " " + pick(SUFFIX[entity], hs("suf")))

    comma = hs("comma") % 2 == 0
    dollar = hs("dollar") % 2 == 0
    abbr = hs("abbr") % 2 == 0
    namefirst = hs("nf") % 2 == 0
    layout = (idx + idx // 3) % 3

    def fmt(v):
        s = f"{v:,}" if comma else str(v)
        return ("$" if dollar else "") + s

    cue = {}
    facts = {"entity_type": entity, "inventory": inventory, "method_used": used,
             "books_method": books, "method_change": change}
    for k, v in facts.items():
        cue[k] = pick(CUES[k][v], hs("cue" + k))

    ref = "WP-" + str(100 + hs("ref") % 900)
    exid = "RA-" + str(1000 + hs("ex") % 9000)

    def order(items):
        return sorted(items, key=lambda it: hs("o" + it[0]))

    lab_avg = pick(["Avg annual GR (3 prior yrs)", "Average annual gross receipts, three prior years"],
                   hs("la") + (0 if abbr else 1))
    lab_lim = pick(["Sec. 448(c) GR limit", "Statutory gross receipts limit"],
                   hs("ll") + (0 if abbr else 1))
    v = hs("var")

    if layout == 0:
        lines = []
        if namefirst:
            lines.append(f"{name} | Revenue agent examination workpaper | {ref}")
        else:
            lines.append(f"REVENUE AGENT EXAMINATION WORKPAPER {ref}")
        items = [
            ("entity", pick(["Entity type", "Filer class"], v), cue["entity_type"]),
            ("year", "Tax year examined", str(year)),
            ("sched", "Gross receipts by year",
             " / ".join(f"{y}: {fmt(x)}" for y, x in zip(yrs, ys))),
            ("avg", lab_avg, fmt(avg)),
            ("limit", lab_lim, fmt(limit)),
            ("inv", pick(["Inventories", "Merchandise and materials"], v // 3), cue["inventory"]),
            ("method", pick(["Method on return", "Overall method used"], v // 5), cue["method_used"]),
            ("books", pick(["Books of account", "Book method check"], v // 7), cue["books_method"]),
            ("change", pick(["Method change record", "Form 3115 status"], v // 11), cue["method_change"]),
            ("examiner", "Examiner ID", exid),
        ]
        if not namefirst:
            items.append(("taxpayer", pick(["Taxpayer", "Taxpayer name"], v // 13), name))
        for key, lab, val in order(items):
            lines.append(f"{lab} | {val}")
        lines.append("Exam type | field examination of accounting records")
        text = "\n".join(lines)
    elif layout == 1:
        if namefirst:
            first = f"{name} is the taxpayer under examination for tax year {year}."
        else:
            first = f"This field examination for tax year {year} covers the taxpayer {name}, workpaper {ref}."
        sents = [
            ("entity", pick([f"The return was filed with the entity recorded as {cue['entity_type']}.",
                             f"Entity classification on file: {cue['entity_type']}."], v)),
            ("sched", f"Gross receipts for the three prior years ({yrs[0]}, {yrs[1]}, {yrs[2]}) were "
                      f"{fmt(ys[0])}, {fmt(ys[1])}, {fmt(ys[2])} in that order, "
                      f"which gives an {'average annual GR' if abbr else 'average annual gross receipts figure'} of {fmt(avg)}."),
            ("limit", pick([f"The statutory limit for that year is {fmt(limit)}.",
                            f"The ceiling under the small-business exception is {fmt(limit)} for the year examined."],
                           v // 3)),
            ("inv", pick([f"Per the intake interview, {cue['inventory']}.",
                          f"On the question of stock on hand, the file notes: {cue['inventory']}."], v // 5)),
            ("method", pick([f"Method used on the return: {cue['method_used']}.",
                             f"The return reports income under the following method: {cue['method_used']}."],
                            v // 7)),
            ("books", pick([f"Book check result: {cue['books_method']}.",
                            f"Comparing the ledgers to the filed return, {cue['books_method']}."], v // 11)),
            ("change", pick([f"Method history: {cue['method_change']}.",
                             f"Per the prior-year comparison, {cue['method_change']}."], v // 13)),
        ]
        text = first + " " + " ".join(s for _, s in order(sents)) + f" Examiner ID {exid}."
    else:
        docs = []
        d1 = [("t", f"Taxpayer: {name}") if True else None,
              ("e", pick(["Entity: ", "Filer class: "], v) + cue["entity_type"]),
              ("y", f"Tax year examined: {year}")]
        if namefirst:
            d1 = [x for x in d1 if x[0] != "t"]
            head = f"{name}\nExamination packet {ref}\n"
        else:
            head = f"Examination packet {ref}\n"
        d1 = order(d1)
        docs.append("[Doc 1 - Taxpayer profile]\n" + "\n".join(s for _, s in d1))
        d2 = [("s" + str(i), f"Tax year {y} gross receipts: {fmt(x)}") for i, (y, x) in enumerate(zip(yrs, ys))]
        d2 += [("a", f"{lab_avg}: {fmt(avg)}"), ("l", f"{lab_lim}: {fmt(limit)}")]
        docs.append("[Doc 2 - Gross receipts schedule]\n" + "\n".join(s for _, s in d2))
        d3 = order([
            ("i", pick(["Interview note: ", "Operations: "], v // 3) + cue["inventory"]),
            ("m", pick(["Return method: ", "Method used on return: "], v // 5) + cue["method_used"]),
        ])
        docs.append("[Doc 3 - Interview memo]\n" + "\n".join(s for _, s in d3))
        d4 = order([
            ("b", pick(["Ledger review: ", "Books: "], v // 7) + cue["books_method"]),
            ("c", pick(["Change record: ", "Method history: "], v // 11) + cue["method_change"]),
            ("x", f"Examiner ID: {exid}"),
        ])
        docs.append("[Doc 4 - Books and method history]\n" + "\n".join(s for _, s in d4))
        text = head + "\n\n".join(docs)

    out_facts = {
        "taxpayer_name": name,
        "entity_type": entity,
        "avg_gross_receipts": avg,
        "gross_receipts_limit": limit,
        "inventory": inventory,
        "method_used": used,
        "books_method": books,
        "method_change": change,
    }
    return {"id": f"d-s{seed}-t124-{n:02d}", "sample_no": TASK_SAMPLE,
            "input": text, "facts": out_facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n, a.per_task)))


if __name__ == "__main__":
    main()
