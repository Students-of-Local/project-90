"""Reference answer for s0723: console regulation of brightness, contrast and chroma."""
from __future__ import annotations

from fractions import Fraction
from math import floor

BLACK_TARGETS = {"ntsc_525": Fraction(15, 2), "pal_625": Fraction(0), "hd_1080": Fraction(0)}
WHITE_TARGET = Fraction(100)
CHROMA_TARGET = Fraction(100)


def _f(x):
    return Fraction(str(x))


def _decide(err, tol, step):
    """Return (action, clicks, signed_clicks)."""
    if abs(err) <= tol:
        return "hold", 0, 0
    n = floor(abs(err) / step + Fraction(1, 2))
    n = max(1, n)
    if err > 0:
        return "raise", n, n
    return "lower", n, -n


def answer(facts):
    latest = max(facts["readings"], key=lambda r: r["time"])
    black = _f(latest["black_ire"])
    white = _f(latest["white_ire"])
    chroma = _f(latest["chroma_pct"])
    tol = _f(facts["tolerance_ire"])
    ctol = _f(facts["chroma_tolerance_pct"])
    bstep = _f(facts["brightness_step_ire"])
    cstep = _f(facts["contrast_step_ire"])
    hstep = _f(facts["chroma_step_pct"])

    target = BLACK_TARGETS[facts["standard"]]
    b_act, b_n, b_signed = _decide(target - black, tol, bstep)
    white_after = white + b_signed * bstep
    c_act, c_n, c_signed = _decide(WHITE_TARGET - white_after, tol, cstep)
    h_act, h_n, h_signed = _decide(CHROMA_TARGET - chroma, ctol, hstep)

    all_hold = b_act == c_act == h_act == "hold"
    return {
        "channel": facts["channel"],
        "black_target_ire": float(target),
        "brightness": {"action": b_act, "clicks": b_n, "new_setting": int(facts["brightness_setting"]) + b_signed},
        "contrast": {"action": c_act, "clicks": c_n, "new_setting": int(facts["contrast_setting"]) + c_signed},
        "chroma": {"action": h_act, "clicks": h_n, "new_setting": int(facts["chroma_setting"]) + h_signed},
        "status": "in_spec" if all_hold else "adjusted",
    }
