"""Reference answer for s0730: verify key numbers and time codes."""
from __future__ import annotations

import re

FPF = {"35mm": 16, "16mm": 40}
TC_RE = re.compile(r"^\s*(\d{1,2}):(\d{2}):(\d{2}):(\d{2})\s*$")
KEY_RE = re.compile(r"^\s*([A-Z]{2} \d{2}) (\d{4})\+(\d{2})\s*$")


def _tc(s, fps):
    m = TC_RE.match(s)
    if not m:
        return None
    h, mi, se, fr = (int(x) for x in m.groups())
    if h >= 24 or mi >= 60 or se >= 60 or fr >= fps:
        return None
    return ((h * 60 + mi) * 60 + se) * fps + fr


def _key(s, fpf):
    m = KEY_RE.match(s)
    if not m:
        return None, None
    prefix, feet, fr = m.group(1), int(m.group(2)), int(m.group(3))
    if fr >= fpf:
        return prefix, None
    return prefix, feet * fpf + fr


def answer(facts):
    fpf = FPF[facts["gauge"]]
    fps = int(facts["fps"])
    out = []
    flagged = 0
    for c in facts["clips"]:
        a = _tc(c["tc_in"], fps)
        b = _tc(c["tc_out"], fps)
        tcf = -1
        if a is not None and b is not None and b > a:
            tcf = b - a
        p1, k1 = _key(c["key_in"], fpf)
        p2, k2 = _key(c["key_out"], fpf)
        kf = -1
        if k1 is not None and k2 is not None and k2 > k1:
            kf = k2 - k1
        if tcf < 0:
            status = "invalid_timecode"
        elif kf < 0:
            status = "invalid_key_number"
        elif p1 != p2:
            status = "key_prefix_mismatch"
        elif tcf != kf:
            status = "length_mismatch"
        else:
            status = "ok"
        if status != "ok":
            flagged += 1
        out.append({"clip": c["clip"], "tc_frames": tcf, "key_frames": kf, "status": status})
    return {"frames_per_foot": fpf, "clips": out, "flagged_count": flagged}
