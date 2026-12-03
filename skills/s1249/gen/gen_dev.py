import argparse
import hashlib
import json
import sys

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Elena", "Jamal", "Soo-jin", "Harlan", "Imani", "Lucas",
         "Noor", "Brigid", "Anselm", "Yusuf", "Colette", "Ravi", "Mirela", "Desmond", "Keiko", "Oskar",
         "Thandi", "Gideon", "Paloma", "Reuben"]
LAST = ["Whitfield", "Okafor", "Lindqvist", "Barrow", "Castellanos", "Nakamura", "Pruitt", "Delacroix",
        "Abernathy", "Quigley", "Haldane", "Mbeki", "Torvald", "Fairweather", "Sandoval", "Ostrowski",
        "Penhallow", "Varga", "Kowalczyk", "Ellery", "Rahimi", "Thornbury", "Ferreira-Lund", "Dunmore"]
CITIES = ["Riverton", "Eastvale", "Pinecrest", "Marlow Heights", "Oak Harbor", "Brandt Falls", "Cedar Mills"]
LIC = [("Notary Commission", 18, 75.0), ("Taxi Driver Permit", 21, 120.0), ("Business License", 18, 250.0),
       ("Liquor License", 21, 1200.0), ("Marriage Officiant Registration", 18, 45.0),
       ("Food Handler Permit", 16, 35.0), ("Street Vendor License", 18, 90.0),
       ("General Contractor License", 21, 1450.0), ("Dog License", 18, 15.5),
       ("Bingo Hall License", 21, 325.0), ("Peddler Permit", 18, 87.5), ("Massage Therapy License", 18, 180.0)]
CUES = {
    "identity_proof": {"received": ["identity proof received", "ID on file", "identity verified"],
                       "missing": ["identity proof missing", "no ID", "identity not provided"]},
    "residence_proof": {"received": ["residence proof received", "address document on file"],
                        "missing": ["residence proof missing", "no address document"]},
    "training_certificate": {"received": ["training certificate received", "certificate on file"],
                             "missing": ["training certificate missing", "no certificate"]},
}
REV = {"yes": ["prior revocation: yes", "previously revoked"], "no": ["prior revocation: no", "never revoked"]}
STAT = {"qualified": ["status: qualified", "meets requirements"],
        "not_qualified": ["status: not qualified", "does not meet requirements"]}


def money(x, comma, dollar, intstyle):
    if intstyle and x == int(x):
        s = f"{int(x):,}" if comma else str(int(x))
    else:
        s = f"{x:,.2f}" if comma else f"{x:.2f}"
    return ("$" if dollar else "") + s


def gen(seed, i):
    key = f"{seed}-{i}"

    def r(tag, n):
        return int(hashlib.sha256(f"{key}-{tag}".encode()).hexdigest()[:12], 16) % n

    def pick(seq, tag):
        return seq[r(tag, len(seq))]

    def shuffled(seq, tag):
        return [x for _, x in sorted(((r(f"{tag}{j}", 100000), x) for j, x in enumerate(seq)), key=lambda t: t[0])]

    first = pick(FIRST, "f")
    last = pick(LAST, "l")
    if r("mi", 4) == 0:
        name = f"{first} {chr(65 + r('mic', 26))}. {last}"
    else:
        name = f"{first} {last}"
    li = r("lic", len(LIC))
    license_, minage, due = LIC[li]
    date = f"{2025 + r('y', 2)}-{1 + r('mo', 12):02d}-{1 + r('d', 28):02d}"
    clean = r("clean", 10) < 4
    docs = {}
    for k in CUES:
        docs[k] = "received" if (clean or r("d" + k, 3) > 0) else "missing"
    deltas = [0, 0, 1, 2, 5, 12, 25, 40] if clean else [0, 1, -1, -1, -2, -5, 3, 15, 30]
    age = minage + pick(deltas, "age")
    scen = "paid" if clean else pick(["paid", "paid", "under", "over", "under", "over"], "fee")
    if scen == "paid":
        paid = due
    elif scen == "under":
        d = pick([0.5, 1.0, 5.0, 10.0, 25.0], "fd")
        if d >= due:
            d = round(due / 2, 2)
        paid = round(due - d, 2)
    else:
        paid = round(due + pick([0.5, 5.0, 10.0, 25.0, due], "fo"), 2)
    rev = "no" if clean else ("yes" if r("rev", 3) == 0 else "no")
    qualified = (all(v == "received" for v in docs.values()) and paid >= due and age >= minage and rev == "no")
    status = "qualified" if qualified else "not_qualified"

    comma = r("comma", 2) == 0
    dollar = r("dollar", 3) > 0
    intstyle = r("int", 2) == 0
    due_s = money(due, comma, dollar, intstyle)
    paid_s = money(paid, comma, dollar, intstyle)

    dp = [pick(CUES[k][docs[k]], "c" + k) for k in shuffled(list(CUES), "dord")]
    # keep phrase tied to its doc key
    dp = []
    for k in shuffled(list(CUES), "dord"):
        dp.append(pick(CUES[k][docs[k]], "c" + k))
    sep = pick(["; ", ", ", " / "], "sep")
    docs_s = sep.join(dp)
    rev_s = pick(REV[rev], "rv")
    stat_s = pick(STAT[status], "st")
    appno = f"LC-{seed}{i:02d}-{1000 + r('app', 9000)}"
    city = pick(CITIES, "city")
    win = r("win", 8) + 1

    due_lbl = pick(["Fee due", "Amount due", "Required fee"], "dl")
    paid_lbl = pick(["Fee paid", "Paid", "Amount tendered"], "pl")
    age_lbl = pick(["Age", "Age (yrs)", "Applicant age"], "al")
    min_lbl = pick(["Min age", "Minimum age", "Age requirement"], "ml")
    date_lbl = pick(["Filed", "Date submitted", "Application date"], "dtl")
    app_lbl = pick(["App no", "Application number", "File no"], "apl")

    layout = (i + seed) % 3
    if layout == 0:
        title = pick(["COUNTY LICENSING OFFICE - INTAKE REGISTER", "City Clerk License Desk - application log",
                      "Municipal Licensing Division: daily intake sheet"], "title")
        sched = r("sched", 2) == 0
        cols = [(app_lbl, appno), ("Applicant", name), ("License type", license_), (date_lbl, date),
                (age_lbl, str(age)), (paid_lbl, paid_s), ("Window", f"W{win}")]
        if not sched:
            cols += [(min_lbl, str(minage)), (due_lbl, due_s)]
        cols = shuffled(cols, "col")
        lines = [title,
                 "| " + " | ".join(h for h, _ in cols) + " |",
                 "| " + " | ".join(v for _, v in cols) + " |"]
        if sched:
            others = [x for j, x in enumerate(LIC) if j != li]
            o = shuffled(others, "oth")[:2]
            rows = shuffled([LIC[li], o[0], o[1]], "srow")
            lines.append("Fee schedule excerpt")
            lines.append("| License | Min age | Fee |")
            for t, m, f in rows:
                lines.append(f"| {t} | {m} | {money(f, comma, dollar, intstyle)} |")
        lines.append(f"Checklist: {docs_s}")
        lines.append(f"Background check: {rev_s}")
        lines.append(f"Determination on file: {stat_s}")
        text = "\n".join(lines)
    elif layout == 1:
        t = r("tpl", 3)
        if t == 0:
            text = (f"{name} filed an application for a {license_} on {date} (reference {appno}). "
                    f"The form gives age as {age}, and the rules for this license set a minimum age of {minage}. "
                    f"At intake the clerk noted {docs_s}. The fee for this license is {due_s}; "
                    f"the cashier took {paid_s}. Records check: {rev_s}. Last entry on the file: {stat_s}.")
        elif t == 1:
            text = (f"Counter note, {date}: a {license_} application from {name}, {age} years old by their own "
                    f"statement (window {win}). Minimum age for this license: {minage} years. "
                    f"Documents on the checklist: {docs_s}. Amount due {due_s}; amount paid {paid_s}. "
                    f"Revocation check: {rev_s}. Clerk's file note: {stat_s}.")
        else:
            text = (f"{name}, age {age}, is applying for a {license_}; the application is dated {date} "
                    f"and was logged in {city}. State rules require applicants to be at least {minage} years old. "
                    f"Review of the packet: {docs_s}. The fee due is {due_s} and {paid_s} has been paid so far. "
                    f"Licensing history: {rev_s}. The determination on file: {stat_s}.")
    else:
        name_lbl = pick(["Applicant name", "Name of applicant", "Full name"], "nl")
        form = [f"{name_lbl}: {name}", f"License requested: {license_}", f"{date_lbl}: {date}",
                f"{age_lbl}: {age}", f"Mailing city: {city}"]
        form = shuffled(form, "fo")
        rcpt = [f"Receipt no: R-{1000 + r('rc', 9000)}", f"{due_lbl}: {due_s}", f"{paid_lbl}: {paid_s}",
                f"Tendered by: {pick(['money order', 'cash', 'check', 'debit card'], 'tb')}"]
        rcpt = shuffled(rcpt, "rc2")
        minl = pick([f"Minimum age under ordinance: {minage}", f"Age requirement: at least {minage} years"], "mn")
        chk = [minl, f"Documents - {docs_s}"]
        recs = [f"Registry search - {rev_s}", f"Prior determination - {stat_s}"]
        blocks = [("APPLICATION FORM", form), ("CASHIER RECEIPT", rcpt), ("CLERK CHECKLIST", chk),
                  ("RECORDS CHECK", recs)]
        blocks = shuffled(blocks, "blk")
        if r("namefirst", 2) == 0:
            head = f"{name} - license application packet {appno}"
        else:
            head = f"LICENSE APPLICATION PACKET {appno}"
        out = [head]
        for k, (h, ls) in enumerate(blocks, 1):
            out.append(f"[Doc {k}] {h}")
            out.extend(ls)
        text = "\n".join(out)

    facts = {
        "applicant_name": name,
        "license_type": license_,
        "application_date": date,
        "required_documents": {k: docs[k] for k in ["identity_proof", "residence_proof", "training_certificate"]},
        "age_years": age,
        "minimum_age_years": minage,
        "fee_paid": float(paid),
        "fee_due": float(due),
        "has_prior_revocation": rev,
        "qualification_status": status,
    }
    return {"id": f"d-s{seed}-t1249-{i:02d}", "sample_no": 1249, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(gen(a.seed, i)) + "\n")


if __name__ == "__main__":
    main()
