import argparse
import hashlib
import json
import sys

FAMILY = "s0880"
TASK_STATEMENT = "Maintain records of prisoners' identification and charges."

NAMES = [
    "Dana R. Whitfield", "Marcus L. Ortega", "Priya N. Calloway", "Tobias J. Ferreira",
    "Elena V. Marchetti", "Samuel K. Dunmore", "Ingrid T. Halvorsen", "DeShawn A. Pruitt",
    "Yusuf M. Abernathy", "Clara B. Nakamura",
]
BOOKING_PREFIX = ["BK-", "JB-", "BKG", "B-"]
SEX_VALUES = ["male", "female", "unknown"]
SEX_CUES = {
    "male": ["male", "sex: m"],
    "female": ["female", "sex: f"],
    "unknown": ["unknown", "not recorded"],
}
DEGREE_VALUES = ["felony", "misdemeanor", "infraction"]
DEGREE_CUES = {
    "felony": ["felony", "class a felony", "class b felony"],
    "misdemeanor": ["misdemeanor", "class a misdemeanor"],
    "infraction": ["infraction", "violation"],
}
OFFENSES = [
    ("PC 484(a)", "Theft of property"),
    ("PC 245(a)(1)", "Assault with a deadly weapon"),
    ("PC 459", "Burglary"),
    ("PC 148(a)(1)", "Resisting an officer"),
    ("VC 14601.1", "Driving with license suspended"),
    ("PC 415(1)", "Disturbing the peace"),
    ("PC 496(a)", "Receiving stolen property"),
    ("HS 11350(a)", "Possession of a controlled substance"),
]


def h(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def build(seed, n):
    k = h(seed, n)
    name = NAMES[k % len(NAMES)]
    bk = BOOKING_PREFIX[(k >> 4) % len(BOOKING_PREFIX)]
    booking = f"{bk}{10000 + (k >> 8) % 89999}"
    year = 1960 + (k >> 12) % 45
    month = 1 + (k >> 16) % 12
    day = 1 + (k >> 20) % 28
    dob = f"{year:04d}-{month:02d}-{day:02d}"
    sex = SEX_VALUES[(k >> 24) % 3]
    ncharges = 1 + (k >> 28) % 3
    charges = []
    for i in range(ncharges):
        j = (k >> (32 + 3 * i)) % len(OFFENSES)
        statute, desc = OFFENSES[j]
        deg = DEGREE_VALUES[(k >> (40 + 2 * i)) % 3]
        charges.append({"statute": statute, "description": desc, "degree": deg})
    facts = {"prisoner": {"full_name": name, "booking_number": booking,
                          "date_of_birth": dob, "sex": sex}, "charges": charges}

    dob_plain = dob
    dob_long = f"{dob[:4]}-{dob[5:7]}-{dob[8:]}"
    sex_cue = SEX_CUES[sex][(k >> 3) % 2]
    if (k >> 6) % 2 == 0:
        head = f"{name} was booked under {booking}."
    else:
        head = f"Intake packet, booking {booking}, for the subject identified as {name}."
    lines = [head,
             f"Date of birth: {dob_plain}. Sex: {sex_cue}."]
    lines.append("Charges on the booking sheet:")
    for i, c in enumerate(charges):
        cue = DEGREE_CUES[c["degree"]][(k >> (9 + i)) % len(DEGREE_CUES[c["degree"]])]
        if (k >> (14 + i)) % 2 == 0:
            lines.append(f"- {c['statute']} | {c['description']} | {cue}")
        else:
            lines.append(f"{i + 1}) Statute {c['statute']}: {c['description']}, classed as {cue}.")
    if (k >> 18) % 3 == 0:
        lines.append(f"Note: DOB stated as {dob_long}.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    out = sys.stdout
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t880-{n:02d}", "sample_no": 880,
               "input": text, "facts": facts}
        out.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
