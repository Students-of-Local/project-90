"""Pure-code baseline solver for fhir-r4-patient-observation.

Parses structured CSV/triage intake lines with regex and constructs FHIR R4 JSON;
free-form clinical narrative prose (spelled-out dates/numbers/phrasing) demonstrates model value.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["intake_note", "recorded_at"]

LOINC_MAP = {
    "hr": ("8867-4", "Heart rate", "/min", "beats/minute"),
    "heart rate": ("8867-4", "Heart rate", "/min", "beats/minute"),
    "pulse": ("8867-4", "Heart rate", "/min", "beats/minute"),
    "rr": ("9279-1", "Respiratory rate", "/min", "breaths/minute"),
    "respiratory rate": ("9279-1", "Respiratory rate", "/min", "breaths/minute"),
    "resp rate": ("9279-1", "Respiratory rate", "/min", "breaths/minute"),
    "temp": ("8310-5", "Body temperature", "Cel", "C"),
    "temperature": ("8310-5", "Body temperature", "Cel", "C"),
    "oral temp": ("8310-5", "Body temperature", "Cel", "C"),
    "oral temperature": ("8310-5", "Body temperature", "Cel", "C"),
    "body temperature": ("8310-5", "Body temperature", "Cel", "C"),
    "wt": ("29463-7", "Body weight", "kg", "kg"),
    "weight": ("29463-7", "Body weight", "kg", "kg"),
    "body weight": ("29463-7", "Body weight", "kg", "kg"),
    "ht": ("8302-2", "Body height", "cm", "cm"),
    "height": ("8302-2", "Body height", "cm", "cm"),
    "stature": ("8302-2", "Body height", "cm", "cm"),
    "spo2": ("2708-6", "Oxygen saturation in Arterial blood", "%", "%"),
    "o2 sat": ("2708-6", "Oxygen saturation in Arterial blood", "%", "%"),
    "oxygen saturation": ("2708-6", "Oxygen saturation in Arterial blood", "%", "%"),
}


def _map_unit(loinc: str, u_raw: str) -> tuple[str, str]:
    u = u_raw.strip().lower().rstrip(".")
    if loinc == "8310-5":
        if "f" in u:
            return "[degF]", "degF"
        return "Cel", "C"
    if loinc == "29463-7":
        if "lb" in u or "pound" in u:
            return "[lb_av]", "[lb_av]"
        return "kg", "kg"
    if loinc == "8302-2":
        if "in" in u:
            return "[in_i]", "[in_i]"
        return "cm", "cm"
    if loinc == "2708-6":
        return "%", "%"
    if loinc == "9279-1":
        return "/min", "breaths/minute"
    return "/min", "beats/minute"


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    note = str(case_input["intake_note"]).strip()
    recorded_at = str(case_input["recorded_at"]).strip()

    given = family = gender = dob = label = u_raw = ""
    val_num: int | float | None = None

    # 1. Structured CSV / pipe row
    m_csv = re.match(r"^(?:CSV:\s*|ROW\|)([^,|]+)[,|]([^,|]+)[,|]([MF])[,|](\d{4}-\d{2}-\d{2})[,|]([^,|]+)[,|](\d+(?:\.\d+)?)[,|](.+)$", note)
    # 2. Structured triage line with ISO DOB
    m_tri = re.match(
        r"^(?:Pt:|Chart entry\s*—)\s*([A-Za-z]+)\s+([A-Za-z]+)\s*[\(\[]([MF])[\)\]],?\s*DOB[:=]\s*(\d{4}-\d{2}-\d{2})\s*[;|]\s*([A-Za-z0-9 ]+?)[:\s]+(\d+(?:\.\d+)?)\s*(.+?)\.?$",
        note,
    )
    if m_csv:
        family, given, sex, dob, label, v_s, u_raw = m_csv.groups()
        gender = "female" if sex == "F" else "male"
        val_num = float(v_s) if "." in v_s else int(v_s)
    elif m_tri:
        given, family, sex, dob, label, v_s, u_raw = m_tri.groups()
        gender = "female" if sex == "F" else "male"
        val_num = float(v_s) if "." in v_s else int(v_s)
    else:
        # Unable to reliably parse free-form clinical narrative prose with simple regex
        return json.dumps({"patient": {}, "observation": {}})

    info = LOINC_MAP.get(label.strip().lower())
    if info is None or val_num is None:
        return json.dumps({"patient": {}, "observation": {}})
    loinc, display, _, _ = info
    ucum, unit_disp = _map_unit(loinc, u_raw)

    out = {
        "patient": {
            "resourceType": "Patient",
            "id": "pat-code",
            "name": [{"family": family.strip(), "given": [given.strip()]}],
            "gender": gender,
            "birthDate": dob,
        },
        "observation": {
            "resourceType": "Observation",
            "id": "obs-pat-code",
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
            "code": {"coding": [{"system": "http://loinc.org", "code": loinc, "display": display}]},
            "subject": {"reference": "Patient/pat-code"},
            "effectiveDateTime": recorded_at,
            "valueQuantity": {
                "value": val_num,
                "unit": unit_disp,
                "system": "http://unitsofmeasure.org",
                "code": ucum,
            },
        },
    }
    return json.dumps(out, ensure_ascii=False, sort_keys=True)
