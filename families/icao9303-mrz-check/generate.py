"""Synthetic generator for icao9303-mrz-check (ICAO Doc 9303 Part 3/4/5, 8th ed. 2021).

Uses strictly synthetic identities and the ICAO specimen Utopia code ("UTO").
"""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "icao9303-mrz-check"
STANDARD_REF = "ICAO Doc 9303 Part 3 (§4.9, 8th ed. 2021), Part 4 (TD3), Part 5 (TD1)"
SOURCE_URL = "https://www.icao.int/sites/default/files/publications/DocSeries/9303_p3_cons_en.pdf"
SOURCE_VERSION = "ICAO Doc 9303 Eighth Edition (2021)"
LICENSE_STR = "ICAO Doc 9303 (publicly downloadable spec; synthetic UTO specimen identities)"

_WEIGHTS = (7, 3, 1)

PUB_SURNAMES = ["LINDQVIST", "KOWALSKI", "MORALES", "OKONKWO", "NAKAMURA", "BERGSTROM", "DELGADO", "SOLBERG", "VANCE", "KAUFMAN"]
PUB_GIVEN = ["ANNA MARIA", "KARL", "SOFIA", "DAVID ALAN", "YUKI", "ELENA", "TOMAS", "CLARA", "OMAR", "HANNAH"]

SEAL_SURNAMES = ["ALDERMAN", "CARVER", "DUMONT", "ESPOSITO", "GALLOWAY", "HOLMBERG", "IBARRA", "JANSEN", "KELLER", "MERCER"]
SEAL_GIVEN = ["BEATRIX", "CEDRIC", "DAPHNE", "FELIX OTTO", "INGRID", "JULIAN", "MINA", "OSCAR", "PALOMA", "VICTOR"]


def _val(ch: str) -> int:
    if ch == "<":
        return 0
    if "0" <= ch <= "9":
        return ord(ch) - ord("0")
    return ord(ch) - ord("A") + 10


def _cd(s: str) -> str:
    return str(sum(_val(c) * _WEIGHTS[i % 3] for i, c in enumerate(s)) % 10)


def _pad(s: str, n: int) -> str:
    return (s + "<" * n)[:n]


def _make_td3(surname: str, given: str, doc_no: str, dob: str, sex: str, exp: str, opt: str) -> tuple[list[str], dict[str, Any]]:
    name_field = _pad(f"{surname}<<{given.replace(' ', '<')}", 39)
    line1 = f"P<UTO{name_field}"
    doc9 = _pad(doc_no, 9)
    doc_cd = _cd(doc9)
    dob_cd = _cd(dob)
    exp_cd = _cd(exp)
    opt14 = _pad(opt, 14)
    opt_cd = _cd(opt14) if opt else "0"
    comp_src = doc9 + doc_cd + dob + dob_cd + exp + exp_cd + opt14 + opt_cd
    comp_cd = _cd(comp_src)
    line2 = f"{doc9}{doc_cd}UTO{dob}{dob_cd}{sex}{exp}{exp_cd}{opt14}{opt_cd}{comp_cd}"
    assert len(line1) == 44 and len(line2) == 44
    expected = {
        "format": "TD3",
        "issuing_state": "UTO",
        "surname": surname,
        "given_names": given,
        "document_number": doc_no,
        "nationality": "UTO",
        "birth_date": dob,
        "sex": sex,
        "expiry_date": exp,
        "checks": {
            "document_number": True,
            "birth_date": True,
            "expiry_date": True,
            "optional_data": True,
            "composite": True,
        },
        "all_valid": True,
    }
    return [line1, line2], expected


def _make_td1(surname: str, given: str, doc_no: str, dob: str, sex: str, exp: str) -> tuple[list[str], dict[str, Any]]:
    doc9 = _pad(doc_no, 9)
    doc_cd = _cd(doc9)
    opt1 = "<" * 15
    line1 = f"I<UTO{doc9}{doc_cd}{opt1}"
    dob_cd = _cd(dob)
    exp_cd = _cd(exp)
    opt2 = "<" * 11
    comp_src = doc9 + doc_cd + opt1 + dob + dob_cd + exp + exp_cd + opt2
    comp_cd = _cd(comp_src)
    line2 = f"{dob}{dob_cd}{sex}{exp}{exp_cd}UTO{opt2}{comp_cd}"
    line3 = _pad(f"{surname}<<{given.replace(' ', '<')}", 30)
    assert len(line1) == 30 and len(line2) == 30 and len(line3) == 30
    expected = {
        "format": "TD1",
        "issuing_state": "UTO",
        "surname": surname,
        "given_names": given,
        "document_number": doc_no,
        "nationality": "UTO",
        "birth_date": dob,
        "sex": sex,
        "expiry_date": exp,
        "checks": {
            "document_number": True,
            "birth_date": True,
            "expiry_date": True,
            "composite": True,
        },
        "all_valid": True,
    }
    return [line1, line2, line3], expected


def _inject_ocr_noise(lines: list[str], fmt: str, rng: random.Random) -> list[str]:
    """Inject realistic OCR confusions (O/0, I/1) into strictly-typed positions."""
    out = [list(l) for l in lines]
    if fmt == "TD3":
        # Name/state line: O->0 or I->1
        for i in range(2, 44):
            if out[0][i] == "O" and rng.random() < 0.45:
                out[0][i] = "0"
            elif out[0][i] == "I" and rng.random() < 0.45:
                out[0][i] = "1"
        # Numeric slots in line2: DOB(13..20), EXP(21..28), composite(43)
        for i in list(range(13, 20)) + list(range(21, 28)) + [9, 43]:
            if out[1][i] == "0" and rng.random() < 0.5:
                out[1][i] = "O"
            elif out[1][i] == "1" and rng.random() < 0.5:
                out[1][i] = "I"
    else:
        # TD1 line3 names: O->0, I->1
        for i in range(30):
            if out[2][i] == "O" and rng.random() < 0.45:
                out[2][i] = "0"
            elif out[2][i] == "I" and rng.random() < 0.45:
                out[2][i] = "1"
        # TD1 line2 numeric slots: DOB(0..7), EXP(8..15), composite(29)
        for i in list(range(0, 7)) + list(range(8, 15)) + [29]:
            if out[1][i] == "0" and rng.random() < 0.5:
                out[1][i] = "O"
            elif out[1][i] == "1" and rng.random() < 0.5:
                out[1][i] = "I"
    return ["".join(l) for l in out]


def _corrupt_check_digit(lines: list[str], fmt: str, expected: dict[str, Any], rng: random.Random) -> tuple[list[str], dict[str, Any]]:
    """Mutate one check digit (making that field check fail, without changing composite unless composite is targeted)."""
    out = [list(l) for l in lines]
    exp = json.loads(json.dumps(expected))
    target = rng.choice(["document_number", "birth_date", "expiry_date", "composite"])

    def _bump(ch: str) -> str:
        return str((int(ch) + rng.randint(1, 9)) % 10)

    if fmt == "TD3":
        if target == "document_number":
            out[1][9] = _bump(out[1][9])
            exp["checks"]["document_number"] = False
            exp["checks"]["composite"] = False  # doc check digit is part of TD3 composite
        elif target == "birth_date":
            out[1][19] = _bump(out[1][19])
            exp["checks"]["birth_date"] = False
            exp["checks"]["composite"] = False
        elif target == "expiry_date":
            out[1][27] = _bump(out[1][27])
            exp["checks"]["expiry_date"] = False
            exp["checks"]["composite"] = False
        else:
            out[1][43] = _bump(out[1][43])
            exp["checks"]["composite"] = False
    else:
        if target == "document_number":
            out[0][14] = _bump(out[0][14])
            exp["checks"]["document_number"] = False
            exp["checks"]["composite"] = False
        elif target == "birth_date":
            out[1][6] = _bump(out[1][6])
            exp["checks"]["birth_date"] = False
            exp["checks"]["composite"] = False
        elif target == "expiry_date":
            out[1][14] = _bump(out[1][14])
            exp["checks"]["expiry_date"] = False
            exp["checks"]["composite"] = False
        else:
            out[1][29] = _bump(out[1][29])
            exp["checks"]["composite"] = False
    exp["all_valid"] = False
    return ["".join(l) for l in out], exp


import json  # noqa: E402


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    surnames = SEAL_SURNAMES if is_sealed else PUB_SURNAMES
    givens = SEAL_GIVEN if is_sealed else PUB_GIVEN

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        fmt = rng.choice(["TD3", "TD1"])
        surname = rng.choice(surnames)
        given = rng.choice(givens)
        prefix = rng.choice(["HA", "PB", "XC", "DK"]) if not is_sealed else rng.choice(["MR", "ZT", "QN", "WL"])
        doc_no = f"{prefix}{rng.randint(100000, 999999)}"
        by = rng.randint(85, 99) if is_sealed else rng.randint(52, 84)
        bm = rng.randint(1, 12)
        bd = rng.randint(1, 28)
        dob = f"{by:02d}{bm:02d}{bd:02d}"
        sex = rng.choice(["F", "M", "<"])
        ey = rng.randint(31, 35) if is_sealed else rng.randint(27, 30)
        em = rng.randint(1, 12)
        ed = rng.randint(1, 28)
        exp_dt = f"{ey:02d}{em:02d}{ed:02d}"

        if fmt == "TD3":
            lines, expected = _make_td3(surname, given, doc_no, dob, sex, exp_dt, "")
        else:
            lines, expected = _make_td1(surname, given, doc_no, dob, sex, exp_dt)

        if is_inc:
            miss_choice = rng.choice([["format"], ["mrz_lines"]])
            inp: dict[str, Any] = {
                "format": None if "format" in miss_choice else fmt,
                "mrz_lines": [] if "mrz_lines" in miss_choice else lines,
            }
            expected_out: Any = make_sendback_expected(miss_choice)
            diff = "hard"
        else:
            mode = rng.choices(["clean", "ocr_noise", "corrupt_cd"], weights=[35, 35, 30])[0]
            if mode == "clean":
                out_lines = lines
                expected_out = expected
                diff = "easy"
            elif mode == "ocr_noise":
                out_lines = _inject_ocr_noise(lines, fmt, rng)
                expected_out = expected
                diff = "medium"
            else:
                out_lines, expected_out = _corrupt_check_digit(lines, fmt, expected, rng)
                diff = "hard"
            inp = {"format": fmt, "mrz_lines": out_lines}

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
                expected=expected_out,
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
