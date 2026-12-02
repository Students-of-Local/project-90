#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0816"
SAMPLE_NO = 816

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

FIRST = ["Alma", "Brenna", "Corin", "Dara", "Esme", "Farah", "Greta", "Hana"]
LAST = ["Okafor", "Lindqvist", "Mendes", "Tanaka", "Ruiz", "Kowalski", "Haddad", "Osei"]
CLINIC = ["Harbor Family Clinic", "Riverside Midwife Practice", "Northgate Women's Health", "Cedar Birth Center"]
DAY_WORDS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


def draw(seed, n, key, mod):
    h = hashlib.sha256(f"{seed}-{n}-{key}".encode()).hexdigest()
    return int(h, 16) % mod


def make_row(seed, n):
    visit_types = list(VISIT_CUES)
    statuses = list(STATUS_CUES)
    # rotate choices so every value appears across rows
    visit = visit_types[(n + seed + draw(seed, n, "v", 2)) % len(visit_types)]
    status = statuses[(n * 2 + seed + draw(seed, n, "s", 2)) % len(statuses)]
    pid = f"PT-{1000 + draw(seed, n, 'pid', 8999)}"
    month = 1 + draw(seed, n, "m", 12)
    day = 1 + draw(seed, n, "d", 28)
    year = 2025 + draw(seed, n, "y", 2)
    date = f"{year:04d}-{month:02d}-{day:02d}"
    weeks = 8 + draw(seed, n, "w", 32) if visit == "prenatal" else (
        draw(seed, n, "w2", 45) if visit == "intrapartum" else draw(seed, n, "w3", 40))
    interval = [7, 14, 21, 28, 42, 56][draw(seed, n, "i", 6)]
    vcue = VISIT_CUES[visit][draw(seed, n, "vc", len(VISIT_CUES[visit]))]
    scue = STATUS_CUES[status][draw(seed, n, "sc", len(STATUS_CUES[status]))]
    first = FIRST[draw(seed, n, "f", len(FIRST))]
    last = LAST[draw(seed, n, "l", len(LAST))]
    clinic = CLINIC[draw(seed, n, "c", len(CLINIC))]
    day_word = DAY_WORDS[draw(seed, n, "dw", len(DAY_WORDS))]
    style = draw(seed, n, "style", 3)

    if style == 0:
        text = (
            f"{clinic} - encounter note\n"
            f"Patient ID: {pid}    Patient: {first} {last}\n"
            f"Date of service: {date} ({day_word})\n"
            f"Visit: {vcue} at {weeks} weeks gestation.\n"
            f"Assessment: {scue}.\n"
            f"Return in {interval} days."
        )
    elif style == 1:
        text = (
            f"Chart {pid} / {last}, {first}\n"
            f"seen {date}; {vcue}; GA {weeks} wks\n"
            f"Provider impression: {scue}\n"
            f"Next scheduled visit in {interval} days."
        )
    else:
        text = (
            f"ENCOUNTER RECORD\n"
            f"- Patient identifier: {pid}\n"
            f"- Encounter date: {date}\n"
            f"- Visit category: {vcue}\n"
            f"- Gestational age: {weeks} weeks\n"
            f"- Status: {scue}\n"
            f"- Follow-up interval: {interval} days"
        )

    facts = {
        "patient_id": pid,
        "encounter_date": date,
        "visit_type": visit,
        "gestational_weeks": weeks,
        "status": status,
        "interval_days": interval,
    }
    return {"input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": row["input"],
            "facts": row["facts"],
        })
    for r in out:
        sys.stdout.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
