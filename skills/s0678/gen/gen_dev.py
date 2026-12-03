import argparse
import hashlib
import json
import string

TOPICS = ["nutrition", "textiles", "child_development", "family_finance", "housing"]
CUE_T = {"nutrition": "nutrition", "textiles": "textiles", "child_development": "child development",
         "family_finance": "family finance", "housing": "housing"}
CUE_Y = {"journal_article": "journal article", "book": "monograph", "textbook": "course textbook",
         "report": "agency report"}

TITLES = {
    "nutrition": ["Whole Grains and Satiety", "Plant Proteins in Diets", "Feeding Toddlers", "Sugar and School Lunches",
                  "Reading Food Labels", "Fiber and Gut Health", "Meal Planning for Older Adults",
                  "Iron Intake in Teen Athletes", "Healthy Snacks at Home", "Hydration and Daily Diets",
                  "Vitamin D in Winter Months", "Portion Size and Appetite", "Cooking Legumes at Scale",
                  "Breakfast Habits Across Cultures"],
    "textiles": ["Dyeing with Plant Fibers", "Wool Felting Basics", "Cotton Weave Structures",
                 "Colorfastness Testing Methods", "Sewing Knit Fabrics", "Linen Care and Repair",
                 "Natural Dyes on Silk", "Pattern Drafting for Beginners", "Fiber Blends in Outerwear",
                 "Quilt Construction Techniques", "Fabric Shrinkage Studies", "Spinning Yarn by Hand",
                 "Garment Fit and Alteration", "Stain Removal on Fabrics"],
    "child_development": ["Play and Language Growth", "Sleep Routines in Infancy", "Sibling Rivalry at Home",
                          "Early Literacy in Preschool", "Attachment in the First Year", "Screen Time and Attention",
                          "Toddler Tantrums Explained", "Fine Motor Skills Milestones", "Parenting Styles Compared",
                          "Peer Friendships in Kindergarten", "Bilingual Households and Speech",
                          "Outdoor Play and Learning", "Praise and Motivation in Children",
                          "Transition to Elementary School"],
    "family_finance": ["Household Budgets That Work", "Saving for College Costs", "Managing Credit Card Debt",
                       "Emergency Funds Explained", "Insurance Choices for Families", "Teaching Kids About Money",
                       "Retirement Planning at Midlife", "Grocery Spending Trends", "Reading a Pay Stub",
                       "Tax Basics for Households", "Car Loans and Leases", "Debt Payoff Strategies",
                       "Wills and Estate Basics", "Coping with Job Loss"],
    "housing": ["Affordable Rental Strategies", "Home Energy Retrofits", "Tenant Rights Handbook",
                "Aging in Place Design", "Mortgage Readiness Guide", "Small Space Living", "Fire Safety in Homes",
                "Indoor Air Quality at Home", "Universal Design Kitchens", "Neighborhood Zoning Basics",
                "Moving and Relocation Planning", "Home Maintenance Calendars", "Shared Living Arrangements",
                "Lead Paint and Older Homes"],
}
TEXTBOOKS = {
    "nutrition": ["Foundations of Healthy Eating", "Principles of Food and Diet Science"],
    "textiles": ["Principles of Fabric Science", "Apparel and Fabric Fundamentals"],
    "child_development": ["Essentials of Child Growth", "Understanding Young Children"],
    "family_finance": ["Personal Money Management", "Foundations of Household Economics"],
    "housing": ["Introduction to Home Environments", "Principles of Residential Design"],
}
SURNAMES = ["Okafor", "Brandt", "Lindqvist", "Alvarez", "Chen", "Dubois", "Egan", "Farouk", "Gunnarsson", "Haddad",
            "Ivanova", "Jorgensen", "Kowalski", "Laurent", "Mbeki", "Nakamura", "Ostrowski", "Petrov", "Quintero",
            "Rasmussen", "Sato", "Tanaka", "Underhill", "Vasquez", "Whitlock", "Xu", "Yamada", "Zielinski", "Abara",
            "Bianchi", "Castellano", "Delgado", "Eriksen", "Fontaine", "Grayson", "Holloway", "Iyer", "Janssen",
            "Kapoor", "Lombardi", "Moreau", "Novak", "Okonkwo", "Pereira", "Rinaldi", "Svensson", "Torres", "Umeh",
            "Voss", "Wexler"]
INSTITUTIONS = ["Harbor Valley Extension Service", "Lakeshore County Consumer Bureau",
                "Pinecrest State Cooperative Extension", "Northfield Family Resource Center",
                "Redwood Valley Home Authority", "Granite Bay Extension Service", "Meadowbrook Public Health Office",
                "Summit Ridge Consumer Council", "Cedar Falls Education Agency", "Willow Creek Community Institute"]
PROFS = ["Hargrove", "Pellegrino", "Winslow", "Ashworth", "Calloway", "Dunmore"]
MONTHS = ["Sept.", "Oct.", "Nov.", "Feb.", "March", "April"]

HEADA = {"author": ["Author", "Author / issuer", "Creator"], "title": ["Title", "Item title"],
         "year": ["Year", "Pub. year", "Yr"], "type": ["Type", "Material", "Format"],
         "topic": ["Subject", "Topic", "Heading"], "pages": ["Pages", "Pp.", "Page count"],
         "call": ["Call no."], "status": ["Status", "Availability"]}
LBL = {"author": ["Author", "By", "Creator"], "title": ["Title", "Work"],
       "year": ["Year", "Published", "Pub. year"], "type": ["Type", "Material type", "Format"],
       "topic": ["Subject", "Topic", "Heading"], "pages": ["Pages", "Length", "Extent"],
       "call": ["Call no."]}


class R:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def n(self, m):
        h = hashlib.sha256(f"{self.key}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, seq):
        return seq[self.n(len(seq))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.n(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def spec(cat, r, topic, others, miny, maxp):
    nt = ["journal_article", "book", "report"]
    allt = nt + ["textbook"]
    if cat == "inc":
        return topic, r.pick(nt), miny + 1 + r.n(2024 - miny), 6 + r.n(maxp - 6)
    if cat == "inc_year":
        return topic, r.pick(nt), miny, 6 + r.n(maxp - 5)
    if cat == "inc_pages":
        return topic, r.pick(nt), miny + r.n(2025 - miny), maxp
    if cat == "wrong":
        return r.pick(others), r.pick(allt), 1995 + r.n(30), 5 + r.n(300)
    if cat == "wrong_textbook":
        return r.pick(others), "textbook", 1995 + r.n(30), 200 + r.n(500)
    if cat == "textbook":
        return topic, "textbook", min(2024, miny - 3 + r.n(12)), 200 + r.n(500)
    if cat == "textbook_old":
        return topic, "textbook", miny - 1 - r.n(8), 200 + r.n(500)
    if cat == "old":
        return topic, r.pick(nt), miny - 1 - r.n(12), 6 + r.n(maxp - 6)
    if cat == "old_edge":
        return topic, r.pick(nt), miny - 1, 6 + r.n(maxp - 6)
    if cat == "long":
        return topic, r.pick(nt), miny + r.n(2025 - miny), maxp + 1 + r.n(150)
    if cat == "long_edge":
        return topic, r.pick(nt), miny + r.n(2025 - miny), maxp + 1
    # multi: too old and too long
    return topic, r.pick(["book", "report"]), miny - 1 - r.n(10), maxp + 1 + r.n(150)


def pick_title(r, tk, typ, used):
    avail = [x for x in TITLES[tk] if x not in used]
    if typ == "textbook":
        av = [x for x in TEXTBOOKS[tk] if x not in used]
        if av:
            avail = av
    t = r.pick(avail)
    used.add(t)
    return t


def art(p):
    return "an" if p[0] in "aeiou" else "a"


def make_row(seed, g, k):
    r = R(f"{seed}-{g}")
    topic = TOPICS[g % 5]
    others = [t for t in TOPICS if t != topic]
    miny = 2005 + r.n(14)
    maxp = r.pick([20, 25, 30, 35, 40, 45, 50, 60, 75, 80, 100, 120])
    layout = g % 3
    big = ((g // 3) % 3) != 0
    comma = ((g // 2) % 2) == 0
    lead = (g % 2) == 0

    n = 6 + r.n(4)
    cats = ["inc", "wrong", "textbook", "old", "long", r.pick(["inc_year", "inc_pages"])]
    extras = r.shuffle(["multi", "wrong", "inc", "old_edge", "long_edge", "wrong_textbook", "textbook_old",
                        "inc_year", "inc_pages", "inc"])
    cats += extras[:n - 6]
    cats = r.shuffle(cats)

    surn = r.shuffle(SURNAMES)
    insts = r.shuffle(INSTITUTIONS)
    used = set()
    items = []
    for cat in cats:
        tk, typ, year, pages = spec(cat, r, topic, others, miny, maxp)
        if typ == "report":
            author = insts.pop()
        else:
            s = surn.pop()
            a = r.pick(string.ascii_uppercase)
            if r.n(10) < 3:
                b = r.pick(string.ascii_uppercase)
                author = f"{s}, {a}. {b}."
            else:
                author = f"{s}, {a}."
        title = pick_title(r, tk, typ, used)
        items.append({"author": author, "title": title, "year": year, "type": typ, "topic": tk,
                      "pages": pages, "_cat": cat})
    if big:
        cand = [i for i, it in enumerate(items)
                if it["_cat"] in ("long", "long_edge", "multi", "textbook", "textbook_old", "wrong_textbook")]
        if cand:
            ix = r.pick(cand)
            items[ix]["pages"] = 1000 + r.n(800)
    for it in items:
        del it["_cat"]

    def fp(p):
        return f"{p:,}" if comma else str(p)

    # memo
    t = CUE_T[topic]
    ts = r.pick([f"Topic for the outside reading: {t}.", f"The outside reading assignment this term covers {t}.",
                 f"Subject area: {t}.", f"Students will read further in {t} outside class."])
    ys = r.pick([f"Use only sources published in {miny} or later.", f"Earliest acceptable publication year: {miny}.",
                 f"Nothing published before {miny}, please.", f"Cutoff year {miny} (earlier works are out of date)."])
    ps = r.pick([f"No single reading may run more than {maxp} pages.", f"Page limit per reading: {maxp}.",
                 f"Keep each item to a maximum of {maxp} pp.", f"Length cap: {maxp} pages per source.",
                 f"Anything over a ceiling of {maxp} pages is too long for one week."])
    tb = r.pick(["The required course textbook is already assigned, so leave it off.",
                 "Do not list the course textbook again.",
                 "Skip the course textbook; students own it already."])
    sents = r.shuffle([ts, ys, ps, tb])
    course = f"FCS {200 + r.n(300)}"
    due = f"{r.pick(MONTHS)} {1 + r.n(28)}"
    prof = r.pick(PROFS)
    nn = len(items)

    if layout == 0:
        cols = ["author", "title", "year", "type", "topic", "pages"]
        ex = r.shuffle(["call", "status"])[:1 + r.n(2)]
        cols = r.shuffle(cols + ex)
        heads = {c: r.pick(HEADA[c]) for c in cols}
        lines = [f"ASSIGNMENT MEMO - {course} (outside reading)", f"From: Prof. {prof}    Due: {due}", ""]
        bullet = r.pick(["", "- "])
        for s in sents:
            lines.append(bullet + s)
        lines += ["", f"CATALOG EXPORT, {nn} records, listed order", " | ".join(heads[c] for c in cols),
                  "-" * 40]
        for it in items:
            cell = {"author": it["author"], "title": it["title"], "year": str(it["year"]),
                    "type": CUE_Y[it["type"]], "topic": CUE_T[it["topic"]], "pages": fp(it["pages"]),
                    "call": f"{r.pick(['QA', 'TX', 'HQ', 'HD', 'GT'])}{100 + r.n(900)}.{r.pick(string.ascii_uppercase)}{10 + r.n(90)}",
                    "status": r.pick(["on shelf", "e-reserve", "checked out", "on order"])}
            lines.append(" | ".join(cell[c] for c in cols))
        lines += ["", r.pick(["Export run by library staff; call numbers are shelf locations, not page counts.",
                              "Records appear exactly as exported from the catalog.",
                              "Reserve desk will pull whatever makes the final list."])]
        text = "\n".join(lines)
    elif layout == 1:
        sl = []
        for i, it in enumerate(items):
            a, ti, y, ty, tp, pg = (it["author"], it["title"], it["year"], CUE_Y[it["type"]],
                                    CUE_T[it["topic"]], fp(it["pages"]))
            ti_ = r.n(2) if (lead and i == 0) else r.n(4)
            if ti_ == 0:
                s = f'{a} wrote "{ti}" ({y}), {art(ty)} {ty} on {tp}, running {pg} pages.'
            elif ti_ == 1:
                s = f'{a}, "{ti}", {y}: {ty}, subject {tp}, {pg} pp.'
            elif ti_ == 2:
                s = f'"{ti}" by {a} ({y}) is {art(ty)} {ty} filed under {tp}; it has {pg} pages.'
            else:
                s = f'The {ty} "{ti}" ({a}, {y}) is catalogued under {tp} and is {pg} pages long.'
            sl.append(s)
        memo = f"Memo from Prof. {prof} for {course}, due {due}. " + " ".join(sents)
        if lead:
            text = " ".join(sl) + "\n\n" + memo + "\n\nThe sentences above are the catalog export in listed order."
        else:
            text = memo + "\n\nCandidate sources from the catalog export, in listed order: " + " ".join(sl) + \
                   "\n\nPlease screen every one of them."
    else:
        fields = ["author", "title", "year", "type", "topic", "pages"]
        usecall = r.n(2) == 0
        if usecall:
            fields.append("call")
        fields = r.shuffle(fields)
        lab = {f: r.pick(LBL[f]) for f in fields}
        suffix = r.pick(["", " pages", " pp."])
        recs = []
        for i, it in enumerate(items):
            val = {"author": it["author"], "title": it["title"], "year": str(it["year"]),
                   "type": CUE_Y[it["type"]], "topic": CUE_T[it["topic"]], "pages": fp(it["pages"]) + suffix,
                   "call": f"{r.pick(['QA', 'TX', 'HQ', 'HD', 'GT'])}{100 + r.n(900)}.{r.pick(string.ascii_uppercase)}{10 + r.n(90)}"}
            rec = [f"Record {i + 1}"] + [f"  {lab[f]}: {val[f]}" for f in fields]
            recs.append("\n".join(rec))
        note = r.pick(["Call numbers were re-keyed on export; ignore any shelf codes when screening.",
                       "E-reserve scans are limited to one chapter per record. Check the Pages field for full length.",
                       "Catalog subject headings were assigned by cataloging staff, not by the course instructor."])
        d1 = ["=== Document 1: Assignment memo ===", f"Course {course}, Prof. {prof}, due {due}"] + sents
        parts = ["\n".join(d1)]
        if nn >= 7 and r.n(2) == 0:
            h = nn // 2
            parts.append(f"=== Document 2: Catalog export, page 1 (records 1-{h}) ===\n" + "\n".join(recs[:h]))
            parts.append("=== Document 3: Library note ===\n" + note)
            parts.append(f"=== Document 4: Catalog export, page 2 (records {h + 1}-{nn}) ===\n" + "\n".join(recs[h:]))
        else:
            parts.append(f"=== Document 2: Catalog export, {nn} records ===\n" + "\n".join(recs))
            parts.append("=== Document 3: Library note ===\n" + note)
        text = "\n\n".join(parts)

    facts = {"course_topic": topic, "min_year": miny, "max_pages": maxp, "items": items}
    return {"id": f"d-s{seed}-t678-{k:02d}", "sample_no": 678, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for k in range(a.per_task):
        g = a.seed * a.per_task + k
        print(json.dumps(make_row(a.seed, g, k)))


if __name__ == "__main__":
    main()
