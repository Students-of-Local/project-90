from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

DIRS = ("eso", "exo", "none")


class Bad(Exception):
    pass


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = f.read()
    except Exception:
        raise Bad("could not read the reply; answer with one JSON object")
    text = raw.strip()
    if not text:
        raise Bad("the reply is empty; answer with one JSON object with the fact keys")
    text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
    text = re.sub(r"\s*```$", "", text).strip()
    try:
        data = json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise Bad("the reply is not valid JSON; answer with one JSON object only")
        try:
            data = json.loads(text[a:b + 1])
        except Exception:
            raise Bad("the reply is not valid JSON; answer with one JSON object only")
    if not isinstance(data, dict):
        raise Bad("the reply must be a JSON object")
    return data


def need(d, key):
    if key not in d:
        raise Bad("missing key '%s'; add it to the reply" % key)
    return d[key]


def num(d, key):
    v = need(d, key)
    if isinstance(v, bool):
        raise Bad("'%s' must be a number" % key)
    if isinstance(v, str):
        s = v.strip().replace(",", "")
        try:
            Decimal(s)
        except Exception:
            raise Bad("'%s' must be a number only" % key)
        v = s
    elif not isinstance(v, (int, float)):
        raise Bad("'%s' must be a number" % key)
    try:
        x = Decimal(str(v))
    except Exception:
        raise Bad("'%s' must be a number" % key)
    if not x.is_finite():
        raise Bad("'%s' must be a finite number" % key)
    return x


def whole(d, key):
    x = num(d, key)
    if x < 0:
        raise Bad("'%s' must not be negative" % key)
    return int(x.to_integral_value(rounding=ROUND_HALF_UP))


def enum(d, key, allowed):
    v = need(d, key)
    if not isinstance(v, str) or v not in allowed:
        raise Bad("'%s' must be one of %s" % (key, ", ".join(allowed)))
    return v


def compute(d):
    ref = need(d, "patient_ref")
    if not isinstance(ref, str) or not ref.strip():
        raise Bad("'patient_ref' must be the chart reference text, e.g. Chart OR-20417")
    onset = enum(d, "onset", ("long_standing", "recent"))
    control = enum(d, "control", ("manifest", "latent"))
    ddir = enum(d, "distance_direction", DIRS)
    ndir = enum(d, "near_direction", DIRS)
    dpd = whole(d, "distance_pd")
    npd = whole(d, "near_pd")
    if npd == 33:
        raise Bad("near_pd is 33, which is the test distance (33 cm), not a size. "
                  "Use the number written right before 'PD' or 'prism dioptres' "
                  "in the near cover test sentence (e.g. 'At 33 cm it measured 3 PD' gives near_pd 3)")
    npc_cm = num(d, "npc_cm")
    stereo_v = num(d, "stereo_arcsec")
    vr = int((num(d, "va_right_logmar") * 100).to_integral_value(rounding=ROUND_HALF_UP))
    vl = int((num(d, "va_left_logmar") * 100).to_integral_value(rounding=ROUND_HALF_UP))

    # acuity
    if abs(vr - vl) >= 20:
        acuity = "interocular_difference"
    elif vr <= 10 and vl <= 10:
        acuity = "normal"
    else:
        acuity = "reduced_both"

    D = 0 if ddir == "none" else dpd
    N = 0 if ndir == "none" else npd
    biggest = max(D, N)

    if biggest <= 4:
        alignment = "aligned"
        pattern = "none"
    else:
        if N > D:
            dom = ndir
        else:
            dom = ddir
        if dom == "none":
            dom = ndir if ndir != "none" else ddir
        if control == "manifest":
            alignment = "esotropia" if dom == "eso" else "exotropia"
        else:
            alignment = "esophoria" if dom == "eso" else "exophoria"
        d_ = D if ddir == dom else 0
        n_ = N if ndir == dom else 0
        pattern = "none"
        if dom == "exo":
            if n_ - d_ >= 10:
                pattern = "convergence_insufficiency_type"
            elif d_ - n_ >= 10:
                pattern = "divergence_excess_type"
        else:
            if n_ - d_ >= 10:
                pattern = "convergence_excess_type"
            elif d_ - n_ >= 10:
                pattern = "divergence_insufficiency_type"

    if npc_cm <= 10:
        npc = "normal"
    elif npc_cm <= 15:
        npc = "borderline"
    else:
        npc = "remote"

    if stereo_v <= 60:
        stereo = "normal"
    elif stereo_v <= 200:
        stereo = "reduced"
    else:
        stereo = "poor"

    if onset == "recent" and alignment in ("esotropia", "exotropia"):
        plan = "urgent_referral"
    elif (acuity == "normal" and alignment == "aligned"
          and npc == "normal" and stereo == "normal"):
        plan = "routine_recall"
    else:
        plan = "treatment_review"

    return {
        "patient_ref": ref,
        "acuity": acuity,
        "alignment": alignment,
        "pattern": pattern,
        "npc": npc,
        "stereo": stereo,
        "plan": plan,
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        out = compute(load(args.input))
        sys.stdout.write(json.dumps(out) + "\n")
        return 0
    except Bad as e:
        print("FIX: %s" % e)
        return 1
    except SystemExit:
        print("FIX: run with --input <file> holding the JSON reply")
        return 1
    except Exception:
        print("FIX: the reply could not be processed; answer with one JSON object with all fact keys")
        return 1


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; answer with one JSON object with all fact keys")
        code = 1
    sys.exit(1 if code else 0)
