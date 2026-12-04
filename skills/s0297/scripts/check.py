#!/usr/bin/env python3
"""Two-layer checker for s0297 (web site user notices)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NOTICE_TYPES = ("problem", "resolution", "change")
AUDIENCES = ("all_visitors", "account_holders", "staff")
CHANNELS = ("banner", "email", "banner_and_email")
LEADS = (0, 3, 7)
ITEM_KEYS = {"ticket_id", "system", "notice_type", "audience", "channel", "lead_days"}


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _parse(output: str):
    s = output.strip()
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        lines = s.splitlines()
        if len(lines) >= 3:
            s = chr(10).join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data, err = _parse(output)
    if err:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with one JSON object only, no extra text."]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys site and notices."]
    fixes: list[str] = []
    if set(data.keys()) != {"site", "notices"}:
        fixes.append("FIX: Top-level keys must be exactly site and notices.")
    text = _text(case_input)
    site = data.get("site")
    if not isinstance(site, str) or not site:
        fixes.append("FIX: site must be the site name copied from the log header, as text.")
    elif site not in text:
        fixes.append("FIX: site '" + site + "' is not written like that in the log. Copy it character for character.")
    notices = data.get("notices")
    if not isinstance(notices, list) or not notices:
        fixes.append("FIX: notices must be a non-empty list with one item per log line.")
        return fixes
    seen = set()
    for i, n in enumerate(notices):
        tag = "notices[" + str(i) + "]"
        if not isinstance(n, dict):
            fixes.append("FIX: " + tag + " must be an object.")
            continue
        if set(n.keys()) != ITEM_KEYS:
            fixes.append("FIX: " + tag + " keys must be exactly ticket_id, system, notice_type, audience, channel, lead_days.")
            continue
        for key in ("ticket_id", "system"):
            v = n[key]
            if not isinstance(v, str) or not v:
                fixes.append("FIX: " + tag + "." + key + " must be text copied from the log.")
            elif v not in text:
                fixes.append("FIX: " + tag + "." + key + " '" + v + "' is not in the log. Copy it exactly, with capitalization.")
        if isinstance(n["ticket_id"], str):
            if n["ticket_id"] in seen:
                fixes.append("FIX: " + tag + " repeats ticket_id " + n["ticket_id"] + ". One item per log line.")
            seen.add(n["ticket_id"])
        for key, allowed in (("notice_type", NOTICE_TYPES), ("audience", AUDIENCES), ("channel", CHANNELS)):
            v = n[key]
            if not isinstance(v, str) or v not in allowed:
                fixes.append("FIX: " + tag + "." + key + " must be one of " + ", ".join(allowed) + ".")
        lead = n["lead_days"]
        if not _is_int(lead) or int(lead) not in LEADS:
            fixes.append("FIX: " + tag + ".lead_days must be the number 0, 3 or 7 (not text).")
            continue
        lead = int(lead)
        nt = n["notice_type"]
        if nt in ("problem", "resolution") and lead != 0:
            fixes.append("FIX: " + tag + " is a " + nt + " notice, so lead_days must be 0.")
        if nt == "change" and lead == 0:
            fixes.append("FIX: " + tag + " is a change notice, so lead_days must be 3 (release) or 7 (maintenance).")
        if n["audience"] == "staff" and n["channel"] != "email":
            fixes.append("FIX: " + tag + " audience is staff, so channel must be email.")
        if n["audience"] in ("all_visitors", "account_holders") and n["channel"] == "email":
            fixes.append("FIX: " + tag + " channel email is only for staff audience.")
    return fixes


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: " + path + " expected " + json.dumps(exp) + ".")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: " + path + " must be a list of " + str(len(exp)) + " items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, path + "[" + str(i) + "]", out)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            out.append("FAIL: " + path + " must have exactly keys " + ", ".join(sorted(exp.keys())) + ".")
            return
        for k in exp:
            _diff(exp[k], got[k], path + "." + k, out)
    else:
        if got != exp:
            out.append("FAIL: " + path + " differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    data, _ = _parse(output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    diffs: list[str] = []
    _diff(expected, data, "answer", diffs)
    return diffs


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
