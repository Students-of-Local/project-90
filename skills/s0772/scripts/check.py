#!/usr/bin/env python3
"""Two-layer checker for s0772 (patient medication profile).

Layer 1 (runtime): sees only the input and the answer; self-consistency and copy checks.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

GRACE_DAYS = 30
TOP_KEYS = ["patient_name", "profile_action", "as_of_date", "allergies", "medications", "active_count", "alert_count"]
ROW_KEYS = ["rx_number", "drug", "drug_class", "last_fill_date", "days_supply", "order_status",
            "on_profile_before", "supply_end_date", "list_status", "allergy_alert", "entry_action"]
ROW_ENUMS = {
    "order_status": ["active_order", "discontinued_by_prescriber"],
    "on_profile_before": ["listed", "not_listed"],
    "list_status": ["active", "inactive"],
    "allergy_alert": ["yes", "no"],
    "entry_action": ["add_entry", "update_entry"],
}
ROW_STRINGS = ["rx_number", "drug", "drug_class", "last_fill_date"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "Output is empty."
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s), None
    except Exception:
        return None, "Output is not a single valid JSON object. Remove extra words."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _date(s: Any):
    if not isinstance(s, str) or not DATE_RE.match(s):
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


def _norm(s: str) -> str:
    return " ".join(s.split())


def _shape(obj: Any) -> list[str]:
    fx: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Answer must be one JSON object."]
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing:
        fx.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fx.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if fx:
        return fx
    for k in ("patient_name", "as_of_date"):
        if not isinstance(obj[k], str):
            fx.append(f"FIX: {k} must be a string.")
    if obj["profile_action"] not in ("create_profile", "update_profile"):
        fx.append("FIX: profile_action must be create_profile or update_profile.")
    if not isinstance(obj["allergies"], list) or not all(isinstance(a, str) for a in obj["allergies"]):
        fx.append("FIX: allergies must be a list of strings.")
    for k in ("active_count", "alert_count"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fx.append(f"FIX: {k} must be a whole number, not text.")
    if not isinstance(obj["medications"], list) or not obj["medications"]:
        fx.append("FIX: medications must be a non-empty list.")
        return fx
    for i, m in enumerate(obj["medications"]):
        tag = f"medications[{i}]"
        if not isinstance(m, dict):
            fx.append(f"FIX: {tag} must be an object.")
            continue
        miss = [k for k in ROW_KEYS if k not in m]
        ext = [k for k in m if k not in ROW_KEYS]
        if miss:
            fx.append(f"FIX: {tag} missing keys: " + ", ".join(miss))
        if ext:
            fx.append(f"FIX: {tag} has unknown keys: " + ", ".join(ext))
        if miss:
            continue
        for k in ROW_STRINGS:
            if not isinstance(m[k], str):
                fx.append(f"FIX: {tag}.{k} must be a string.")
        if not _is_int(m["days_supply"]) or m["days_supply"] < 1:
            fx.append(f"FIX: {tag}.days_supply must be a whole number of 1 or more.")
        for k, allowed in ROW_ENUMS.items():
            if m[k] not in allowed:
                fx.append(f"FIX: {tag}.{k} must be one of " + ", ".join(allowed))
        if _date(m["supply_end_date"]) is None:
            fx.append(f"FIX: {tag}.supply_end_date must be a real date written YYYY-MM-DD.")
    return fx


def _semantic(case_input: Any, obj: dict) -> list[str]:
    fx: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    ntext = _norm(text)

    def copied(label: str, s: str):
        if _norm(s) not in ntext:
            fx.append(f"FIX: {label} '{s}' is not copied exactly from the input.")

    copied("patient_name", obj["patient_name"])
    copied("as_of_date", obj["as_of_date"])
    for a in obj["allergies"]:
        copied("allergy", a)
    as_of = _date(obj["as_of_date"])
    if as_of is None:
        fx.append("FIX: as_of_date must be the run date written YYYY-MM-DD.")
    allergy_set = {a.strip().lower() for a in obj["allergies"]}
    allergy_set.discard("nkda")
    active_n = 0
    alert_n = 0
    for i, m in enumerate(obj["medications"]):
        tag = f"medications[{i}] ({m['rx_number']})"
        for k in ROW_STRINGS:
            copied(f"{tag} {k}", m[k])
        last = _date(m["last_fill_date"])
        if last is None:
            fx.append(f"FIX: {tag} last_fill_date must be YYYY-MM-DD.")
            continue
        end = last + timedelta(days=int(m["days_supply"]))
        if m["supply_end_date"] != end.isoformat():
            fx.append(f"FIX: {tag} supply_end_date should be last_fill_date plus days_supply days = {end.isoformat()}.")
        if as_of is not None:
            active = m["order_status"] == "active_order" and as_of <= end + timedelta(days=GRACE_DAYS)
            want = "active" if active else "inactive"
            if m["list_status"] != want:
                fx.append(f"FIX: {tag} list_status should be {want} (active needs active_order and run date on or before supply_end_date + 30 days).")
            if m["list_status"] == "active":
                active_n += 1
        alert = m["drug_class"].strip().lower() in allergy_set
        if m["allergy_alert"] != ("yes" if alert else "no"):
            fx.append(f"FIX: {tag} allergy_alert should be {'yes' if alert else 'no'} (drug_class must equal an allergy entry).")
        if m["allergy_alert"] == "yes":
            alert_n += 1
        want_act = "update_entry" if m["on_profile_before"] == "listed" else "add_entry"
        if m["entry_action"] != want_act:
            fx.append(f"FIX: {tag} entry_action should be {want_act}.")
    if _is_int(obj["active_count"]) and int(obj["active_count"]) != active_n:
        fx.append(f"FIX: active_count should equal the number of active rows = {active_n}.")
    if _is_int(obj["alert_count"]) and int(obj["alert_count"]) != alert_n:
        fx.append(f"FIX: alert_count should equal the number of rows with allergy_alert yes = {alert_n}.")
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err]
    fx = _shape(obj)
    if fx:
        return fx
    return _semantic(case_input, obj)


def _diff(exp: Any, got: Any, path: str) -> list[str]:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return [f"FAIL: {path} should be an object."]
        out: list[str] = []
        if set(exp) != set(got):
            out.append(f"FAIL: {path} keys differ.")
        for k in exp:
            if k in got:
                out += _diff(exp[k], got[k], f"{path}.{k}")
        return out
    if isinstance(exp, list):
        if not isinstance(got, list):
            return [f"FAIL: {path} should be a list."]
        if len(exp) != len(got):
            return [f"FAIL: {path} has {len(got)} items, expected {len(exp)}."]
        out = []
        for i, (e, g) in enumerate(zip(exp, got)):
            out += _diff(e, g, f"{path}[{i}]")
        return out
    if isinstance(exp, bool):
        return [] if (isinstance(got, bool) and got == exp) else [f"FAIL: {path} wrong."]
    if isinstance(exp, int):
        if _is_int(got) and int(got) == exp:
            return []
        return [f"FAIL: {path} wrong."]
    if isinstance(exp, float):
        if isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - exp) < 1e-6:
            return []
        return [f"FAIL: {path} wrong."]
    if isinstance(exp, str):
        return [] if (isinstance(got, str) and got == exp) else [f"FAIL: {path} wrong."]
    return [] if exp == got else [f"FAIL: {path} wrong."]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    errors += _diff(exp, obj, "answer")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
