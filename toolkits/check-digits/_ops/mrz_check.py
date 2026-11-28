"""Pure-code deterministic solver for icao9303-mrz-check (ICAO Doc 9303 Part 3/4/5)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["format", "mrz_lines"]
_WEIGHTS = (7, 3, 1)


def _val(ch: str) -> int:
    if ch == "<":
        return 0
    if "0" <= ch <= "9":
        return ord(ch) - ord("0")
    return ord(ch) - ord("A") + 10


def _cd(s: str) -> str:
    return str(sum(_val(c) * _WEIGHTS[i % 3] for i, c in enumerate(s)) % 10)


def _fix_alpha(s: str) -> str:
    return s.upper().replace("0", "O").replace("1", "I")


def _fix_num(s: str) -> str:
    return s.upper().replace("O", "0").replace("I", "1").replace("L", "1")


def _parse_name(field: str) -> tuple[str, str]:
    clean = _fix_alpha(field)
    parts = clean.split("<<", 1)
    surname = parts[0].replace("<", " ").strip()
    given = parts[1].replace("<", " ").strip() if len(parts) > 1 else ""
    given = " ".join(given.split())
    return surname, given


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    fmt = str(case_input["format"]).strip().upper()
    lines = [str(l).strip().upper() for l in case_input["mrz_lines"]]

    if fmt == "TD3":
        l1, l2 = lines[0], lines[1]
        issuing = _fix_alpha(l1[2:5]).replace("<", "")
        surname, given = _parse_name(l1[5:44])
        doc9 = l2[0:9]
        doc_cd = _fix_num(l2[9])
        nat = _fix_alpha(l2[10:13]).replace("<", "")
        dob = _fix_num(l2[13:19])
        dob_cd = _fix_num(l2[19])
        sex = l2[20]
        exp = _fix_num(l2[21:27])
        exp_cd = _fix_num(l2[27])
        opt14 = l2[28:42]
        opt_cd = _fix_num(l2[42]) if l2[42] != "<" else "<"
        comp_cd = _fix_num(l2[43])

        opt_ok = (opt_cd in {"0", "<"}) if set(opt14) <= {"<"} else (_cd(opt14) == opt_cd)
        comp_src = doc9 + doc_cd + dob + dob_cd + exp + exp_cd + opt14 + (opt_cd if opt_cd != "<" else "<")
        checks = {
            "document_number": _cd(doc9) == doc_cd,
            "birth_date": _cd(dob) == dob_cd,
            "expiry_date": _cd(exp) == exp_cd,
            "optional_data": opt_ok,
            "composite": _cd(comp_src) == comp_cd,
        }
        res = {
            "format": "TD3",
            "issuing_state": issuing,
            "surname": surname,
            "given_names": given,
            "document_number": doc9.rstrip("<"),
            "nationality": nat,
            "birth_date": dob,
            "sex": sex,
            "expiry_date": exp,
            "checks": checks,
            "all_valid": all(checks.values()),
        }
    else:
        l1, l2, l3 = lines[0], lines[1], lines[2]
        issuing = _fix_alpha(l1[2:5]).replace("<", "")
        doc9 = l1[5:14]
        doc_cd = _fix_num(l1[14])
        opt1 = l1[15:30]
        dob = _fix_num(l2[0:6])
        dob_cd = _fix_num(l2[6])
        sex = l2[7]
        exp = _fix_num(l2[8:14])
        exp_cd = _fix_num(l2[14])
        nat = _fix_alpha(l2[15:18]).replace("<", "")
        opt2 = l2[18:29]
        comp_cd = _fix_num(l2[29])
        surname, given = _parse_name(l3[0:30])

        comp_src = doc9 + doc_cd + opt1 + dob + dob_cd + exp + exp_cd + opt2
        checks = {
            "document_number": _cd(doc9) == doc_cd,
            "birth_date": _cd(dob) == dob_cd,
            "expiry_date": _cd(exp) == exp_cd,
            "composite": _cd(comp_src) == comp_cd,
        }
        res = {
            "format": "TD1",
            "issuing_state": issuing,
            "surname": surname,
            "given_names": given,
            "document_number": doc9.rstrip("<"),
            "nationality": nat,
            "birth_date": dob,
            "sex": sex,
            "expiry_date": exp,
            "checks": checks,
            "all_valid": all(checks.values()),
        }
    return json.dumps(res, ensure_ascii=False, sort_keys=True)
