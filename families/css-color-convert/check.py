#!/usr/bin/env python3
"""Deterministic checker for css-color-convert (CSS Color Module Level 4, W3C CRD 2026-11-23)."""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["color_text", "target_space"]
HEX_RE = re.compile(r"^#[0-9a-f]{6}$")

# CSS Color Module Level 4 §6.1 Named Colors (subset + full standard 148 table)
CSS4_NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "aliceblue": (240, 248, 255), "antiquewhite": (250, 235, 215), "aqua": (0, 255, 255),
    "aquamarine": (127, 255, 212), "azure": (240, 255, 255), "beige": (245, 245, 220),
    "bisque": (255, 228, 196), "black": (0, 0, 0), "blanchedalmond": (255, 235, 205),
    "blue": (0, 0, 255), "blueviolet": (138, 43, 226), "brown": (165, 42, 42),
    "burlywood": (222, 184, 135), "cadetblue": (95, 158, 160), "chartreuse": (127, 255, 0),
    "chocolate": (210, 105, 30), "coral": (255, 127, 80), "cornflowerblue": (100, 149, 237),
    "cornsilk": (255, 248, 220), "crimson": (220, 20, 60), "cyan": (0, 255, 255),
    "darkblue": (0, 0, 139), "darkcyan": (0, 139, 139), "darkgoldenrod": (184, 134, 11),
    "darkgray": (169, 169, 169), "darkgreen": (0, 100, 0), "darkgrey": (169, 169, 169),
    "darkkhaki": (189, 183, 107), "darkmagenta": (139, 0, 139), "darkolivegreen": (85, 107, 47),
    "darkorange": (255, 140, 0), "darkorchid": (153, 50, 204), "darkred": (139, 0, 0),
    "darksalmon": (233, 150, 122), "darkseagreen": (143, 188, 143), "darkslateblue": (72, 61, 139),
    "darkslategray": (47, 79, 79), "darkslategrey": (47, 79, 79), "darkturquoise": (0, 206, 209),
    "darkviolet": (148, 0, 211), "deeppink": (255, 20, 147), "deepskyblue": (0, 191, 255),
    "dimgray": (105, 105, 105), "dimgrey": (105, 105, 105), "dodgerblue": (30, 144, 255),
    "firebrick": (178, 34, 34), "floralwhite": (255, 250, 240), "forestgreen": (34, 139, 34),
    "fuchsia": (255, 0, 255), "gainsboro": (220, 220, 220), "ghostwhite": (248, 248, 255),
    "gold": (255, 215, 0), "goldenrod": (218, 165, 32), "gray": (128, 128, 128),
    "green": (0, 128, 0), "greenyellow": (173, 255, 47), "grey": (128, 128, 128),
    "honeydew": (240, 255, 240), "hotpink": (255, 105, 180), "indianred": (205, 92, 92),
    "indigo": (75, 0, 130), "ivory": (255, 255, 240), "khaki": (240, 230, 140),
    "lavender": (230, 230, 250), "lavenderblush": (255, 240, 245), "lawngreen": (124, 252, 0),
    "lemonchiffon": (255, 250, 205), "lightblue": (173, 216, 230), "lightcoral": (240, 128, 128),
    "lightcyan": (224, 255, 255), "lightgoldenrodyellow": (250, 250, 210), "lightgray": (211, 211, 211),
    "lightgreen": (144, 238, 144), "lightgrey": (211, 211, 211), "lightpink": (255, 182, 193),
    "lightsalmon": (255, 160, 122), "lightseagreen": (32, 178, 170), "lightskyblue": (135, 206, 250),
    "lightslategray": (119, 136, 153), "lightslategrey": (119, 136, 153), "lightsteelblue": (176, 196, 222),
    "lightyellow": (255, 255, 224), "lime": (0, 255, 0), "limegreen": (50, 205, 50),
    "linen": (250, 240, 230), "magenta": (255, 0, 255), "maroon": (128, 0, 0),
    "mediumaquamarine": (102, 205, 170), "mediumblue": (0, 0, 205), "mediumorchid": (186, 85, 211),
    "mediumpurple": (147, 112, 219), "mediumseagreen": (60, 179, 113), "mediumslateblue": (123, 104, 238),
    "mediumspringgreen": (0, 250, 154), "mediumturquoise": (72, 209, 204), "mediumvioletred": (199, 21, 133),
    "midnightblue": (25, 25, 112), "mintcream": (245, 255, 250), "mistyrose": (255, 228, 225),
    "moccasin": (255, 228, 181), "navajowhite": (255, 222, 173), "navy": (0, 0, 128),
    "oldlace": (253, 245, 230), "olive": (128, 128, 0), "olivedrab": (107, 142, 35),
    "orange": (255, 165, 0), "orangered": (255, 69, 0), "orchid": (218, 112, 214),
    "palegoldenrod": (238, 232, 170), "palegreen": (152, 251, 152), "paleturquoise": (175, 238, 238),
    "palevioletred": (219, 112, 147), "papayawhip": (255, 239, 213), "peachpuff": (255, 218, 185),
    "peru": (205, 133, 63), "pink": (255, 192, 203), "plum": (221, 160, 221),
    "powderblue": (176, 224, 230), "purple": (128, 0, 128), "rebeccapurple": (102, 51, 153),
    "red": (255, 0, 0), "rosybrown": (188, 143, 143), "royalblue": (65, 105, 225),
    "saddlebrown": (139, 69, 19), "salmon": (250, 128, 114), "sandybrown": (244, 164, 96),
    "seagreen": (46, 139, 87), "seashell": (255, 245, 238), "sienna": (160, 82, 45),
    "silver": (192, 192, 192), "skyblue": (135, 206, 235), "slateblue": (106, 90, 205),
    "slategray": (112, 128, 144), "slategrey": (112, 128, 144), "snow": (255, 250, 250),
    "springgreen": (0, 255, 127), "steelblue": (70, 130, 180), "tan": (210, 180, 140),
    "teal": (0, 128, 128), "thistle": (216, 191, 216), "tomato": (255, 99, 71),
    "turquoise": (64, 224, 208), "violet": (238, 130, 238), "wheat": (245, 222, 179),
    "white": (255, 255, 255), "whitesmoke": (245, 245, 245), "yellow": (255, 255, 0),
    "yellowgreen": (154, 205, 50),
}


def _round_half_up(x: float) -> int:
    """Half-away-from-zero rounding to 8-bit integer 0..255."""
    return max(0, min(255, int(math.floor(x + 0.5))))


def hsl_to_srgb_8bit(hue: float, sat_pct: float, light_pct: float) -> tuple[int, int, int]:
    """CSS Color Module Level 4 §7.1 hslToRgb reference algorithm."""
    hue = hue % 360.0
    if hue < 0:
        hue += 360.0
    s = max(0.0, min(100.0, sat_pct)) / 100.0
    l = max(0.0, min(100.0, light_pct)) / 100.0

    def f(n: int) -> float:
        k = (n + hue / 30.0) % 12.0
        a = s * min(l, 1.0 - l)
        return l - a * max(-1.0, min(k - 3.0, 9.0 - k, 1.0))

    return (_round_half_up(f(0) * 255.0), _round_half_up(f(8) * 255.0), _round_half_up(f(4) * 255.0))


def parse_css_color(raw: str) -> dict[str, Any] | None:
    s = raw.strip().lower()
    if s in CSS4_NAMED_COLORS:
        r, g, b = CSS4_NAMED_COLORS[s]
        return {"hex": f"#{r:02x}{g:02x}{b:02x}", "rgb": [r, g, b]}
    m3 = re.match(r"^#([0-9a-f]{3})$", s)
    if m3:
        h = m3.group(1)
        r, g, b = int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16)
        return {"hex": f"#{r:02x}{g:02x}{b:02x}", "rgb": [r, g, b]}
    m6 = re.match(r"^#([0-9a-f]{6})$", s)
    if m6:
        h = m6.group(1)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return {"hex": f"#{r:02x}{g:02x}{b:02x}", "rgb": [r, g, b]}
    mrgb = re.match(r"^rgb\(\s*([^)]+)\s*\)$", s)
    if mrgb:
        inner = mrgb.group(1).strip()
        parts = [p.strip() for p in (inner.split(",") if "," in inner else inner.split())]
        if len(parts) != 3:
            return None
        vals: list[int] = []
        for p in parts:
            if p.endswith("%"):
                v = float(p[:-1])
                if not (0.0 <= v <= 100.0):
                    return None
                vals.append(_round_half_up(v * 255.0 / 100.0))
            else:
                v = float(p)
                if not (0.0 <= v <= 255.0):
                    return None
                vals.append(_round_half_up(v))
        r, g, b = vals
        return {"hex": f"#{r:02x}{g:02x}{b:02x}", "rgb": [r, g, b]}
    mhsl = re.match(r"^hsl\(\s*([^)]+)\s*\)$", s)
    if mhsl:
        inner = mhsl.group(1).strip()
        parts = [p.strip() for p in (inner.split(",") if "," in inner else inner.split())]
        if len(parts) != 3:
            return None
        h_raw, s_raw, l_raw = parts
        if h_raw.endswith("deg"):
            hue = float(h_raw[:-3])
        elif h_raw.endswith("turn"):
            hue = float(h_raw[:-4]) * 360.0
        else:
            hue = float(h_raw)
        if not (s_raw.endswith("%") and l_raw.endswith("%")):
            return None
        sat = float(s_raw[:-1])
        lig = float(l_raw[:-1])
        if not (0.0 <= sat <= 100.0 and 0.0 <= lig <= 100.0):
            return None
        r, g, b = hsl_to_srgb_8bit(hue, sat, lig)
        return {"hex": f"#{r:02x}{g:02x}{b:02x}", "rgb": [r, g, b]}
    return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"hex", "rgb"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    hx = obj["hex"]
    rgb = obj["rgb"]
    if not isinstance(hx, str) or not HEX_RE.match(hx):
        fixes.append("FIX: 'hex' must be lowercase 6-digit hex '#rrggbb'.")
    if (
        not isinstance(rgb, list)
        or len(rgb) != 3
        or not all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 255 for x in rgb)
    ):
        fixes.append("FIX: 'rgb' must be [r, g, b] integers in 0..255.")
    if not fixes:
        want_hex = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
        if hx != want_hex:
            fixes.append(f"FIX: 'hex' {hx!r} disagrees with 'rgb' {rgb!r} (expected {want_hex!r}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"hex", "rgb"})
    assert obj is not None
    if obj != case["expected"]:
        return [f"FAIL: Expected {case['expected']!r}, got {obj!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
