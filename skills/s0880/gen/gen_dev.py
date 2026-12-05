import argparse
import hashlib
import json

SURN = ["Okafor", "Lindqvist", "Tamarez", "Brightwater", "Nakamura", "Dubois", "Kowalczyk", "Abernathy", "Haldorsen", "Pellegrini", "Whitlock", "Mbeki", "Sandoval", "Fairbanks", "Oyelaran", "Castellan", "Verhoeven", "Tillman", "Ashgrove", "Quinlan", "Rasmussen", "Delacroix", "Montague", "Yazzie", "Ferreira", "Gallagher", "Hartwell", "Ibarra", "Jankowski", "Kessler", "Lombardi", "Marchetti", "Novak", "Orlov", "Prescott", "Renfro", "Stavros", "Thackeray", "Underhill", "Vasquez-Lowe"]
GIVEN = ["Dale", "Marisol", "Teodor", "Imani", "Cormac", "Lucinda", "Anselm", "Priya", "Wendell", "Odalys", "Bartholomew", "Suki", "Rafael", "Noreen", "Emeka", "Tamsin", "Gideon", "Yvette", "Lorenzo", "Dorothea", "Kenji", "Marguerite", "Ulysses", "Philippa", "Ignatius", "Rosalind", "Hakeem", "Joaquin", "Beatrix", "Cyrus"]
MIDDLE = ["Emmett", "Louise", "Anton", "Grace", "Vincent", "Mae", "Raymond", "Celeste", "Joel", "Pauline", "Dewitt", "Ione", "Marcus", "Rene", "Alder"]
PLACES = ["Cedar Ridge", "Marlow Bay", "Stonefield", "Alder Creek", "Pine Hollow", "Redwater", "Gannet Point", "Copper Basin", "Willow Run", "Eastmere", "Tallgrass", "Fox Landing", "Ironbridge", "Larkin", "Summit Flats", "Oakhaven", "Brandt Valley", "Silver Lake", "Northgate", "Quarry Hill"]
SUFFIX = ["County Jail", "Detention Center", "City Jail", "Regional Detention Center"]
AGENCIES = ["Larkin Police Dept", "Eastmere Sheriff's Office", "State Highway Patrol", "Northgate Police Dept", "Tallgrass Marshal's Office", "Redwater Transit Police"]
POOL = {
    "felony": [("PC 211", "armed robbery"), ("PC 245(a)", "assault with a deadly weapon"), ("HS 11351", "possession of narcotics for sale"), ("VC 10851", "unlawful taking of a vehicle"), ("PC 273.5", "corporal injury to a spouse"), ("PC 29800", "felon in possession of a firearm"), ("PC 496", "receiving stolen property, high value"), ("PC 422", "criminal threats")],
    "misdemeanor": [("PC 242", "simple battery"), ("VC 23152(a)", "driving under the influence"), ("PC 415", "disturbing the peace"), ("PC 602", "trespass on posted land"), ("PC 647(f)", "public intoxication"), ("HS 11377", "possession of a controlled substance"), ("PC 594", "vandalism"), ("PC 148(a)", "resisting an officer")],
    "infraction": [("VC 22350", "unsafe speed for conditions"), ("VC 21461", "failure to obey a traffic sign"), ("MC 9.12", "open container in public"), ("VC 27150", "defective muffler"), ("VC 4000", "expired registration"), ("MC 12.4", "littering"), ("VC 21453", "red light violation")],
}
SEV_CUES = {"felony": ["felony", "F-class"], "misdemeanor": ["misdemeanor", "M-class"], "infraction": ["infraction", "citation only"]}
STAT_CUES = {"pending": ["pending", "awaiting"], "arraigned": ["arraigned", "arraignment held"], "dismissed": ["dismissed", "nolle prosequi"]}
BONDS = [1500, 2500, 5000, 7500, 10000, 25000, 50000, 75000, 100000]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def mdy(h, y0, span):
    return "%02d/%02d/%04d" % (1 + h % 12, 1 + (h // 12) % 28, y0 + (h // 400) % span)


def money(v, comma):
    return "${:,}".format(v) if comma else "$%d" % v


def build(seed, n):
    g = lambda t: H(seed, n, t)
    sur = SURN[g("s") % len(SURN)]
    giv = GIVEN[g("g") % len(GIVEN)]
    if g("m") % 4:
        name = f"{sur}, {giv} {MIDDLE[g('mm') % len(MIDDLE)]}"
    else:
        name = f"{sur}, {giv}"
    facility = f"{PLACES[g('p') % len(PLACES)]} {SUFFIX[g('x') % len(SUFFIX)]}"
    bf = g("bf") % 3
    if bf == 0:
        bk = "BK-%07d" % (g("b") % 10000000)
    elif bf == 1:
        bk = "B%02d-%05d" % (20 + g("b") % 6, (g("b2") // 7) % 100000)
    else:
        bk = "JBN-%06d" % (g("b") % 1000000)
    dob = mdy(g("dob"), 1950, 55)
    arrest = mdy(g("ar"), 2023, 3)
    agency = AGENCIES[g("ag") % len(AGENCIES)]
    block = "Block %s-%d" % ("ABCDE"[g("bl") % 5], 1 + g("bn") % 40)
    case = "CR-%02d-%05d" % (23 + g("cy") % 3, g("cn") % 100000)
    comma = g("comma") % 2 == 0
    k = (1, 2, 2, 3, 3, 4, 5)[g("k") % 7]
    charges = []
    used = set()
    for i in range(k):
        sev = ["felony"] * 4 + ["misdemeanor"] * 4 + ["infraction"] * 2
        sev = sev[H(seed, n, f"sev{i}") % 10]
        pool = POOL[sev]
        j = H(seed, n, f"d{i}") % len(pool)
        while pool[j][0] in used:
            j = (j + 1) % len(pool)
        used.add(pool[j][0])
        status = ["pending", "arraigned", "dismissed"][H(seed, n, f"st{i}") % 3]
        charges.append({"statute": pool[j][0], "description": pool[j][1], "severity": sev, "status": status})
    cues = []
    bonds = []
    for i, c in enumerate(charges):
        sc = SEV_CUES[c["severity"]][H(seed, n, f"sc{i}") % 2]
        tc = STAT_CUES[c["status"]][H(seed, n, f"tc{i}") % 2]
        cues.append((sc, tc))
        bonds.append(money(BONDS[H(seed, n, f"bo{i}") % len(BONDS)], comma))
    nf = g("nf") % 2 == 0
    layout = (n + seed) % 3
    bkl = ["Booking no.", "Bkg #", "Booking number", "BK#"][g("bkl") % 4]
    dobl = ["DOB", "Date of birth", "Birth date"][g("dobl") % 3]
    nml = ["Inmate", "Name", "Prisoner"][g("nml") % 3]
    facl = ["Facility", "Held at", "Institution"][g("fl") % 3]
    page = 1 + g("pg") % 9
    lines = []
    if layout == 0:
        fields = [f"{bkl} {bk}", f"{nml} {name}", f"{dobl} {dob}", f"Housing {block}", f"Arrest date {arrest}", f"Agency {agency}"]
        rest = fields[:1] + fields[2:]
        rest.sort(key=lambda f: H(seed, n, "o" + f[:6]))
        namef = fields[1]
        order = [namef] + rest if nf else rest[:1] + [namef] + rest[1:]
        rec = " | ".join(order)
        faclines = f"{facl}: {facility} (intake register, page {page})"
        if nf:
            lines += [rec, faclines]
        else:
            lines += [faclines, rec]
        scol = ["Class", "Severity", "Level"][g("scol") % 3]
        tcol = ["Status", "Disposition", "Court status"][g("tcol") % 3]
        lines.append("")
        lines.append(f"Seq | Statute | Charge | {scol} | {tcol} | Bond")
        for i, c in enumerate(charges):
            lines.append(f"{i+1} | {c['statute']} | {c['description']} | {cues[i][0]} | {cues[i][1]} | {bonds[i]}")
        lines.append(f"Case ref {case}; entered by desk clerk, shift {1 + g('sh') % 3}.")
    elif layout == 1:
        v = g("v") % 2
        if nf:
            if v == 0:
                lines.append(f"{name} was booked into {facility} under {bkl.lower()} {bk}, with a date of birth of {dob}.")
            else:
                lines.append(f"{name}, born {dob}, is held at {facility} on {bkl.lower()} {bk}.")
        else:
            if v == 0:
                lines.append(f"The intake desk at {facility} logged {bkl.lower()} {bk} for {name}; the date of birth on the ID card reads {dob}.")
            else:
                lines.append(f"On the register at {facility}, entry {bk} belongs to {name} (born {dob}).")
        lines.append(f"The arrest was made on {arrest} by {agency}, and the subject was placed in {block} under case {case}.")
        for i, c in enumerate(charges):
            sc, tc = cues[i]
            t = H(seed, n, f"t{i}") % 3
            if t == 0:
                s = f"Charge {i+1}: {c['statute']}, {c['description']}, listed as {sc}, currently {tc}."
            elif t == 1:
                s = f"Under {c['statute']} the entry reads {c['description']} ({sc}); the court status is {tc}."
            else:
                s = f"{c['statute']} ({c['description']}) carries a classification of {sc} and the docket shows it as {tc}."
            lines.append(s)
        lines.append(f"Bond amounts on file total {money(sum(int(b.replace('$','').replace(',','')) for b in bonds), comma)} across the entries.")
    else:
        if nf:
            lines.append(f"{name} - booking sheet, {facility}")
            lines.append(f"{bkl} {bk} | arrest {arrest} by {agency} | {dobl} {dob} | {block}")
        else:
            lines.append("BOOKING SHEET")
            lines.append(f"{facility} | {bkl} {bk} | arrest {arrest} by {agency}")
            lines.append(f"Subject: {name} | {dobl} {dob} | {block}")
        d2 = ["CHARGE SHEET (arresting agency)"]
        for i, c in enumerate(charges):
            d2.append(f"{c['statute']} - {c['description']} - {cues[i][0]} - bond {bonds[i]}")
        d3 = [f"COURT CLERK NOTICE, case {case}"]
        for i, c in enumerate(charges):
            d3.append(f"{c['statute']}: {cues[i][1]}; next hearing {mdy(H(seed, n, f'hr{i}'), 2024, 2)}")
        docs = [d2, d3]
        if g("sw") % 2:
            docs.reverse()
        for d in docs:
            lines.append("")
            lines += d
    text = "\n".join(lines)
    facts = {"booking_number": bk, "prisoner_name": name, "date_of_birth": dob, "facility": facility, "charges": charges}
    return {"id": f"d-s{seed}-t880-{n:02d}", "sample_no": 880, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


main()
