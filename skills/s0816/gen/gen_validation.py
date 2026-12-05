import argparse
import hashlib
import json
import datetime

def digest(seed, n, tag):
    return hashlib.sha256(f"{seed}-{n}-{tag}".encode()).digest()

def pick(seed, n, tag, seq):
    d = digest(seed, n, tag)
    off = int.from_bytes(d[:8], "big") % len(seq)
    return seq[(n + off) % len(seq)]

def make_row(seed, n):
    firsts = ["Avery", "Blake", "Casey", "Devon", "Ellis", "Finley", "Gray", "Harper", "Indigo", "Jordan", "Kai", "Logan", "Marlow", "Noel", "Oakley", "Parker", "Quinn", "Reese", "Sage", "Tatum", "Uma", "Vale", "Wren", "Xan", "Yara", "Zion"]
    lasts = ["Alder", "Birch", "Cedar", "Dale", "Elm", "Frost", "Glen", "Holt", "Iris", "Jade", "Kestrel", "Lark", "Moss", "North", "Orchard", "Pine", "Quarry", "Reed", "Stone", "Thorne", "Underwood", "Vale", "West", "Yarrow", "Zephyr"]
    first = pick(seed, n, "first", firsts)
    last = pick(seed, n, "last", lasts)
    name = first + " " + last
    recnum = 10000 + n * 137 + (int.from_bytes(digest(seed, n, "rec"), "big") % 100)
    record_id = "REC-" + str(recnum)
    base = datetime.date(2026, 1, 1)
    days = int.from_bytes(digest(seed, n, "date"), "big") % 365
    date = (base + datetime.timedelta(days=days)).isoformat()
    ga = pick(seed, n, "ga", [10, 12, 24, 28, 32, 36, 37, 39, 41, 44])
    fhr = pick(seed, n, "fhr", [60, 80, 100, 105, 110, 120, 130, 140, 150, 160, 200, 220])
    dil = pick(seed, n, "dil", [0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    bp = pick(seed, n, "bp", [(70, 40), (80, 50), (90, 60), (100, 65), (110, 70), (120, 78), (122, 78), (130, 85), (140, 90), (150, 95), (165, 112), (180, 120), (200, 130), (250, 160)])
    sys_bp, dia_bp = bp
    grav = pick(seed, n, "grav", [1, 2, 3, 4])
    para = pick(seed, n, "para", [0, 1, 2, 3])
    narr_templates = [
        "G{grav}P{para} at {ga} weeks admitted in active labor. Cervix {dil} cm dilated. FHT baseline {fhr} bpm with moderate variability.",
        "Patient at {ga} weeks with BP {sys}/{dia} mmHg, fetal heart {fhr} bpm, and {dil} cm dilation; plan for continued labor observation.",
        "{ga}-week gestation, cervical dilation {dil} cm, FHR {fhr} bpm, maternal BP {sys}/{dia} mmHg. Communicating for provider review.",
        "Active labor at {ga} weeks. Exam shows {dil} cm dilation; fetal tracing baseline {fhr} bpm; maternal pressure {sys}/{dia} mmHg.",
        "Transfer note: {ga} weeks pregnant, {dil} cm dilated, FHR {fhr} bpm, BP {sys}/{dia} mmHg. Needs obstetric assessment.",
        "Summary for receiving team: {ga} weeks, dilation {dil} cm, fetal rate {fhr} bpm, maternal BP {sys}/{dia} mmHg."
    ]
    narrative = pick(seed, n, "narr", narr_templates).format(grav=grav, para=para, ga=ga, dil=dil, fhr=fhr, sys=sys_bp, dia=dia_bp)
    facts = {
        "record_id": record_id,
        "patient_full_name": name,
        "encounter_date": date,
        "gestational_age_weeks": ga,
        "fetal_heart_rate_bpm": fhr,
        "cervical_dilation_cm": dil,
        "systolic_bp_mmhg": sys_bp,
        "diastolic_bp_mmhg": dia_bp,
        "narrative_summary": narrative
    }
    templates = [
        """ST. AUGUSTINE REGIONAL MEDICAL CENTER
LABOR AND DELIVERY FLOWSHEET
Patient: {name}    MRN: {record_id}
Encounter date: {date}
Gestation: {ga} weeks
Maternal vitals: BP {sys}/{dia} mmHg
Fetal monitoring: FHR {fhr} bpm
Cervical exam: {dil} cm dilated
Communication note: {narrative}""",
        """PRENATAL RECORD - VISIT SUMMARY
Clinic: Northside Women's Health
Date of service: {date}
Patient: {name}
Record: {record_id}
EGA: {ga} wks
BP: {sys}/{dia}
FHR: {fhr}
Cervix: {dil} cm
Provider note: {narrative}""",
        """TRIAGE ASSESSMENT
Arrival: {date}
Name: {name}
ID: {record_id}
Pregnancy: {ga} weeks
Maternal BP {sys}/{dia} mmHg; fetal heart {fhr} bpm; dilation {dil} cm.
Handoff: {narrative}""",
        """SHIFT HANDOFF WORKSHEET
Patient {name} | {record_id} | {date}
G {ga} weeks. BP {sys}/{dia}. FHR {fhr}. Cervix {dil} cm.
Narrative for receiving provider: {narrative}""",
        """PROGRESS NOTE
{name}, {record_id}
DOS {date}
Obstetric history: currently {ga} weeks.
Exam: BP {sys}/{dia} mmHg, FHR {fhr} bpm, cervical dilation {dil} cm.
Summary: {narrative}""",
        """DELIVERY LOG - BAY 3
Log date {date}
Patient {name} / {record_id}
Gestation {ga} weeks
Vitals BP {sys}/{dia} mmHg
Fetal tracing FHR {fhr} bpm
Exam dilation {dil} cm
Note to provider: {narrative}""",
        """LABOR CURVE WORKSHEET
Date {date} | Patient {name} | Record {record_id}
Weeks gestation: {ga}
Systolic/diastolic: {sys}/{dia} mmHg
Fetal heart rate: {fhr} bpm
Cervical dilation: {dil} cm
Communication: {narrative}""",
        """{record_id}
Patient name: {name}
Encounter: {date}
BP {sys}/{dia} mmHg
Dilation {dil} cm
FHR {fhr} bpm
GA {ga} weeks
Narrative summary: {narrative}""",
        """OB TRIAGE PACKET
Patient: {name}
Record ID: {record_id}
Seen: {date}
Gestational age: {ga} weeks
Maternal systolic/diastolic: {sys}/{dia} mmHg
Fetal heart rate: {fhr} bpm
Cervical dilation: {dil} cm
Provider communication: {narrative}""",
        """CLINICAL HANDOFF FORM
To: covering midwife
From: labor board
Patient: {name}
MRN: {record_id}
Date: {date}
GA: {ga} wks
BP: {sys}/{dia}
FHR: {fhr}
Cervix: {dil} cm
Summary: {narrative}""",
        """NURSING NOTE
{date} - {name} ({record_id})
Pregnant at {ga} weeks. Vitals: BP {sys}/{dia} mmHg. Fetal heart {fhr} bpm. Cervical exam {dil} cm.
Narrative: {narrative}""",
        """MIDWIFERY RECORD
Client: {name}
Chart: {record_id}
Visit date: {date}
Gestation by dates: {ga} weeks
Blood pressure: {sys}/{dia} mmHg
Fetal heart tones: {fhr} bpm
Dilation: {dil} cm
Care summary: {narrative}"""
    ]
    idx = (n + int.from_bytes(digest(seed, n, "layout"), "big")) % len(templates)
    input_text = templates[idx].format(name=name, record_id=record_id, date=date, ga=ga, fhr=fhr, dil=dil, sys=sys_bp, dia=dia_bp, narrative=narrative)
    return {"id": "v-816-" + str(n).zfill(2), "sample_no": 816, "input": input_text, "facts": facts}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
