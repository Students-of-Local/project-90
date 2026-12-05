import argparse
import hashlib
import json
import datetime

FIRST = ["Teodor", "Priya", "Marcus", "Elena", "Dmitri", "Hana", "Obadiah", "Lucinda", "Rafael", "Ingrid",
         "Tobias", "Meredith", "Anselm", "Noor", "Cormac", "Yusuf", "Beatrix", "Wendell", "Soraya", "Gideon",
         "Pilar", "Leopold", "Maribel", "Everett", "Kenji", "Aurelia", "Silas", "Odette", "Jasper", "Thea"]
MID = ["Vance", "Lee", "Ann", "Ray", "Marie", "Joseph", "Paige", "Dale", "Rose", "Quinn",
       "Fitzgerald", "Jean", "Allen", "Louise"]
LAST = ["Ashby", "Nandakumar", "Okafor", "Lindqvist", "Brandt", "Villanueva", "Tran", "Haverford", "Castellanos",
        "Moreau", "Kowalczyk", "Abernathy", "Delacroix", "Pemberton", "Sundquist", "Rahimi", "Whitlock", "Odegaard",
        "Fairweather", "Mbeki", "Torvald", "Ellsworth", "Nakagawa", "Prescott", "Valdez", "Hollis", "Strand",
        "Bellamy", "Quarles", "Zimmer"]
BIZ = ["Harbor Supply Co", "Pinecrest Outfitters", "Larkspur Meats LLC", "Gray Heron Processing", "Eastbrook Freight",
       "Cobalt Ridge Taxidermy", "Marlow Cold Storage", "Tallgrass Butchery Co", "Northfork Hauling", "Redwater Lodge LLC",
       "Saltmarsh Provisions", "Birchwood Game Services"]
TOWNS = ["Marlow Ridge", "Eastbrook", "Cedar Junction", "Lower Pines", "Port Alder", "Stoneford", "Wrenfield",
         "Gull Harbor", "Dunmore Flats", "Highcrest"]

DOCS = ["fishing_license_annual", "fishing_license_3day", "hunting_license", "trapping_permit",
        "game_transport_permit"]
RES = {"resident": ["state resident", "Residency: Resident"],
       "nonresident": ["nonresident (out-of-state)", "Residency: Nonresident"]}
DOC = {"fishing_license_annual": ["annual fishing license"],
       "fishing_license_3day": ["3-day fishing license"],
       "hunting_license": ["hunting license"],
       "trapping_permit": ["trapping permit"],
       "game_transport_permit": ["game transport permit", "transport tag for taken game"]}
CERT = {"yes": ["hunter education certificate on file", "certificate no. presented"],
        "no": ["hunter education certificate: none", "no certificate shown"]}
REC = {"clear": ["records check: clear", "no suspensions on file"],
       "revoked": ["records check: privileges revoked", "suspended"]}

EDGE_DATES = ["2025-12-31", "2025-12-30", "2024-02-29", "2025-02-28", "2026-01-01", "2025-06-30", "2024-12-31"]
LET = "ABCDEFGHJKLMNPRSTW"


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()[:12], 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def shuf(items, seed, n, tag):
    return [x for _, _, x in sorted((H(seed, n, tag + str(i)), i, x) for i, x in enumerate(items))]


def make_facts(seed, n):
    p = lambda lst, tag: pick(lst, seed, n, tag)
    sc = n % 10
    cert_any = p(["yes", "no"], "cert")
    rec = "clear"
    if sc == 0:
        doc = "hunting_license"
        age = p([25, 31, 38, 44, 52, 29, 60, 18, 19], "age")
        cert = "yes"
    elif sc == 1:
        doc = "hunting_license"
        age = p([19, 27, 34, 41, 56, 63, 18, 22], "age")
        cert = "no"
    elif sc == 2:
        doc = "hunting_license"
        age = p([9, 10, 11, 12, 13, 14, 15, 16, 17], "age")
        cert = cert_any
    elif sc == 3:
        doc = "fishing_license_annual"
        age = p([8, 9, 10, 11, 12, 13, 14, 15], "age")
        cert = cert_any
    elif sc == 4:
        doc = "fishing_license_annual"
        age = p([16, 18, 22, 35, 47, 66, 72, 81, 90, 65], "age")
        cert = cert_any
    elif sc == 5:
        doc = "fishing_license_3day"
        age = p([15, 16, 24, 39, 58, 67, 75, 12], "age")
        cert = cert_any
    elif sc == 6:
        doc = "trapping_permit"
        age = p([12, 14, 16, 18, 21, 33, 49, 65], "age")
        cert = cert_any
    elif sc == 7:
        doc = "game_transport_permit"
        age = p([18, 26, 37, 45, 58, 64, 77, 41], "age")
        cert = cert_any
    elif sc == 8:
        doc = p(DOCS, "doc")
        age = p([20, 28, 36, 43, 51, 62, 70, 17, 24], "age")
        cert = cert_any
        rec = "revoked"
    else:
        doc = p(DOCS, "doc")
        age = p([8, 11, 13, 15, 17, 18, 30, 55, 69, 88, 90, 12, 16], "age")
        cert = cert_any
        rec = p(["clear", "revoked", "clear"], "rec")
    if sc == 5:
        res = p(["nonresident", "nonresident", "resident"], "res")
    else:
        res = p(["resident", "nonresident"], "res")
    if doc == "game_transport_permit" and H(seed, n, "biz") % 5 < 2:
        name = p(BIZ, "bizname")
    else:
        name = p(FIRST, "fn")
        if H(seed, n, "hasmid") % 2 == 0:
            name += " " + p(MID, "mn")
        name += " " + p(LAST, "ln")
    if H(seed, n, "edge") % 4 == 0:
        date = p(EDGE_DATES, "edged")
    else:
        date = (datetime.date(2024, 3, 1) + datetime.timedelta(days=H(seed, n, "dt") % 700)).isoformat()
    num = 2000 + seed * 1200 + n * 100 + H(seed, n, "num") % 97
    prefix = p(["WD", "WD", "WD", "GW"], "pfx")
    form = "%s-%06d" % (prefix, num)
    return {"applicant_name": name, "age": age, "residency": res, "document_requested": doc,
            "safety_certificate": cert, "record_status": rec, "date_received": date,
            "next_form_number": form}, "%s-%06d" % (prefix, num - 1)


def res_c(cue):
    return cue if cue.startswith("Residency:") else "applicant is a " + cue


def cert_c(cue):
    return "safety line reads " + cue


def rec_c(cue):
    return {"suspended": "the licensing lookup shows the person suspended",
            "no suspensions on file": "the lookup found no suspensions on file"}.get(cue, cue)


def layout_table(f, c, prev, seed, n):
    p = lambda lst, tag: pick(lst, seed, n, tag)
    cols = [
        (p(["Applicant", "Name", "Customer"], "l1"), f["applicant_name"]),
        (p(["Age", "Age (yrs)", "Yrs"], "l2"), str(f["age"])),
        (p(["Residency", "Home status", "Res."], "l3"), c["res"]),
        (p(["Requested", "Item", "Doc requested"], "l4"), c["doc"]),
        (p(["Safety", "Ed. cert", "Hunter ed"], "l5"), c["cert"]),
        (p(["Records", "Agency check", "Lookup"], "l6"), c["rec"]),
        (p(["Rcvd", "Date received", "Received"], "l7"), f["date_received"]),
        ("Seq", "#" + str(10 + H(seed, n, "seq") % 89)),
        ("Window", p(["B", "C", "A"], "win")),
        ("Clerk", p(LET, "c1") + p(LET, "c2")),
        ("Town", p(TOWNS, "town")),
        ("Paid", "pending"),
    ]
    cols = shuf(cols, seed, n, "tc")
    header = " | ".join(a for a, _ in cols)
    row = " | ".join(b for _, b in cols)
    if H(seed, n, "namefirst") % 3 == 0:
        pre = f"{f['applicant_name']}, counter register entry (license window):"
    else:
        pre = p(["STATE WILDLIFE AGENCY - COUNTER REGISTER", "License counter register, wildlife agency",
                 "Daily register, license counter"], "pre")
    foot = p(["Form book: next unused %s, last used %s.", "Form book note - next blank %s (previous used was %s)."],
             "foot") % (f["next_form_number"], prev)
    return "\n".join([pre, header, row, foot, "Note: fee not yet taken; clerk to price it from the schedule."])


def layout_prose(f, c, prev, seed, n):
    name, age, date, num = f["applicant_name"], f["age"], f["date_received"], f["next_form_number"]
    doc = c["doc"]
    v = H(seed, n, "pv") % 4
    if v == 0:
        return (f"{name} came to the license counter and asked for the {doc}. The form gives age {age}, and "
                f"{res_c(c['res'])}; {cert_c(c['cert'])}. Back at the desk the check came back like this: "
                f"{rec_c(c['rec'])}. Received {date}; the next unused number in the form book is {num}.")
    if v == 1:
        return (f"Window B, received {date}. The clerk took an application from {name}, age {age}, for the {doc}. "
                f"Per the card, {res_c(c['res'])}; {cert_c(c['cert'])}. Records desk: {rec_c(c['rec'])}. "
                f"The form book shows {prev} used; next unused {num}.")
    if v == 2:
        return (f"Request for the {doc} from {name} ({age} years old) logged {date}. On the form, "
                f"{res_c(c['res'])}; {cert_c(c['cert'])}. Agency lookup: {rec_c(c['rec'])}. "
                f"Next unused form number: {num}.")
    return (f"Walk-in log {date}: {name}, {age} yrs, wants the {doc}; {res_c(c['res'])}; {cert_c(c['cert'])}; "
            f"{rec_c(c['rec'])}. Next unused form no. {num} (last used {prev}).")


def layout_packet(f, c, prev, seed, n):
    p = lambda lst, tag: pick(lst, seed, n, tag)
    initials = p(LET, "i1") + p(LET, "i2")
    app = [
        "%s: %s" % (p(["Name", "Applicant", "Full name"], "a1"), f["applicant_name"]),
        "%s: %s" % (p(["Age", "Age in years", "Age (yrs)"], "a2"), f["age"]),
        "%s" % (c["res"] if c["res"].startswith("Residency:") else "Box checked: " + c["res"]),
        "%s: %s" % (p(["Requested", "Applying for", "Item requested"], "a3"), c["doc"]),
        "Safety: %s" % c["cert"],
        "%s: %s" % (p(["Rcvd", "Date received", "Counter stamp"], "a4"), f["date_received"]),
        "Mailing town: %s" % p(TOWNS, "town"),
        "Signature: on file",
    ]
    app = shuf(app, seed, n, "ap")
    chk = ["=== RECORDS CHECK SLIP ===", "Subject: %s" % f["applicant_name"],
           "Result - %s" % c["rec"], "Checked by: %s" % initials]
    book = ["=== FORM BOOK PAGE ===", "Book: %s series" % f["next_form_number"].split("-")[0]]
    if H(seed, n, "last") % 3 != 0:
        book.append("Last used: %s" % prev)
    book.append("%s: %s" % (p(["Next unused", "Next blank number", "Next form number"], "b1"), f["next_form_number"]))
    parts = ["=== APPLICATION FORM ==="] + app + chk + book
    if H(seed, n, "cover") % 2 == 0:
        parts = ["Counter packet, wildlife agency - three items attached"] + parts
    return "\n".join(parts)


def render(f, prev, seed, n):
    c = {
        "res": pick(RES[f["residency"]], seed, n, "rc"),
        "doc": pick(DOC[f["document_requested"]], seed, n, "dc"),
        "cert": pick(CERT[f["safety_certificate"]], seed, n, "cc"),
        "rec": pick(REC[f["record_status"]], seed, n, "ec"),
    }
    lay = (n + seed) % 3
    if lay == 0:
        return layout_table(f, c, prev, seed, n)
    if lay == 1:
        return layout_prose(f, c, prev, seed, n)
    return layout_packet(f, c, prev, seed, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        facts, prev = make_facts(a.seed, n)
        text = render(facts, prev, a.seed, n)
        key = " ".join(text.lower().split())
        k = 0
        while key in seen:
            k += 1
            text += " Ref %d." % k
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": "d-s%d-t882-%02d" % (a.seed, n), "sample_no": 882, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
