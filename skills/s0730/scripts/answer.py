"""Answer key for s0730: verify key numbers and time codes per clip."""
from __future__ import annotations

import re

KEY_RE = re.compile(r"[A-Z]{2} [0-9]{2} [0-9]{4} [0-9]{4}[+][0-9]{2}")
TC_RE = re.compile(r"([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2})")


def _frames(tc: str, fps: int):
    m = TC_RE.fullmatch(tc.strip())
    if not m:
        return None
    h, mi, s, f = (int(g) for g in m.groups())
    if h > 23 or mi > 59 or s > 59 or f >= fps:
        return None
    return ((h * 60 + mi) * 60 + s) * fps + f


def _key_status(cut: str, lab: str) -> str:
    if KEY_RE.fullmatch(cut) is None or int(cut[-2:]) > 15:
        return "malformed"
    if cut != lab:
        return "mismatch"
    return "match"


def _tc_status(clip: dict, fps: int) -> str:
    a = _frames(clip["tc_in"], fps)
    b = _frames(clip["tc_out"], fps)
    d = _frames(clip["tc_duration"], fps)
    if a is None or b is None or d is None:
        return "invalid_code"
    if b <= a:
        return "out_before_in"
    if b - a != d:
        return "duration_error"
    return "ok"


def answer(facts: dict) -> dict:
    fps = int(facts["frame_rate"])
    out = []
    for clip in facts["clips"]:
        out.append({
            "clip_name": clip["clip_name"],
            "key_number_status": _key_status(clip["key_number_cut"], clip["key_number_lab"]),
            "timecode_status": _tc_status(clip, fps),
        })
    return {"clips": out}
