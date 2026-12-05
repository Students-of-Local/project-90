#!/usr/bin/env python3
"""Two-layer checker for s0880 (inmate identification and charges record).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): structure check plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

LEVELS = ["felony", "misdemeanor", "infraction"]
STATUSES = ["pending", "convicted", "dismissed"]
TOPS = LEVELS + ["none"]
RANK = {"infraction": 1, "misdemeanor": 2, "felony": 3}
KEYS = ["inmate_name", "inmate_id", "birth_date", "booking_date", "charges",
        "active_charge_count", "most_serious_active_level"]
CKEYS = ["statute", "description", "level", "status"]


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Write one JSON object."
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Remove any text or fences around it."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        return False
    try:
        datetime.date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
    except ValueError:
        return False
    return True


def _structure(obj: Any) -> list[str]:
    fx: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys " + ", ".join(KEYS) + "."]
    for k in KEYS:
        if k not in obj:
            fx.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in KEYS:
            fx.append("FIX: Remove unknown key '%s'." % k)
    for k in ("inmate_name", "inmate_id"):
        if k in obj and not isinstance(obj[k], str):
            fx.append("FIX: '%s' must be a string." % k)
    for k in ("birth_date", "booking_date"):
        if k in obj and not _valid_date(obj[k]):
            fx.append("FIX: '%s' must be a real date written YYYY-MM-DD (the sheet writes MM/DD/YYYY, month first)." % k)
    if "active_charge_count" in obj and not _is_int(obj["active_charge_count"]):
        fx.append("FIX: 'active_charge_count' must be a whole number, not text.")
    if "most_serious_active_level" in obj:
        v = obj["most_serious_active_level"]
        if not isinstance(v, str) or v not in TOPS:
            fx.append("FIX: 'most_serious_active_level' must be one of felony, misdemeanor, infraction, none.")
    if "charges" in obj:
        ch = obj["charges"]
        if not isinstance(ch, list):
            fx.append("FIX: 'charges' must be a list.")
        else:
            for i, c in enumerate(ch):
                if not isinstance(c, dict):
                    fx.append("FIX: charges[%d] must be an object." % i)
                    continue
                for k in CKEYS:
                    if k not in c:
                        fx.append("FIX: charges[%d] is missing '%s'." % (i, k))
                for k in c:
                    if k not in CKEYS:
                        fx.append("FIX: charges[%d] has unknown key '%s'." % (i, k))
                for k in ("statute", "description"):
                    if k in c and not isinstance(c[k], str):
                        fx.append("FIX: charges[%d].%s must be a string." % (i, k))
                if "level" in c and (not isinstance(c["level"], str) or c["level"] not in LEVELS):
                    fx.append("FIX: charges[%d].level must be felony, misdemeanor or infraction." % i)
                if "status" in c and (not isinstance(c["status"], str) or c["status"] not in STATUSES):
                    fx.append("FIX: charges[%d].status must be pending, convicted or dismissed." % i)
    return fx


def _norm(s: str) -> str:
    return " ".join(s.split())


def _date_in_text(iso: str, text: str) -> bool:
    y, m, d = int(iso[0:4]), int(iso[5:7]), int(iso[8:10])
    forms = ["%02d/%02d/%04d" % (m, d, y), "%d/%d/%04d" % (m, d, y), iso]
    return any(f in text for f in forms)


def _consistency(obj: dict, text: str) -> list[str]:
    fx: list[str] = []
    if isinstance(obj.get("inmate_name"), str) and _norm(obj["inmate_name"]) not in text:
        fx.append("FIX: inmate_name '%s' is not written that way in the input. Copy it exactly from the Name field." % obj["inmate_name"])
    if isinstance(obj.get("inmate_id"), str) and _norm(obj["inmate_id"]) not in text:
        fx.append("FIX: inmate_id '%s' is not in the input. Copy the booking number exactly." % obj["inmate_id"])
    for k, label in (("birth_date", "date of birth"), ("booking_date", "booking date")):
        v = obj.get(k)
        if _valid_date(v) and not _date_in_text(v, text):
            fx.append("FIX: %s %s does not match any date in the input. The input is MM/DD/YYYY (month first); check the %s." % (k, v, label))
    ch = obj.get("charges")
    if isinstance(ch, list):
        for i, c in enumerate(ch):
            if not isinstance(c, dict):
                continue
            for k in ("statute", "description"):
                if isinstance(c.get(k), str) and _norm(c[k]) not in text:
                    fx.append("FIX: charges[%d].%s '%s' is not in the input. Copy it exactly." % (i, k, c[k]))
        good = [c for c in ch if isinstance(c, dict) and c.get("status") in STATUSES and c.get("level") in LEVELS]
        if len(good) == len(ch):
            act = [c for c in good if c["status"] != "dismissed"]
            n = obj.get("active_charge_count")
            if _is_int(n) and int(n) != len(act):
                fx.append("FIX: active_charge_count is %s but %d charge(s) are pending or convicted. Dismissed charges are not counted." % (n, len(act)))
            top = max((c["level"] for c in act), key=lambda lv: RANK[lv]) if act else "none"
            if obj.get("most_serious_active_level") in TOPS and obj["most_serious_active_level"] != top:
                fx.append("FIX: most_serious_active_level should be '%s' for the active charges (felony > misdemeanor > infraction; none if no active charge)." % top)
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = _norm(case_input if isinstance(case_input, str) else json.dumps(case_input))
    return _consistency(obj, text)


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s must be an object." % path)
            return
        for k in exp:
            if k not in got:
                out.append("FAIL: %s.%s is missing." % (path, k))
            else:
                _diff(exp[k], got[k], path + "." + k, out)
        for k in got:
            if k not in exp:
                out.append("FAIL: %s.%s is not allowed." % (path, k))
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: %s must be a list." % path)
            return
        if len(exp) != len(got):
            out.append("FAIL: %s has %d items, expected %d." % (path, len(got), len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _diff(e, g, "%s[%d]" % (path, i), out)
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s differs from expected." % path)
    elif exp is None:
        if got is not None:
            out.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    errors = _structure(obj)
    diffs: list[str] = []
    _diff(expected, obj, "answer", diffs)
    if not errors and not diffs:
        return []
    errors = errors + diffs
    if not _structure(obj):
        text = _norm(case["input"] if isinstance(case.get("input"), str) else json.dumps(case.get("input")))
        errors = errors + _consistency(obj, text)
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
