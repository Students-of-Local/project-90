"""Answer key for s0730: verify key numbers and time codes per clip."""
from __future__ import annotations

import re

_TC = re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2})")


def _frames(tc, fps):
    m = _TC.fullmatch(str(tc).strip())
    if not m:
        return None
    h, mi, s, f = (int(g) for g in m.groups())
    if mi >= 60 or s >= 60 or f >= fps:
        return None
    return ((h * 60 + mi) * 60 + s) * fps + f


def _key(s):
    return "".join(str(s).split())


def _verdict(k, t):
    if k == "match" and t == "match":
        return "verified"
    if k == "mismatch" and t == "match":
        return "fix_key_number"
    if k == "match":
        return "fix_timecode"
    return "fix_both"


def answer(facts):
    fps = int(facts["frame_rate"])
    out = []
    verified = 0
    for c in facts["clips"]:
        k = "match" if _key(c["log_key_number"]) == _key(c["material_key_number"]) else "mismatch"
        fin = _frames(c["material_tc_in"], fps)
        fout = _frames(c["material_tc_out"], fps)
        if fin is None or fout is None or fout <= fin:
            t = "invalid"
        elif (c["material_tc_in"].strip() == c["log_tc_in"].strip()
              and c["material_tc_out"].strip() == c["log_tc_out"].strip()):
            t = "match"
        else:
            t = "mismatch"
        v = _verdict(k, t)
        if v == "verified":
            verified += 1
        out.append({"clip_id": c["clip_id"], "key_status": k, "timecode_status": t, "verdict": v})
    return {"reel": facts["reel"], "clips": out, "verified_count": verified}
