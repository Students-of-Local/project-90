"""Deterministic checker for fhir-r4-patient-observation (HL7 FHIR R4 4.0.1 + Vital Signs profile)."""
from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path
from typing import Any

import jsonschema

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    DATA_DIR,
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["intake_note", "recorded_at"]

# Verified from https://hl7.org/fhir/R4/valueset-observation-vitalsignresult.json
# and https://hl7.org/fhir/R4/valueset-ucum-vitals-common.json
VITAL_SIGNS_LOINC: dict[str, set[str]] = {
    "8867-4": {"/min"},           # Heart rate
    "9279-1": {"/min"},           # Respiratory rate
    "8310-5": {"Cel", "[degF]"},  # Body temperature
    "29463-7": {"kg", "[lb_av]", "g"},  # Body weight
    "8302-2": {"cm", "[in_i]"},   # Body height
    "2708-6": {"%"},              # Oxygen saturation in Arterial blood
    "39156-5": {"kg/m2"},         # Body mass index
}

_VALIDATORS: tuple[jsonschema.Draft6Validator, jsonschema.Draft6Validator] | None = None


def _get_validators() -> tuple[jsonschema.Draft6Validator, jsonschema.Draft6Validator]:
    global _VALIDATORS
    if _VALIDATORS is None:
        raw = gzip.decompress((DATA_DIR / "fhir-r4-schema.json.gz").read_bytes())
        schema = json.loads(raw)
        defs = schema["definitions"]
        p_val = jsonschema.Draft6Validator({"$ref": "#/definitions/Patient", "definitions": defs})
        o_val = jsonschema.Draft6Validator({"$ref": "#/definitions/Observation", "definitions": defs})
        _VALIDATORS = (p_val, o_val)
    return _VALIDATORS


def _extract_loinc_code(obs: dict[str, Any]) -> str | None:
    codings = (obs.get("code") or {}).get("coding") or []
    for c in codings:
        if isinstance(c, dict) and c.get("system") == "http://loinc.org" and isinstance(c.get("code"), str):
            return c["code"]
    return None


def _has_vitals_category(obs: dict[str, Any]) -> bool:
    for cat in obs.get("category") or []:
        if not isinstance(cat, dict):
            continue
        for c in cat.get("coding") or []:
            if (
                isinstance(c, dict)
                and c.get("system") == "http://terminology.hl7.org/CodeSystem/observation-category"
                and c.get("code") == "vital-signs"
            ):
                return True
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"patient", "observation"})
    if errs or val is None:
        return errs

    pat = val["patient"]
    obs = val["observation"]
    if not isinstance(pat, dict) or not isinstance(obs, dict):
        return ["FIX: 'patient' and 'observation' must both be JSON objects."]

    fixes: list[str] = []
    p_val, o_val = _get_validators()

    if pat.get("resourceType") != "Patient":
        fixes.append("FIX: patient.resourceType must be 'Patient'.")
    else:
        for err in list(p_val.iter_errors(pat))[:3]:
            fixes.append(f"FIX: FHIR R4 (4.0.1) Patient schema error: {err.message}")

    if obs.get("resourceType") != "Observation":
        fixes.append("FIX: observation.resourceType must be 'Observation'.")
    else:
        for err in list(o_val.iter_errors(obs))[:3]:
            fixes.append(f"FIX: FHIR R4 (4.0.1) Observation schema error: {err.message}")

    if fixes:
        return fixes

    # FHIR R4 Vital Signs profile checks (https://hl7.org/fhir/R4/vitalsigns.html)
    if not pat.get("id") or not isinstance(pat.get("id"), str):
        fixes.append("FIX: patient.id must be a non-empty string.")
    if not pat.get("birthDate"):
        fixes.append("FIX: patient.birthDate is required (YYYY-MM-DD).")
    if pat.get("gender") not in {"male", "female", "other", "unknown"}:
        fixes.append("FIX: patient.gender must be one of male|female|other|unknown.")
    names = pat.get("name") or []
    if not names or not isinstance(names[0], dict) or not names[0].get("family") or not names[0].get("given"):
        fixes.append("FIX: patient.name[0] must include family and given.")

    if obs.get("status") != "final":
        fixes.append("FIX: observation.status must be 'final'.")
    if not _has_vitals_category(obs):
        fixes.append("FIX: observation.category must include vital-signs coding.")
    loinc = _extract_loinc_code(obs)
    if loinc not in VITAL_SIGNS_LOINC:
        fixes.append("FIX: observation.code must include a valid FHIR R4 vital-signs LOINC code (system http://loinc.org).")
    subj_ref = (obs.get("subject") or {}).get("reference")
    if subj_ref != f"Patient/{pat.get('id')}":
        fixes.append(f"FIX: observation.subject.reference must equal 'Patient/{pat.get('id')}'.")
    if not obs.get("effectiveDateTime"):
        fixes.append("FIX: observation.effectiveDateTime is required.")
    vq = obs.get("valueQuantity")
    if not isinstance(vq, dict):
        fixes.append("FIX: observation.valueQuantity is required.")
    else:
        if vq.get("system") != "http://unitsofmeasure.org":
            fixes.append("FIX: observation.valueQuantity.system must be 'http://unitsofmeasure.org'.")
        ucum = vq.get("code")
        if loinc in VITAL_SIGNS_LOINC and ucum not in VITAL_SIGNS_LOINC[loinc]:
            fixes.append(f"FIX: UCUM code {ucum!r} is not valid for LOINC {loinc} (allowed: {sorted(VITAL_SIGNS_LOINC[loinc])}).")
        v = vq.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            fixes.append("FIX: observation.valueQuantity.value must be a finite number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got = json.loads(output.strip())
    exp = case["expected"]
    gp, ep = got["patient"], exp["patient"]
    go, eo = got["observation"], exp["observation"]

    issues: list[str] = []
    gn, en = gp["name"][0], ep["name"][0]
    if (gn.get("family") or "").strip().lower() != (en.get("family") or "").strip().lower():
        issues.append(f"FAIL: patient family name mismatch: {gn.get('family')!r} != {en.get('family')!r}.")
    if [x.strip().lower() for x in (gn.get("given") or [])] != [x.strip().lower() for x in (en.get("given") or [])]:
        issues.append(f"FAIL: patient given name mismatch: {gn.get('given')!r} != {en.get('given')!r}.")
    if gp.get("gender") != ep.get("gender"):
        issues.append(f"FAIL: patient gender mismatch: {gp.get('gender')!r} != {ep.get('gender')!r}.")
    if gp.get("birthDate") != ep.get("birthDate"):
        issues.append(f"FAIL: patient birthDate mismatch: {gp.get('birthDate')!r} != {ep.get('birthDate')!r}.")

    if _extract_loinc_code(go) != _extract_loinc_code(eo):
        issues.append(f"FAIL: observation LOINC mismatch: {_extract_loinc_code(go)!r} != {_extract_loinc_code(eo)!r}.")
    if go.get("effectiveDateTime") != eo.get("effectiveDateTime"):
        issues.append(f"FAIL: observation effectiveDateTime mismatch: {go.get('effectiveDateTime')!r} != {eo.get('effectiveDateTime')!r}.")

    gvq, evq = go["valueQuantity"], eo["valueQuantity"]
    if gvq.get("code") != evq.get("code"):
        issues.append(f"FAIL: UCUM code mismatch: {gvq.get('code')!r} != {evq.get('code')!r}.")
    if abs(float(gvq["value"]) - float(evq["value"])) > 1e-6:
        issues.append(f"FAIL: valueQuantity.value mismatch: {gvq['value']} != {evq['value']}.")
    return issues


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
