import argparse
import hashlib
import json

FIRST = ["Mia", "Daniel", "Priya", "Tomas", "Lena", "Omar", "Chloe", "Mateo", "Aisha", "Noah", "Sofia", "Kenji", "Hannah", "Rafael", "Imani", "Lucas", "Zara", "Ethan", "Nadia", "Felix"]
MIDDLE = ["Calder", "Okoro", "Lin", "Marie", "Avery", "Patel", "Jean", "Quinn", "Elise", "Tane", "Rae", "Dov", "Kai", "Lane", "Sol"]
LAST = ["Ross", "Reyes", "Ellis", "Nakamura", "Whitfield", "Duarte", "Haddad", "Lindqvist", "Mbeki", "Alvarez", "Brandt", "Costa", "Fairchild", "Kowal", "Mercer", "Osei", "Pruitt", "Sandoval", "Thorne", "Varga"]
SCHOOLS = ["Birchwood Elementary", "Maple Hollow Elementary", "Cedar Ridge Elementary", "Lakeview Primary", "Harbor Point Elementary", "Willow Creek School", "Summit Park Elementary"]

POOL = [
    ("Immunization Record", [2, 3, 4, 5]),
    ("Attendance Register", [180, 175, 170]),
    ("Parent Contact Form", [1, 2]),
    ("Health Screening Form", [1]),
    ("Enrollment Form", [1]),
    ("Report Card Copy", [4, 3]),
    ("Emergency Contact Card", [1, 2]),
    ("Birth Certificate Copy", [1]),
    ("Proof of Residency", [1, 2]),
    ("Standardized Test Report", [1, 2, 3]),
    ("Media Release Consent", [1]),
    ("Reading Assessment Log", [3, 4]),
    ("Vision Screening Result", [1]),
    ("Parent Conference Log", [2, 3]),
    ("Transfer Records Request", [1]),
    ("Custody Order Copy", [1]),
    ("Home Language Survey", [1]),
    ("Permanent Record Card", [1]),
    ("Grade Promotion Notice", [1]),
    ("Hearing Screening Result", [1, 2]),
]

AUTH_CUES = {
    "law": ["state law", "federal law", "required by law"],
    "district_policy": ["district policy"],
    "regulation": ["administrative regulation"],
}
CHK_CUES = {
    "matches_source": ["matches source document", "verified against source"],
    "mismatch": ["does not match source", "discrepancy found"],
}


def hv(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seed, n, tag, lst):
    return lst[hv(seed, n, tag) % len(lst)]


def make_name(seed, n):
    f = pick(seed, n, "fn", FIRST)
    l = pick(seed, n, "ln", LAST)
    if hv(seed, n, "mid") % 3 == 0:
        return f + " " + l
    return f + " " + pick(seed, n, "mn", MIDDLE) + " " + l


def make_records(seed, n):
    k = 3 + hv(seed, n, "k") % 6
    order = sorted(range(len(POOL)), key=lambda i: hv(seed, n, f"o{i}"))[:k]
    clean = (n % 5 == 0)
    recs = []
    for j, idx in enumerate(order):
        name, reqs = POOL[idx]
        req = reqs[hv(seed, n, f"r{j}") % len(reqs)]
        s = 0 if clean else hv(seed, n, f"s{j}") % 100
        if s < 55:
            on, chk = req, "matches_source"
        elif s < 70:
            on, chk = req, "mismatch"
        elif s < 90:
            if req >= 2:
                on = 1 + hv(seed, n, f"p{j}") % (req - 1)
                chk = "mismatch" if hv(seed, n, f"c{j}") % 4 == 0 else "matches_source"
            else:
                on, chk = 0, "matches_source"
        else:
            on, chk = 0, "matches_source"
        auth = pick(seed, n, f"a{j}", ["law", "district_policy", "regulation", "law"])
        recs.append({"item": name, "authority": auth, "entries_required": req,
                     "entries_on_file": on, "source_check": chk})
    if not clean and all(r["entries_on_file"] == r["entries_required"] and r["source_check"] == "matches_source" for r in recs):
        recs[0]["source_check"] = "mismatch"
    return recs


def cues_for(seed, n, recs):
    out = []
    for j, r in enumerate(recs):
        a = pick(seed, n, f"ac{j}", AUTH_CUES[r["authority"]])
        c = pick(seed, n, f"cc{j}", CHK_CUES[r["source_check"]])
        out.append((a, c))
    return out


def layout_table(seed, n, name, recs, cues, namefirst, grade, school):
    if namefirst:
        head = f"{name} - cumulative folder audit sheet, Grade {grade}, {school}"
    else:
        head = f"Cumulative folder audit sheet, {school}, Grade {grade}. Student: {name} (teacher review copy)"
    labels = {
        "auth": pick(seed, n, "la", ["Required by", "Authority", "Basis"]),
        "req": pick(seed, n, "lr", ["Req", "Entries required", "Needed", "Qty req"]),
        "on": pick(seed, n, "lo", ["On file", "Entries on file", "Filed", "Qty on file"]),
        "chk": pick(seed, n, "lc", ["Source check", "Verification", "Check vs source"]),
        "form": pick(seed, n, "lf", ["Form", "Ref", "Code"]),
    }
    keys = ["auth", "req", "on", "chk", "form"]
    keys.sort(key=lambda k: hv(seed, n, "col" + k))
    lines = [head, ""]
    lines.append("| " + pick(seed, n, "li", ["Record item", "Item", "Document"]) + " | " + " | ".join(labels[k] for k in keys) + " |")
    for j, r in enumerate(recs):
        a, c = cues[j]
        cells = {
            "auth": a,
            "req": str(r["entries_required"]),
            "on": str(r["entries_on_file"]),
            "chk": c,
            "form": f"CF-{10 + hv(seed, n, f'f{j}') % 90}",
        }
        lines.append("| " + r["item"] + " | " + " | ".join(cells[k] for k in keys) + " |")
    lines.append("")
    lines.append(pick(seed, n, "foot", ["Audited before the records deadline.", "Reviewed with the office secretary.", "Folder checked during planning period."]))
    return "\n".join(lines)


def layout_prose(seed, n, name, recs, cues, namefirst, grade, school):
    if namefirst:
        intro = f"{name} is in Grade {grade} at {school}, and the cumulative folder was audited against the district records checklist."
    else:
        intro = f"At {school}, the Grade {grade} folder audit this term covered the cumulative file of {name} and every item on the checklist."
    sents = []
    for j, r in enumerate(recs):
        a, c = cues[j]
        t = hv(seed, n, f"t{j}") % 3
        it, rq, on = r["item"], r["entries_required"], r["entries_on_file"]
        if t == 0:
            s = f"{it} ({a}): {rq} entries required, {on} on file; source check - {c}."
        elif t == 1:
            s = f"For the {it}, the basis is {a}, so {rq} entries are needed and {on} are in the folder; comparison result: {c}."
        else:
            s = f"The file's {it} - basis: {a}. Count needed {rq}, count present {on}; source: {c}."
        sents.append(s)
    return intro + " " + " ".join(sents) + " Notes were entered by the classroom teacher."


def layout_packet(seed, n, name, recs, cues, namefirst, grade, school):
    if namefirst:
        head = f"{name}: folder audit request, Grade {grade}, {school}. Please work through the slips below before the records deadline."
    else:
        head = f"MEMO from the front office, {school}: audit the Grade {grade} cumulative folder for {name} using the slips below."
    lines = [head, ""]
    K = len(recs)
    l_auth = pick(seed, n, "pa", ["authority", "requirement source", "basis"])
    l_req = pick(seed, n, "pr", ["entries required", "qty required", "entries needed"])
    l_on = pick(seed, n, "po", ["entries on file", "qty on file", "entries present"])
    l_chk = pick(seed, n, "pc", ["source check result", "comparison with source", "verification"])
    for j, r in enumerate(recs):
        a, c = cues[j]
        lines.append(f"--- Slip {j + 1} of {K} ---")
        lines.append(f"Item: {r['item']}; {l_auth}: {a}; {l_req}: {r['entries_required']}; {l_on}: {r['entries_on_file']}.")
        lines.append(f"Reviewer note: {l_chk} {c}, initials TR.")
        lines.append("")
    lines.append("End of packet.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    seen = set()
    for i in range(args.per_task):
        n = i
        name = make_name(seed, n)
        recs = make_records(seed, n)
        cues = cues_for(seed, n, recs)
        grade = 1 + hv(seed, n, "g") % 6
        school = pick(seed, n, "sc", SCHOOLS)
        layout = (i + seed) % 3
        namefirst = ((i // 3) % 2 == 0) != (seed % 2 == 1)
        fn = [layout_table, layout_prose, layout_packet][layout]
        text = fn(seed, n, name, recs, cues, namefirst, grade, school)
        key = " ".join(text.lower().split())
        if key in seen:
            text += " Copy " + str(i)
        seen.add(key)
        row = {
            "id": f"d-s{seed}-t685-{i:02d}",
            "sample_no": 685,
            "input": text,
            "facts": {"student_name": name, "records": recs},
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
