import argparse
import hashlib
import json

VT = ["prenatal", "postpartum", "well-woman", "urgent"]
VCUES = {
    "prenatal": ["prenatal", "antenatal"],
    "postpartum": ["postpartum", "postnatal"],
    "well-woman": ["well-woman", "annual"],
    "urgent": ["urgent", "walk-in"],
}
RCUES = {
    "none": ["no referral", "none"],
    "obstetric": ["obstetric", "OB referral"],
    "lactation": ["lactation"],
    "behavioral health": ["behavioral health", "counseling"],
}
REFS = {
    "prenatal": ["none", "obstetric", "behavioral health"],
    "postpartum": ["none", "lactation", "behavioral health"],
    "well-woman": ["none", "behavioral health", "obstetric"],
    "urgent": ["obstetric", "none", "behavioral health"],
}
RF = {
    "none": ["referral: none"],
    "no referral": ["no referral needed", "no referral at this time"],
    "obstetric": ["referral: obstetric", "referral to obstetric care"],
    "OB referral": ["OB referral placed", "OB referral sent today"],
    "lactation": ["referral to lactation support", "referral: lactation"],
    "behavioral health": ["referral to behavioral health", "referral: behavioral health"],
    "counseling": ["referral to counseling", "counseling referral placed"],
}
FIRST = ["Mara", "Ilse", "Tovah", "Renata", "Odalys", "Keiko", "Nadia", "Priya", "Annika", "Lucia",
         "Femi", "Saoirse", "Yara", "Delphine", "Marisol", "Junia", "Halima", "Corinne", "Bettina", "Noor"]
LAST = ["Velinski", "Oyelaran", "Brandvold", "Castellanos", "Meyerhoff", "Quillfeather", "Adeyemi",
        "Lindqvist", "Pereira", "Tremaine", "Kowalczyk", "Nakamura", "Dubois", "Haddad", "Ferreira",
        "Rasmussen", "Ostrowski", "Mbeki", "Sandoval", "Whitcombe"]
CLINICS = ["Harbor Lane Midwifery", "Cedar Ridge Women's Health", "Northgate Birth Center", "Willow Creek Clinic"]

MEDS_PRE = ["Ferrous Sulfate 325 mg", "Prenatal Vitamin 1 tab", "Folic Acid 400 mcg", "Calcium Carbonate 500 mg",
            "Docusate 100 mg", "Ondansetron 4 mg", "Labetalol 100 mg", "Vitamin D3 800 IU", "Levothyroxine 50 mcg"]
MEDS_GEN = ["Ferrous Sulfate 325 mg", "Acetaminophen 500 mg", "Ibuprofen 600 mg", "Docusate 100 mg",
            "Sertraline 50 mg", "Norethindrone 0.35 mg", "Levothyroxine 50 mcg", "Cephalexin 500 mg",
            "Metronidazole 500 mg", "Vitamin D3 800 IU", "Folic Acid 400 mcg", "Ondansetron 4 mg", "Loratadine 10 mg"]

FIND = {
    "prenatal": ["fundal height consistent with dates", "no edema", "patient reports mild heartburn",
                 "fetal movement present and active", "urine dipstick negative for protein",
                 "mild lower back discomfort with prolonged standing", "reflexes normal",
                 "patient reports intermittent nausea", "no vaginal bleeding reported",
                 "trace pedal edema", "headache resolved after rest and fluids"],
    "postpartum": ["uterus involuting normally", "perineal laceration healing well", "lochia scant and rubra",
                   "breastfeeding established with good latch", "incision clean, dry and intact",
                   "mood stable, sleeping in short stretches", "patient reports fatigue", "no calf tenderness",
                   "patient tearful at times but engaged in care", "appetite good and hydration adequate"],
    "well-woman": ["cervical screening sample collected", "breast exam without masses",
                   "patient reports regular cycles", "contraception options reviewed", "no pelvic tenderness",
                   "immunizations reviewed and up to date", "patient reports occasional mild cramping",
                   "thyroid exam unremarkable", "patient reports good energy and sleep"],
    "urgent": ["patient reports lower abdominal cramping since morning", "no active bleeding on exam",
               "afebrile on arrival", "abdomen soft and non-distended", "mild dysuria reported",
               "patient reports dizziness after skipping breakfast", "no flank tenderness", "throat mildly erythematous"],
}
FIND_PREG = ["reports decreased fetal movement since yesterday", "fetal movement felt on exam",
             "no leaking of fluid reported", "uterus soft and non-tender"]


def H(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def cap(s):
    return s[0].upper() + s[1:] if s[0].islower() else s


def art(w):
    return ("an " if w[0] in "aeiou" else "a ") + w


def natural(items):
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def shuf(seed, n, k, lst):
    idx = sorted(range(len(lst)), key=lambda j: H(seed, n, f"{k}{j}"))
    return [lst[j] for j in idx]


def make_case(seed, i):
    g = lambda k: H(seed, i, k)
    vt = VT[(i + seed) % 4]
    name = FIRST[g("fn") % len(FIRST)] + " " + LAST[g("ln") % len(LAST)]
    ranges = {"prenatal": (18, 43), "postpartum": (18, 42), "well-woman": (19, 64), "urgent": (18, 45)}
    lo, hi = ranges[vt]
    age = lo + g("age") % (hi - lo + 1)
    if vt == "prenatal":
        ga = 10 + g("ga") % 31
    elif vt == "urgent" and g("preg") % 2 == 0:
        ga = 12 + g("ga") % 27
    else:
        ga = 0
    fhr = 110 + g("fhr") % 61 if ga > 0 else 0
    sys_ = 100 + g("sys") % 50
    dia = 60 + g("dia") % 30
    w10 = 480 + g("wt") % 650
    if w10 % 10 == 0:
        w10 += 3
    wt = f"{w10 // 10}.{w10 % 10}"
    weight = w10 / 10.0
    year = 2025 + g("y") % 2
    date = f"{year}-{1 + g('m') % 12:02d}-{1 + g('d') % 28:02d}"
    days_opts = {"prenatal": [7, 14, 14, 21, 28], "postpartum": [7, 14, 28, 42],
                 "well-woman": [90, 180, 365], "urgent": [2, 3, 7, 14]}[vt]
    days = days_opts[g("days") % len(days_opts)]
    ref = REFS[vt][g("ref") % 3]
    rcue = RCUES[ref][g("rcue") % len(RCUES[ref])]
    rf = RF[rcue][g("rf") % len(RF[rcue])]
    vcue = VCUES[vt][g("vcue") % 2]
    pool = MEDS_PRE if vt == "prenatal" else MEDS_GEN
    nm = 1 + g("nm") % 3
    meds = shuf(seed, i, "med", pool)[:nm]
    fp = FIND[vt] + (FIND_PREG if (vt == "urgent" and ga > 0) else [])
    k = 2 + g("nf") % 2
    findings = "; ".join(shuf(seed, i, "fi", fp)[:k])
    findings = findings[0].upper() + findings[1:] + "."
    mrn = 100000 + g("mrn") % 900000
    clinic = CLINICS[g("cl") % len(CLINICS)]
    layout = g("layout") % 3
    layout = (i // 1 + seed) % 3 if g("lx") % 4 else layout

    BPL = ["BP", "blood pressure"][g("ab1") % 2]
    WL = ["wt", "weight"][g("ab2") % 2]
    FL = ["FHR", "fetal heart rate"][g("ab3") % 2]
    GL = ["GA", "gestational age", "gestational weeks"][g("ab4") % 3]
    ML = ["meds", "medications"][g("ab5") % 2]
    bp_split = g("bp") % 2 == 0
    bp_txt = f"systolic {sys_}, diastolic {dia} mmHg" if bp_split else f"{sys_}/{dia} mmHg"
    ga_txt = f"{ga} weeks" if ga > 0 else "0 weeks (not pregnant)"
    fhr_txt = f"{fhr} bpm" if fhr > 0 else "0 bpm (not applicable)"
    ret = [f"next visit in {days} days", f"return in {days} days", f"follow-up in {days} days"][g("ret") % 3]
    vp = art(vcue) + " visit"

    if layout == 1:
        intros = [
            f"{name} is a {age}-year-old who was seen on {date} for {vp}.",
            f"Midwifery note dated {date}: {vp} for {name}, age {age}.",
            f"This note covers {vp} on {date}. The patient, {name}, is {age} years old.",
            f"{name}, {age} years old, came in on {date} for {vp}.",
        ]
        intro = intros[g("intro") % 4]
        ga_s = f"{cap(GL)} {ga_txt}."
        vit_s = f"Vitals: {BPL} {bp_txt}; {WL} {wt} kg; {FL} {fhr_txt}."
        if g("meds") % 2:
            med_s = f"Current {ML}: " + "; ".join(meds) + "."
        else:
            med_s = "She takes " + natural(meds) + "."
        find_s = [f"Findings: {findings}", f"Exam findings were as follows: {findings}",
                  f"Midwife's assessment - {findings}"][g("fs") % 3]
        plan_s = ("Plan: " if g("pp") % 2 else "") + cap(ret) + ". " + cap(rf) + "."
        if g("pp") % 2:
            plan_s = "Plan: " + ret + ". " + cap(rf) + "."
        mrn_s = f"Chart MRN {mrn} confirmed at check-in."
        items = shuf(seed, i, "ord", [ga_s, vit_s, med_s, find_s, plan_s, mrn_s])
        sep = " " if g("sep") % 2 else "\n"
        text = intro + sep + sep.join(items)
    elif layout == 0:
        lab = {
            "mrn": ["MRN", "Chart #"], "patient": ["Patient", "Name"], "age": ["Age", "Age (yrs)"],
            "date": ["Date", "Visit date", "DOS"], "visit": ["Visit type", "Type", "Visit"],
            "ga": ["GA (wks)", "Gest. weeks", "Gestational age (weeks)"],
            "bp": ["BP", "Blood pressure"], "sbp": ["SBP", "Systolic"], "dbp": ["DBP", "Diastolic"],
            "wt": ["Wt (kg)", "Weight kg"], "fhr": ["FHR (bpm)", "Fetal HR (bpm)"],
            "meds": ["Meds", "Medications"], "findings": ["Findings", "Exam notes", "Assessment"],
            "next": ["Next visit (days)", "Return (days)", "F/U days"], "ref": ["Referral", "Disposition"],
            "room": ["Room"], "prov": ["Provider"],
        }
        L = lambda key: lab[key][g("lab" + key) % len(lab[key])]
        cols = [(L("mrn"), str(mrn)), (L("patient"), name), (L("age"), str(age)), (L("date"), date),
                (L("visit"), vcue), (L("ga"), str(ga)), (L("wt"), wt), (L("fhr"), str(fhr)),
                (L("meds"), "; ".join(meds)), (L("findings"), findings), (L("next"), str(days)),
                (L("ref"), rcue), (L("room"), "R" + str(1 + g("room") % 9)),
                (L("prov"), "CNM-" + f"{1 + g('prov') % 9:02d}")]
        if bp_split:
            cols += [(L("sbp"), str(sys_)), (L("dbp"), str(dia))]
        else:
            cols += [(L("bp"), f"{sys_}/{dia}")]
        cols = shuf(seed, i, "col", cols)
        wrap = g("wrap") % 2 == 0
        def row(cells):
            s = " | ".join(cells)
            return "| " + s + " |" if wrap else s
        header = row([c[0] for c in cols])
        data = row([c[1] for c in cols])
        title = [f"MIDWIFERY VISIT REGISTER - {clinic}", f"{clinic}: daily encounter log"][g("tt") % 2]
        legend = "Legend: GA 0 = not pregnant; FHR 0 = not applicable; BP in mmHg."
        text = title + "\n" + header + "\n" + "-" * 20 + "\n" + data + "\n" + legend
    else:
        temp = f"36.{g('temp') % 10}"
        if g("nf") % 2:
            d1 = f"{name} - intake sheet\nClinic: {clinic}\nMRN {mrn}\nAge: {age}\nDate of service: {date}\nVisit reason: {vcue} visit"
            first_fixed = True
        else:
            d1 = f"INTAKE SHEET ({clinic})\nPatient: {name}\nMRN {mrn}\nAge: {age}\nDate of service: {date}\nVisit reason: {vcue} visit"
            first_fixed = False
        vl = [f"{BPL}: {bp_txt}", f"{WL}: {wt} kg", f"{FL}: {fhr_txt}", f"{GL}: {ga_txt}", f"Temp {temp} C"]
        d2 = "VITALS FLOWSHEET\n" + "\n".join("- " + v for v in shuf(seed, i, "vl", vl))
        d3 = f"MEDICATION LIST ({ML})\nReconciled at visit; allergies reviewed.\n" + "\n".join("- " + m for m in meds)
        d4 = ["MIDWIFE PROGRESS NOTE\nExam: ", "PROGRESS NOTE\nFindings: "][g("d4") % 2] + findings
        d5 = f"PLAN / ORDERS\nFollow-up: {ret}.\nOrders: {cap(rf)}."
        rest = shuf(seed, i, "doc", [d2, d3, d4, d5])
        docs = [d1] + rest if first_fixed else shuf(seed, i, "all", [d1, d2, d3, d4, d5])
        sep = ["\n---\n", "\n\n=====\n\n"][g("dsep") % 2]
        text = sep.join(docs)

    facts = {
        "patient": {"name": name, "age_years": age},
        "encounter": {"date": date, "visit_type": vt, "gestational_weeks": ga},
        "vitals": {"blood_pressure_systolic": sys_, "blood_pressure_diastolic": dia,
                   "weight_kg": weight, "fetal_heart_rate": fhr},
        "medications": meds,
        "findings": findings,
        "plan": {"next_visit_days": days, "referral": ref},
    }
    return {"id": f"d-s{seed}-t816-{i:02d}", "sample_no": 816, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(make_case(a.seed, i)))


if __name__ == "__main__":
    main()
