import argparse
import hashlib
import json

TOPICS = ["nutrition_science", "textile_science", "child_development", "family_finance", "housing_design", "food_safety"]
TOPIC_CUES = {
    "nutrition_science": ["nutrition science", "nutrition"],
    "textile_science": ["textile science", "textiles"],
    "child_development": ["child development", "early childhood"],
    "family_finance": ["family finance", "household budgeting"],
    "housing_design": ["housing design", "housing and interior design"],
    "food_safety": ["food safety", "sanitation"],
}
TYPE_CUES = {
    "journal_article": ["journal article", "peer-reviewed journal"],
    "monograph": ["monograph", "scholarly book"],
    "government_report": ["government report", "agency report"],
    "magazine": ["magazine", "trade magazine"],
    "website": ["website", "web page"],
}
SPEC = ["journal_article", "monograph", "government_report"]
PAGE_RANGE = {"journal_article": (8, 35), "monograph": (25, 90), "government_report": (10, 80), "magazine": (2, 12), "website": (1, 8)}

SUBJ = {
    "nutrition_science": ["Dietary Fiber Intake", "Protein Requirements Across the Lifespan", "Micronutrient Absorption", "Sodium Reduction Strategies", "Glycemic Response to Meals", "Vitamin D Status", "Calcium Balance", "Whole Grain Consumption", "Iron Deficiency Screening", "Omega-3 Fatty Acids", "Meal Timing and Appetite", "Added Sugar Labeling"],
    "textile_science": ["Fiber Finishing", "Dye Uptake in Blended Fibers", "Seam Strength Testing", "Wool Shrinkage Control", "Cotton Fabric Durability", "Synthetic Fiber Recycling", "Moisture Wicking Knits", "Colorfastness Testing", "Flame Resistant Fabrics", "Garment Care Labeling", "Nonwoven Materials", "Yarn Spinning Methods"],
    "child_development": ["Infant Attachment", "Preschool Language Growth", "Sleep Habits in Toddlers", "Play and Early Learning", "Sibling Relationships", "Motor Skill Milestones", "Screen Time in Young Children", "Child Care Quality", "Emotional Regulation in Children", "Parent Coaching Programs", "Kindergarten Readiness", "Toddler Social Skills"],
    "family_finance": ["Emergency Savings", "Household Debt Repayment", "Family Budget Planning", "Credit Score Basics", "Student Loan Management", "Retirement Savings for Families", "Grocery Spending Patterns", "Insurance Choices", "Renting Versus Buying", "Tax Credits for Families", "Cash Flow Tracking", "Consumer Fraud Prevention"],
    "housing_design": ["Small Space Layouts", "Universal Design Features", "Kitchen Remodel Planning", "Natural Lighting", "Accessible Bathrooms", "Energy Efficient Windows", "Color Schemes for Interiors", "Open Plan Living", "Furniture Arrangement", "Home Acoustics", "Affordable Housing Models", "Storage Solutions"],
    "food_safety": ["Cold Chain Handling", "Kitchen Hygiene Audits", "Cross Contamination Control", "Safe Cooking Temperatures", "Foodborne Illness Outbreaks", "Handwashing Compliance", "Leftover Storage Rules", "Allergen Labeling", "Produce Washing Methods", "Pest Control in Kitchens", "Home Canning Safety", "Thermometer Calibration"],
}
FORMS = ["A Practical Review", "Evidence and Practice", "Methods and Findings", "Current Perspectives", "Case Studies", "A Field Guide", "Standards and Practice", "Research Overview", "Teaching Handbook", "Technical Notes", "Community Settings", "Annual Survey"]
SUR = ["Abara", "Brandt", "Castillo", "Delgado", "Eriksen", "Fofana", "Grayson", "Haddad", "Ivanova", "Jensen", "Kowalski", "Lindqvist", "Moreno", "Nakamura", "Okafor", "Pruitt", "Quinn", "Rahman", "Sato", "Tanaka", "Ulrich", "Vasquez", "Whitlock", "Xu", "Yilmaz", "Zielinski", "Barrow", "Costa", "Dunmore", "Ellison", "Farah", "Gallo", "Hendry", "Iyer", "Jalali", "Kessler", "Lopez", "Mbeki", "Novak", "Oyelaran"]
ORGS = ["Harbor Textile Council", "National Household Finance Board", "Midland Extension Service", "Coastal Child Care Agency", "Regional Housing Authority", "Food Protection Bureau", "Lakeside Nutrition Institute", "Summit Family Research Center", "Bayview Consumer Alliance", "Northfield Home Economics Society"]
LOCS = ["Main stacks", "Reserve desk", "Online access", "Branch east", "Branch west"]


class R:
    def __init__(self, seed, n):
        self.k = "%s-%s" % (seed, n)
        self.c = 0

    def next(self, m):
        d = hashlib.sha256(("%s-%d" % (self.k, self.c)).encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.next(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.next(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def make_title(r, topic, used):
    for _ in range(60):
        s = r.pick(SUBJ[topic])
        f = r.pick(FORMS)
        st = r.next(5)
        if st == 0:
            t = s
        elif st == 1:
            t = "%s: %s" % (s, f)
        elif st == 2:
            t = "%s (%s)" % (s, f)
        elif st == 3:
            t = "Understanding " + s
        else:
            t = "Advances in " + s
        if t not in used:
            used.add(t)
            return t
    t = r.pick(SUBJ[topic]) + " Revisited"
    used.add(t)
    return t


def make_author(r, used):
    for _ in range(80):
        if r.next(10) < 3:
            a = r.pick(ORGS)
            key = a
        else:
            sn = r.pick(SUR)
            ini = chr(65 + r.next(26)) + "."
            if r.next(4) == 0:
                ini += " " + chr(65 + r.next(26)) + "."
            a = "%s, %s" % (sn, ini)
            key = sn
        if key not in used:
            used.add(key)
            return a
    return "Zuniga, Q."


def build_item(r, target, ey, mp, at, used_t, used_a):
    others = [t for t in TOPICS if t != at]
    topic = others[r.next(5)] if target == "wrong_topic" else at
    if target == "not_specialized":
        typ = ["magazine", "website"][r.next(2)]
    else:
        typ = SPEC[r.next(3)]
    if target == "too_old":
        year = ey - 1 if r.next(3) == 0 else ey - 1 - r.next(10)
    elif target in ("wrong_topic", "not_specialized"):
        year = ey - 3 + r.next(2024 - ey + 4)
    else:
        year = ey if r.next(4) == 0 else ey + r.next(2024 - ey + 1)

    def within():
        lo, hi = PAGE_RANGE[typ]
        hi = min(hi, mp)
        lo = min(lo, hi)
        return lo + r.next(hi - lo + 1)

    if target == "too_long":
        if r.next(6) == 0:
            typ = "monograph"
            pages = 1000 + r.next(400)
        elif r.next(3) == 0:
            pages = mp + 1
        else:
            pages = mp + 1 + r.next(60)
    elif target == "include":
        pages = mp if r.next(5) == 0 else within()
    else:
        if r.next(4) == 0 and typ in SPEC:
            pages = mp + 1 + r.next(50)
        else:
            pages = within()
    return {
        "title": make_title(r, topic, used_t),
        "author": make_author(r, used_a),
        "year": year,
        "source_type": typ,
        "topic": topic,
        "pages": pages,
    }


def memo_text(style, tc, ey, mp):
    if style == 0:
        return ("Memo from the instructor: for the next unit's outside reading in %s, compile a bibliography of specialized materials. "
                "Use only sources published %d or later, and nothing longer than %d pages.") % (tc, ey, mp)
    if style == 1:
        return "Assignment topic: %s. Earliest publication year: %d. Page limit: %d pages maximum. Specialized materials only." % (tc, ey, mp)
    if style == 2:
        return ("Hi, I am setting an outside reading for my %s course. %d is the oldest publication year I will accept, anything earlier is out. "
                "Nothing over %d pages, that is my ceiling. Please send back an alphabetical list by author.") % (tc, ey, mp)
    if style == 3:
        return ("Reading list request. Subject: %s. Sources must be dated no earlier than %d. Cap the length at %d pages per item; "
                "an item of exactly %d pages is acceptable.") % (tc, ey, mp, mp)
    return ("For the students' outside reading on %s I want specialized materials only, published in %d or after, with a maximum of %d pages each. "
            "Number them by author.") % (tc, ey, mp)


def fmt(x, comma):
    if x >= 1000 and comma:
        return "{:,}".format(x)
    return str(x)


HEAD = {
    "no": ["No.", "#", "Row"],
    "title": ["Title", "Title of work"],
    "author": ["Author", "Author / issuing body", "Creator"],
    "year": ["Year", "Yr", "Pub. year", "Published"],
    "type": ["Type", "Format", "Material type"],
    "topic": ["Subject", "Subject heading", "Topic"],
    "pages": ["Pages", "pp.", "Length (pp.)", "Extent"],
    "loc": ["Location", "Shelf"],
}


def layout_table(r, memo, items, comma, cues):
    keys = r.shuffle(["title", "author", "year", "type", "topic", "pages"])
    if r.next(2) == 0:
        keys.insert(r.next(len(keys) + 1), "loc")
    keys = ["no"] + keys
    hv = {k: r.next(len(HEAD[k])) for k in HEAD}
    lines = [memo, "", "Catalog export, %d records:" % len(items), " | ".join(HEAD[k][hv[k]] for k in keys)]
    for i, it in enumerate(items, 1):
        tcue, scue = cues[i - 1]
        cell = {
            "no": str(i), "title": it["title"], "author": it["author"], "year": str(it["year"]),
            "type": tcue, "topic": scue, "pages": fmt(it["pages"], comma), "loc": LOCS[(i * 7 + it["year"]) % len(LOCS)],
        }
        lines.append(" | ".join(cell[k] for k in keys))
    return "\n".join(lines)


T0 = 'Entry {i}: "{title}" by {author}, {year}, listed as {tc}, subject heading {sc}, {pg} pages.'
T1 = '{author} wrote "{title}" in {year}; the catalog lists it as {tc} on {sc} and gives its length as {pg} pages.'
T2 = 'Record {i} is "{title}" ({author}, {year}), {tc}, filed under {sc}, {pg} pp.'
T3 = 'The {tc} "{title}", written by {author} and published {year}, covers {sc} and runs {pg} pages.'
TT = '{title} ({author}, {year}) is catalog record {i}, listed as {tc} under {sc}, {pg} pages long.'


def layout_prose(r, memo, items, comma, cues):
    mode = r.next(3)
    sents = []
    for i, it in enumerate(items, 1):
        tcue, scue = cues[i - 1]
        if i == 1 and mode == 1:
            t = TT
        elif i == 1 and mode == 2:
            t = T1
        else:
            t = r.pick([T0, T1, T2, T3])
        sents.append(t.format(i=i, title=it["title"], author=it["author"], year=it["year"], tc=tcue, sc=scue, pg=fmt(it["pages"], comma)))
    paras = []
    for k in range(0, len(sents), 3):
        paras.append(" ".join(sents[k:k + 3]))
    body = "\n\n".join(paras)
    if mode == 0:
        return memo + "\n\nThe catalog export lists these candidate sources. " + body
    return body + "\n\nInstructor memo: " + memo


def layout_packet(r, memo, items, comma, cues):
    v = r.next(2)
    recs = []
    ykey = r.pick(["Issued", "Published", "Pub. year"])
    for i, it in enumerate(items, 1):
        tcue, scue = cues[i - 1]
        loc = LOCS[(i * 5 + it["year"]) % len(LOCS)]
        pg = fmt(it["pages"], comma)
        if v == 0:
            recs.append("[%d] %s / %s\n    %s %d; format: %s; subject: %s; extent %s pp.; shelf: %s" % (i, it["title"], it["author"], ykey, it["year"], tcue, scue, pg, loc))
        else:
            recs.append("Rec. %d - %s - %s\n    %s; %s; %s pages; published %d; held at %s" % (i, it["author"], it["title"], tcue, scue, pg, it["year"], loc))
    memo_doc = "From: course instructor\nRe: outside reading list, week 6\n" + memo + "\nI need the list by Friday."
    cat_doc = "\n".join(recs)
    note_doc = "The export lists every record that matched the subject search, including repeats from branch catalogs. Keep the final list in author order."
    docs = [("Instructor memo", memo_doc), ("Catalog export (%d records)" % len(items), cat_doc), ("Library desk note", note_doc)]
    if r.next(2) == 0:
        docs = [docs[1], docs[0], docs[2]]
    out = []
    for k, (name, body) in enumerate(docs, 1):
        out.append("=== Document %d: %s ===\n%s" % (k, name, body))
    return "\n\n".join(out)


WEIGHTED = ["include"] * 4 + ["duplicate"] * 2 + ["wrong_topic"] * 2 + ["not_specialized"] * 2 + ["too_old"] * 2 + ["too_long"] * 2


def gen_case(seed, n):
    r = R(seed, n)
    at = r.pick(TOPICS)
    ey = 2008 + r.next(13)
    mp = r.pick([20, 25, 30, 35, 40, 45, 50, 60, 12, 18, 24, 32, 36])
    count = 6 + r.next(7)
    used_t, used_a = set(), set()
    items = []
    for i in range(count):
        target = r.pick(WEIGHTED)
        if i == 0 and target == "duplicate":
            target = "include"
        if i < 6 and n % 2 == 0:
            target = ["include", "wrong_topic", "not_specialized", "too_old", "too_long", "include"][(i + n // 2) % 6]
        if target == "duplicate":
            src = items[r.next(len(items))]
            items.append(dict(src))
        else:
            items.append(build_item(r, target, ey, mp, at, used_t, used_a))
    comma = r.next(2) == 0
    cues = []
    for it in items:
        cues.append((r.pick(TYPE_CUES[it["source_type"]]), r.pick(TOPIC_CUES[it["topic"]])))
    tc = r.pick(TOPIC_CUES[at])
    memo = memo_text(r.next(5), tc, ey, mp)
    lay = (n + seed) % 3
    if lay == 0:
        text = layout_table(r, memo, items, comma, cues)
    elif lay == 1:
        text = layout_prose(r, memo, items, comma, cues)
    else:
        text = layout_packet(r, memo, items, comma, cues)
    facts = {"assignment_topic": at, "earliest_year": ey, "max_pages": mp, "items": items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = gen_case(a.seed, n)
        row = {"id": "d-s%d-t678-%02d" % (a.seed, n), "sample_no": 678, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
