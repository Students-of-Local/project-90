from __future__ import annotations

import argparse
import json
import re
import sys
from fractions import Fraction


class Bad(Exception):
    pass


def num(d, key):
    if key not in d:
        raise Bad("missing key '%s'" % key)
    v = d[key]
    if isinstance(v, bool) or v is None:
        raise Bad("'%s' must be a number" % key)
    try:
        f = Fraction(str(v).strip())
    except (ValueError, ZeroDivisionError):
        raise Bad("'%s' must be a number" % key)
    return f


def _loads(t):
    try:
        return json.loads(t)
    except Exception:
        pass
    # tolerate plus signs in numbers: "sphere": +1.5
    t2 = re.sub(r'(:\s*)\+(\d)', r'\1\2', t)
    try:
        return json.loads(t2)
    except Exception:
        return None


def parse(text):
    t = text.strip()
    if not t:
        raise Bad("the reply is empty")
    obj = _loads(t)
    if not isinstance(obj, dict):
        i = t.find("{")
        j = t.rfind("}")
        if i >= 0 and j > i:
            obj = _loads(t[i:j + 1])
    if not isinstance(obj, dict):
        raise Bad("reply must be one JSON object")
    return obj


def rnd(x):
    # nearest 0.25, halves away from zero
    y = abs(x) * 4
    n = int(y + Fraction(1, 2))
    r = Fraction(n, 4)
    return -r if x < 0 else r


def fl(x):
    return float(x)


def compute(d):
    eye = d.get("eye")
    if isinstance(eye, str):
        eye = eye.strip().upper()
    if eye not in ("OD", "OS"):
        raise Bad("eye must be exactly OD or OS")
    s = num(d, "sphere")
    c = num(d, "cylinder")
    a = num(d, "axis")
    v = num(d, "vertex_mm")
    if a.denominator != 1 or a < 1 or a > 180:
        raise Bad("axis must be a whole number from 1 to 180")
    a = int(a)
    if v <= 0 or v > 30:
        raise Bad("vertex_mm must be the back vertex distance in mm (usually 10 to 16), not the PD or chart distance")
    if abs(s) > 40 or abs(c) > 20:
        raise Bad("sphere or cylinder out of range")
    if c > 0:
        ms = s + c
        mc = -c
        ma = a + 90 if a <= 90 else a - 90
    else:
        ms, mc, ma = s, c, a
    se = ms + mc / 2
    f1 = ms
    f2 = ms + mc
    four = Fraction(4)
    if abs(f1) < four and abs(f2) < four:
        comp = "not_needed"
        cs, cc = ms, mc
    else:
        comp = "applied"
        m = v / 1000
        r1 = rnd(f1 / (1 - m * f1))
        r2 = rnd(f2 / (1 - m * f2))
        cs = r1
        cc = r2 - r1
    return {
        "eye": eye,
        "minus_sphere": fl(ms),
        "minus_cylinder": fl(mc),
        "minus_axis": ma,
        "spherical_equivalent": fl(se),
        "compensation": comp,
        "contact_sphere": fl(cs),
        "contact_cylinder": fl(cc),
        "contact_axis": ma,
    }


def main():
    try:
        p = argparse.ArgumentParser()
        p.add_argument("--input", required=True)
        args = p.parse_args()
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
        lines = [ln for ln in text.strip().splitlines() if not ln.strip().startswith("```")]
        d = parse("\n".join(lines))
        out = compute(d)
        print(json.dumps(out))
        return 0
    except Bad as e:
        print("FIX: %s. Reply with only {\"eye\",\"sphere\",\"cylinder\",\"axis\",\"vertex_mm\"} copied from the final subjective line of the asked eye." % e)
        return 1
    except SystemExit:
        print("FIX: could not read the reply file.")
        return 1
    except Exception:
        print("FIX: reply could not be processed; reply with one JSON object with eye, sphere, cylinder, axis, vertex_mm.")
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; reply with one JSON object with eye, sphere, cylinder, axis, vertex_mm.")
        code = 1
    sys.exit(1 if code else 0)
