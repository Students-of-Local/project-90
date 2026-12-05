"""Answer key for s0730: verify key numbers and time codes on a reel check sheet."""
import re

FPF = {"35mm": 16, "16mm": 40}
KEY_RE = re.compile(r"^([A-Z]{2} [0-9]{2}) ([0-9]{4})\+([0-9]{2})$")
TC_RE = re.compile(r"^([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2})$")


def _key(s):
    m = KEY_RE.match(str(s).strip())
    if not m:
        return None
    return m.group(1), int(m.group(2)), int(m.group(3))


def _tc(s, fps):
    m = TC_RE.match(str(s).strip())
    if not m:
        return None
    h, mi, se, fr = [int(x) for x in m.groups()]
    if h >= 24 or mi >= 60 or se >= 60 or fr >= fps:
        return None
    return ((h * 60 + mi) * 60 + se) * fps + fr


def _key_check(log, mat, fpf):
    a = _key(log)
    b = _key(mat)
    if a is None or b is None or a[2] >= fpf or b[2] >= fpf:
        return "bad_frame_count", 0
    if a == b:
        return "match", 0
    if a[0] != b[0]:
        return "prefix_differs", 0
    return "count_differs", (b[1] * fpf + b[2]) - (a[1] * fpf + a[2])


def _tc_check(tc_in, tc_out, logged, fps):
    a = _tc(tc_in, fps)
    b = _tc(tc_out, fps)
    if a is None or b is None:
        return "invalid_code", 0
    if b <= a:
        return "out_before_in", 0
    d = b - a
    if d == logged:
        return "ok", d
    return "duration_mismatch", d


def answer(facts):
    fpf = FPF[facts["film_format"]]
    fps = int(facts["frame_rate"])
    out_items = []
    fixes = 0
    for it in facts["items"]:
        ks, off = _key_check(it["key_log"], it["key_mat"], fpf)
        ts, dur = _tc_check(it["tc_in"], it["tc_out"], it["logged_frames"], fps)
        verdict = "pass" if (ks == "match" and ts == "ok") else "fix"
        if verdict == "fix":
            fixes += 1
        out_items.append({
            "clip": it["clip"],
            "key_status": ks,
            "key_offset_frames": off,
            "tc_status": ts,
            "duration_frames": dur,
            "verdict": verdict,
        })
    return {
        "reel": facts["reel"],
        "items": out_items,
        "items_to_fix": fixes,
        "release": "release" if fixes == 0 else "hold",
    }
