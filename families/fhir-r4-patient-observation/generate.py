"""Synthetic generator for fhir-r4-patient-observation (HL7 FHIR R4 4.0.1 + Vital Signs profile)."""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "fhir-r4-patient-observation"
STANDARD_REF = "HL7 FHIR R4 (4.0.1) Patient + Observation Vital Signs Profile"
SOURCE_URL = "https://hl7.org/fhir/R4/vitalsigns.html"
SOURCE_VERSION = "HL7 FHIR R4 (4.0.1)"
LICENSE_STR = "CC0-1.0 (HL7 FHIR R4 specification; synthetic non-PHI generator)"

# Disjoint synthetic name pools between public and sealed to guarantee 0 decontam overlap
PUB_GIVEN_F = ["Elena", "Maren", "Nadia", "Tessa", "Clara", "Hana", "Priya", "Sonia", "Lydia", "Keiko", "Amara", "Freya"]
PUB_GIVEN_M = ["Marcus", "Owen", "Devon", "Tariq", "Caleb", "Rohan", "Simon", "Kenji", "Gavin", "Mateo", "Nolan", "Idris"]
PUB_FAMILY = ["Vance", "Hale", "Kowalski", "Okafor", "Sato", "Delgado", "Bauer", "Nasser", "Lindholm", "Patel", "Morales", "Chen"]

SEAL_GIVEN_F = ["Beatrix", "Ingrid", "Camille", "Farah", "Paloma", "Rina", "Daphne", "Amina", "Sylvie", "Mina", "Yara", "Zora"]
SEAL_GIVEN_M = ["Arthur", "Bram", "Cedric", "Elias", "Felix", "Hector", "Julian", "Leander", "Oscar", "Rafael", "Tobias", "Victor"]
SEAL_FAMILY = ["Alder", "Bramwell", "Carver", "Dumont", "Esposito", "Falk", "Galloway", "Holm", "Ibarra", "Jansen", "Keller", "Mercer"]

MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# Verified LOINC & UCUM pairs from R4 vitalsigns valuesets
VITALS_SPEC = [
    ("8867-4", "Heart rate", "/min", "beats/minute", 52, 118, 0, ["HR", "heart rate", "pulse"]),
    ("9279-1", "Respiratory rate", "/min", "breaths/minute", 12, 26, 0, ["RR", "respiratory rate", "resp rate"]),
    ("8310-5", "Body temperature", "Cel", "C", 36.1, 39.2, 1, ["temp", "oral temperature", "body temperature"]),
    ("8310-5", "Body temperature", "[degF]", "degF", 97.0, 102.4, 1, ["temp", "temperature", "oral temp"]),
    ("29463-7", "Body weight", "kg", "kg", 48.0, 115.0, 1, ["wt", "weight", "body weight"]),
    ("29463-7", "Body weight", "[lb_av]", "[lb_av]", 105.0, 240.0, 1, ["wt", "weight"]),
    ("8302-2", "Body height", "cm", "cm", 150.0, 198.0, 1, ["ht", "height", "stature"]),
    ("2708-6", "Oxygen saturation in Arterial blood", "%", "%", 92, 100, 0, ["SpO2", "O2 sat", "oxygen saturation"]),
]

NUM_WORDS_INT = {
    12: "twelve", 14: "fourteen", 16: "sixteen", 18: "eighteen", 20: "twenty", 22: "twenty-two",
    60: "sixty", 64: "sixty-four", 68: "sixty-eight", 72: "seventy-two", 76: "seventy-six",
    80: "eighty", 84: "eighty-four", 88: "eighty-eight", 92: "ninety-two", 96: "ninety-six", 98: "ninety-eight",
}


def _unit_text(ucum: str, rng: random.Random) -> str:
    choices = {
        "/min": ["bpm", "/min", "per min"] if rng.random() < 0.7 else ["breaths/min", "/min"],
        "Cel": ["C", "deg C", "°C"],
        "[degF]": ["F", "deg F", "°F"],
        "kg": ["kg", "kilograms"],
        "[lb_av]": ["lb", "lbs", "pounds"],
        "cm": ["cm", "centimeters"],
        "%": ["%", "percent"],
    }
    return rng.choice(choices[ucum])


def _make_fhir_expected(
    pat_id: str,
    given: str,
    family: str,
    gender: str,
    birth_date: str,
    recorded_at: str,
    loinc: str,
    display: str,
    ucum: str,
    unit_disp: str,
    val: int | float,
) -> dict[str, Any]:
    return {
        "patient": {
            "resourceType": "Patient",
            "id": pat_id,
            "name": [{"family": family, "given": [given]}],
            "gender": gender,
            "birthDate": birth_date,
        },
        "observation": {
            "resourceType": "Observation",
            "id": f"obs-{pat_id}",
            "status": "final",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                            "code": "vital-signs",
                            "display": "Vital Signs",
                        }
                    ]
                }
            ],
            "code": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": loinc,
                        "display": display,
                    }
                ]
            },
            "subject": {"reference": f"Patient/{pat_id}"},
            "effectiveDateTime": recorded_at,
            "valueQuantity": {
                "value": val,
                "unit": unit_disp,
                "system": "http://unitsofmeasure.org",
                "code": ucum,
            },
        },
    }


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    given_f = SEAL_GIVEN_F if is_sealed else PUB_GIVEN_F
    given_m = SEAL_GIVEN_M if is_sealed else PUB_GIVEN_M
    families = SEAL_FAMILY if is_sealed else PUB_FAMILY

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts generating split {split}")

        is_inc = len(rows) < n_incomplete
        gender = rng.choice(["female", "male"])
        given = rng.choice(given_f if gender == "female" else given_m)
        family = rng.choice(families)
        sex_short = "F" if gender == "female" else "M"
        sex_word = "female" if gender == "female" else "male"

        by = rng.randint(1996, 2008) if is_sealed else rng.randint(1950, 1995)
        bm = rng.randint(1, 12)
        bd = rng.randint(1, 28)
        birth_iso = f"{by:04d}-{bm:02d}-{bd:02d}"

        ry = 2026 if not is_sealed else 2025
        rm = rng.randint(1, 11)
        rd = rng.randint(1, 28)
        rh = rng.randint(7, 21)
        rmin = rng.choice([0, 15, 30, 45])
        recorded_at = f"{ry:04d}-{rm:02d}-{rd:02d}T{rh:02d}:{rmin:02d}:00Z"

        loinc, display, ucum, unit_disp, lo, hi, dec, labels = rng.choice(VITALS_SPEC)
        if dec == 0:
            val: int | float = rng.randint(int(lo), int(hi))
        else:
            val = round(rng.uniform(float(lo), float(hi)), 1)

        label = rng.choice(labels)
        if ucum == "/min" and loinc == "9279-1":
            u_str = rng.choice(["breaths/min", "/min", "per min"])
        elif ucum == "/min":
            u_str = rng.choice(["bpm", "beats/min", "/min"])
        else:
            u_str = _unit_text(ucum, rng)

        # Pick formatting style: structured CSV/triage (code-parseable) vs clinical narrative prose (model needed)
        style = rng.choices(["csv", "triage", "narrative_prose", "spoken_prose"], weights=[20, 30, 30, 20])[0]

        if not is_sealed:
            if style == "csv":
                note = f"CSV: {family},{given},{sex_short},{birth_iso},{label},{val},{u_str}"
                diff = "easy"
            elif style == "triage":
                note = f"Pt: {given} {family} ({sex_short}), DOB: {birth_iso}; {label} {val} {u_str}."
                diff = "easy"
            elif style == "narrative_prose":
                note = f"Intake summary for {sex_word} patient {given} {family}, born {MONTHS_LONG[bm-1]} {bd}, {by}. Measured {label} at {val} {u_str}."
                diff = "medium"
            else:
                if dec == 0 and int(val) in NUM_WORDS_INT and rng.random() < 0.7:
                    v_txt = NUM_WORDS_INT[int(val)]
                else:
                    v_txt = str(val)
                note = f"Walk-in note: {family}, {given} ({sex_word}, birthdate {bm:02d}/{bd:02d}/{by}) had {label} recorded as {v_txt} {u_str}."
                diff = "hard"
        else:
            # Distinct phrasing for sealed split to keep 13-gram overlap at 0
            if style == "csv":
                note = f"ROW|{family}|{given}|{sex_short}|{birth_iso}|{label}|{val}|{u_str}"
                diff = "easy"
            elif style == "triage":
                note = f"Chart entry — {given} {family} [{sex_short}] DOB={birth_iso} | {label}: {val} {u_str}"
                diff = "easy"
            elif style == "narrative_prose":
                note = f"Clinic arrival: {given} {family}, a {sex_word} born on {bd} {MONTHS_LONG[bm-1]} {by}; nursing checked {label} = {val} {u_str}."
                diff = "medium"
            else:
                if dec == 0 and int(val) in NUM_WORDS_INT and rng.random() < 0.7:
                    v_txt = NUM_WORDS_INT[int(val)]
                else:
                    v_txt = str(val)
                note = f"Nurse log for {family}, {given} ({sex_word}; born {bm:02d}-{bd:02d}-{by}) notes {label} of {v_txt} {u_str}."
                diff = "hard"

        if is_inc:
            miss_choice = rng.choice([["recorded_at"], ["intake_note"], ["intake_note", "recorded_at"]])
            inp: dict[str, Any] = {
                "intake_note": None if "intake_note" in miss_choice else note,
                "recorded_at": None if "recorded_at" in miss_choice else recorded_at,
            }
            expected: Any = make_sendback_expected(miss_choice)
            diff = "hard"
        else:
            inp = {"intake_note": note, "recorded_at": recorded_at}
            pat_id = f"pat-{split}-{idx + 1:04d}"
            expected = _make_fhir_expected(
                pat_id, given, family, gender, birth_iso, recorded_at, loinc, display, ucum, unit_disp, val
            )

        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=idx,
                inp=inp,
                expected=expected,
                incomplete=is_inc,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=Path(__file__),
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )
    return rows
