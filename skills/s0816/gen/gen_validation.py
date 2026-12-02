#!/usr/bin/env python3
"""Validation cases for nurse-midwife chart summaries. Seeded, stdlib only."""
import argparse
import hashlib
import json

SAMPLE_NO = 816
VISITS = ["prenatal", "postpartum", "intrapartum", "well_woman"]
VISIT_CUES = {
    "prenatal": ["prenatal visit", "antenatal"],
    "postpartum": ["postpartum", "after delivery"],
    "intrapartum": ["in labor", "intrapartum"],
    "well_woman": ["well woman", "annual exam"],
}
STATUS_CUES = {
    "stable": ["stable", "no concerns"],
    "monitor": ["monitor", "watch closely"],
    "refer": ["refer", "referral"],
}
# Slot order follows the visit cycle so the chart story matches the visit.
PLANS = [
    (28, 14),
    (39, 42),
    (40, 0),
    (0, 365),
    (45, -7),
    (37, 3),
    (41, 1),
    (0, 180),
    (6, -1),
    (42, 28),
]
STATUSES = [
    "monitor", "refer", "stable", "monitor", "refer",
    "stable", "monitor", "refer", "stable", "monitor",
]
FIRST = ["Nia", "Petra", "Sable", "Willa", "Inez", "Maren", "Tova", "Lila", "Ruth", "Eden"]
LAST = ["Solano", "Bergstrom", "Okonkwo", "Nair", "Adler", "Ibarra", "Cho", "Petrov", "Quincy", "Dalton"]
PLACES = [
    "Larkspur Birth Cottage",
    "Westbend Midwifery",
    "Pineshore Women Clinic",
    "Redmaple Maternity",
    "Hillford CNM Office",
    "Quarry Lane Birth Center",
    "Millhaven Maternity Desk",
    "Brookfield CNM Collective",
    "Stoneferry Birth Rooms",
    "Lowridge Midwifery Studio",
]
STAFF = [
    "CNM Jules Ortega",
    "CNM Pam Nguyen",
    "CNM Robin Hale",
    "CNM Ade Brooks",
    "CNM S Keller",
    "CNM Noor Rahman",
    "CNM Ellis Ward",
    "CNM Tessa Blum",
    "CNM Omar Singh",
    "CNM Cleo Marten",
]
MARKS = ["alder", "birch", "drift", "ember", "flint", "grove", "hazel", "ivory", "juniper", "kelp"]
VISIT_SENTENCE = {
    "prenatal visit": "She attended a prenatal visit and stayed through the full clinic block.",
    "antenatal": "She attended antenatal care and stayed through the full clinic block.",
    "postpartum": "She attended postpartum care and stayed through the full clinic block.",
    "after delivery": "She was seen after delivery and stayed through the full clinic block.",
    "in labor": "She is in labor and has been on the unit since early morning.",
    "intrapartum": "She is receiving intrapartum care and has been on the unit since early morning.",
    "well woman": "She attended a well woman checkup and completed the screening interview.",
    "annual exam": "She attended an annual exam and completed the screening interview.",
}
STATUS_CLAUSE = {
    "stable": "she is stable for midwifery care to continue",
    "no concerns": "there are no concerns for midwifery care to continue",
    "monitor": "we should monitor home readings until the next time we meet",
    "watch closely": "we should watch closely until the next time we meet",
    "refer": "we should refer the case to the hospital obstetricians",
    "referral": "a referral to the hospital obstetricians is underway",
}
STATUS_FRAMES = [
    "My impression is that {c}.",
    "The note for the covering midwife says {c}.",
    "Clinical read on this encounter: {c}.",
    "Impression for the packet: {c}.",
    "Message to the team: {c}.",
    "What the next clinician should know is {c}.",
    "Handoff impression: {c}.",
    "Shared plan language: {c}.",
    "Worksheet impression: {c}.",
    "Card impression: {c}.",
]
WEEK_LINES = [
    "Combined dating reads {w} weeks and fetal movement has been noticed since yesterday.",
    "The birth record carries {w} weeks at the time of birth and feeding is underway.",
    "Ultrasound dating on admission is {w} weeks and contractions are regular.",
    "The dating field shows {w} weeks because she is not pregnant.",
    "A first trimester scan still reads {w} weeks with no revision since then.",
    "Maternal dating at birth was {w} weeks and lochia is light.",
    "Admission dating is {w} weeks and the bag of waters is intact.",
    "Screening history records {w} weeks and contraception was reviewed.",
    "Last menses dating reads {w} weeks and nausea has eased.",
    "The birth dating line reads {w} weeks and the perineum is healing.",
]
DAY_LINES = [
    "Scheduling entered {n} days on the recall line of this chart.",
    "The home calendar shows {n} days until the midwife plans to return to this address.",
    "The grease board has {n} days written for the next bedside review.",
    "The wellness book lists {n} days until the next open slot.",
    "The portal hold is {n} days from the stamp on this thread.",
    "Clinic recall was written as {n} days from the note you are reading.",
    "The receiving desk marked {n} days for the next maternal check.",
    "Her primary office asked for {n} days before the next shared visit.",
    "The worksheet recall cell has {n} days filled in beside the plan.",
    "The appointment card shows {n} days before she comes back.",
]


def u64(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


def letters(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    found = [ch for ch in digest if ch.isalpha()]
    return "".join(found[:6]) if found else "abcdef"


def pick_int(seed, n, lo, hi, banned):
    span = hi - lo + 1
    start = u64(seed, n)
    for k in range(span):
        value = lo + (start + k) % span
        if value not in banned:
            return value
    for value in range(lo, hi + 1):
        if value not in banned:
            return value
    return lo


def choose_date(seed, i, banned):
    for k in range(90):
        year = 2024 + u64(seed, 10000 + i * 90 + k) % 4
        month = 1 + u64(seed, 20000 + i * 90 + k) % 12
        day = 1 + u64(seed, 30000 + i * 90 + k) % 28
        if month in banned or day in banned:
            continue
        return f"{year:04d}-{month:02d}-{day:02d}"
    for month in range(1, 13):
        for day in range(1, 29):
            if month not in banned and day not in banned:
                return f"2027-{month:02d}-{day:02d}"
    return "2027-11-23"


def make_pid(slot, num):
    return [
        f"KQ-{num}",
        f"BN{num}",
        f"WL-{num}-M",
        f"RM{num}X",
        f"HF-{num}",
        f"QL{num}",
        f"MH-{num}-C",
        f"BF{num}N",
        f"SF-{num}",
        f"LR{num}K",
    ][slot]


def build_context(seed, i):
    slot = i % 10
    visit = VISITS[slot % 4]
    status = STATUSES[slot]
    weeks, interval = PLANS[slot]
    vcue = VISIT_CUES[visit][u64(seed, 100 + i) % 2]
    scue = STATUS_CUES[status][u64(seed, 200 + i) % 2]
    banned = {weeks, interval, abs(interval)}
    date = choose_date(seed, i, banned)
    month = int(date[5:7])
    day = int(date[8:10])
    banned = banned | {month, day}
    num = 10000 + u64(seed, 4000 + i) % 90000
    ctx = {
        "place": PLACES[slot],
        "mark": MARKS[slot] + letters(seed, 8000 + i),
        "pid": make_pid(slot, num),
        "patient": FIRST[slot] + " " + LAST[slot],
        "visit": VISIT_SENTENCE[vcue],
        "weeks_line": WEEK_LINES[slot].format(w=weeks),
        "status": STATUS_FRAMES[slot].format(c=STATUS_CLAUSE[scue]),
        "interval": DAY_LINES[slot].format(n=interval),
        "date": date,
        "staff": STAFF[slot],
        "sys": pick_int(seed, 5000 + i, 102, 138, banned),
        "dia": pick_int(seed, 5100 + i, 62, 88, banned),
        "pulse": pick_int(seed, 5200 + i, 64, 96, banned),
        "lb": pick_int(seed, 5300 + i, 132, 188, banned),
        "fht": pick_int(seed, 5400 + i, 118, 162, banned),
        "cm": pick_int(seed, 5500 + i, 3, 9, banned),
        "mins": pick_int(seed, 5600 + i, 3, 10, banned),
    }
    facts = {
        "patient_id": ctx["pid"],
        "encounter_date": date,
        "visit_type": visit,
        "gestational_weeks": weeks,
        "status": status,
        "interval_days": interval,
    }
    return slot, ctx, facts


def doc_consult(c):
    return "\n".join([
        c["place"],
        "Outgoing maternity consult for the receiving obstetric service",
        "Filing batch " + c["mark"],
        "Record holder " + c["pid"],
        "Patient " + c["patient"],
        "Allergies: penicillin rash. Medicines: a vitamin tablet each morning.",
        c["visit"],
        "Blood pressure " + str(c["sys"]) + "/" + str(c["dia"]) + ", pulse " + str(c["pulse"]) + ", weight " + str(c["lb"]) + " pounds.",
        "Urine protein negative. Fetal heart rate " + str(c["fht"]) + " by Doppler.",
        c["weeks_line"],
        c["status"],
        c["interval"],
        "Letter date " + c["date"],
        "Signed " + c["staff"],
    ])


def doc_home(c):
    return "\n".join([
        "Home visit narrative for the covering midwife",
        "I saw " + c["patient"] + " at her apartment through " + c["place"] + ".",
        c["status"],
        c["weeks_line"],
        "Lochia is light, the perineum is comfortable, and the infant is feeding at the breast.",
        c["visit"],
        c["interval"],
        "She has help overnight and knows the warning signs for bleeding and headache.",
        "Narrative filed " + c["date"],
        "Chart file " + c["pid"],
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_flow(c):
    return "\n".join([
        "BIRTH UNIT FLOWSHEET",
        "Banner " + c["pid"] + " Site " + c["place"],
        "Service day " + c["date"],
        "Name " + c["patient"],
        "Arrival " + c["visit"],
        "Exam cervix " + str(c["cm"]) + " cm, contractions every " + str(c["mins"]) + " minutes, waters intact.",
        "Dating " + c["weeks_line"],
        "Impression " + c["status"],
        "Board " + c["interval"],
        "Support person remains at the bedside. Clear fluids allowed.",
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_wellness(c):
    return "\n".join([
        c["place"],
        "WELLNESS PACKET",
        "Client " + c["patient"],
        "Token " + c["pid"],
        "Section A. Reason",
        c["visit"],
        "Section B. Screening",
        "Pap history reviewed. Breasts examined. Contraception discussed. Mood screen negative.",
        "Section C. Measurements",
        "Pressure " + str(c["sys"]) + "/" + str(c["dia"]) + ". Weight " + str(c["lb"]) + " pounds.",
        c["weeks_line"],
        "Section D. Impression",
        c["status"],
        "Section E. Recall",
        c["interval"],
        "Filed " + c["date"],
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_portal(c):
    return "\n".join([
        "Patient portal thread",
        "From the CNM desk at " + c["place"],
        "Thread stamp " + c["date"],
        "First message",
        "Please file this under " + c["patient"] + ".",
        c["visit"],
        "Header record " + c["pid"],
        "Second message",
        "Vitals on the thread are pressure " + str(c["sys"]) + "/" + str(c["dia"]) + " and fetal heart " + str(c["fht"]) + ".",
        c["weeks_line"],
        "Third message",
        c["status"],
        c["interval"],
        "No chest pain, no heavy bleeding, and the vitamin was taken today.",
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_nursery(c):
    return "\n".join([
        "Note to the newborn clinic",
        "About " + c["patient"] + ", whose maternal chart is " + c["pid"],
        c["visit"],
        "The infant is nursing, stools are transitioning, and a weight check is planned with you.",
        c["weeks_line"],
        "Maternal blood pressure was reviewed and the bladder is emptying without trouble.",
        c["status"],
        c["interval"],
        "This note was dictated at " + c["place"] + ".",
        "Dictation date " + c["date"],
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_transfer(c):
    return "\n".join([
        "TRANSFER HANDOFF",
        "From " + c["place"] + " to the hospital obstetric unit",
        "SITUATION",
        c["visit"],
        c["patient"] + " is on the way with her support person.",
        "BACKGROUND",
        c["weeks_line"],
        "Membranes are intact. Cervix " + str(c["cm"]) + " cm. Contractions every " + str(c["mins"]) + " minutes.",
        "ASSESSMENT",
        c["status"],
        "RECOMMENDATION",
        c["interval"],
        "Chart " + c["pid"] + " travels with the patient.",
        "Handoff date " + c["date"],
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_pcp(c):
    return "\n".join([
        "Letter to primary care",
        "Dear colleague at the family practice near " + c["place"] + ",",
        "I am writing about " + c["patient"] + ".",
        "Our file number is " + c["pid"] + ".",
        "The shared date on this letter is " + c["date"] + ".",
        "Problem list: screening complete, contraception current, mood screen negative, no surgery.",
        c["weeks_line"],
        "Thyroid unremarkable, breasts without a mass, abdomen soft.",
        "Pressure " + str(c["sys"]) + "/" + str(c["dia"]) + ", weight " + str(c["lb"]) + " pounds, pulse " + str(c["pulse"]) + ".",
        c["visit"],
        c["interval"],
        c["status"],
        "Please continue the vitamin and send any imaging to our office.",
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_sheet(c):
    return "\n".join([
        "MATERNITY WORKSHEET",
        "Practice " + c["place"],
        "Patient name | " + c["patient"],
        "File number | " + c["pid"],
        "Sheet date | " + c["date"],
        "Allergies | penicillin rash",
        "Medicines | vitamin tablet",
        "Blood pressure | " + str(c["sys"]) + "/" + str(c["dia"]),
        "Pulse | " + str(c["pulse"]),
        "Weight pounds | " + str(c["lb"]),
        "Fetal heart | " + str(c["fht"]),
        "Urine protein | negative",
        "Narrative",
        c["visit"],
        c["weeks_line"],
        c["status"],
        c["interval"],
        "Birth plan is a water friendly room when the time comes, with the same midwife group.",
        "Filing batch " + c["mark"],
        c["staff"],
    ])


def doc_card(c):
    return "\n".join([
        "APPOINTMENT CARD",
        c["place"],
        "Holder " + c["patient"],
        "Printed " + c["date"],
        "File " + c["pid"],
        "Reason",
        c["visit"],
        "Dating",
        c["weeks_line"],
        "Impression",
        c["status"],
        "Return",
        c["interval"],
        "Bring the feeding log and a list of questions for the midwife.",
        "Addendum: vitals at printing were pressure " + str(c["sys"]) + "/" + str(c["dia"]) + " and pulse " + str(c["pulse"]) + ".",
        "Filing batch " + c["mark"],
        c["staff"],
    ])


DOCS = [
    doc_consult,
    doc_home,
    doc_flow,
    doc_wellness,
    doc_portal,
    doc_nursery,
    doc_transfer,
    doc_pcp,
    doc_sheet,
    doc_card,
]


def row_for(seed, i):
    slot, ctx, facts = build_context(seed, i)
    tag = letters(seed, 9000 + i)
    return {
        "id": f"v-816-{i:02d}-{tag}",
        "sample_no": SAMPLE_NO,
        "input": DOCS[slot](ctx),
        "facts": facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(row_for(args.seed, i)))


if __name__ == "__main__":
    main()
