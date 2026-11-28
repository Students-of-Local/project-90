"""Baseline: W3C WCAG 2.2 static HTML accessibility checker (alt, label, heading order, contrast) (stdlib only)."""
from __future__ import annotations

import random
from html.parser import HTMLParser
from typing import Any

BASELINE_ID = "wcag_html_audit"
SEED = 2026112814
N_INSTANCES = 35
CHECKER_DESC = "Exact match on sorted WCAG violation codes and AA contrast pass boolean"
P90_FAMILY_ID = "css-color-convert"


def _rel_lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    vals = []
    for idx in (0, 2, 4):
        c = int(h[idx : idx + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def _contrast(fg: str, bg: str) -> float:
    l1, l2 = sorted((_rel_lum(fg), _rel_lum(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    high_pairs = [("#111111", "#FFFFFF"), ("#0C4A6E", "#FAF8F4"), ("#F3EFE8", "#0E1116")]
    low_pairs = [("#999999", "#CCCCCC"), ("#AAAAAA", "#EEEEEE"), ("#444444", "#222222")]
    for i in range(n):
        violations: list[str] = []
        parts = [f"<h1>Report {i}</h1>"]
        if i % 2 == 0:
            parts.append(f'<img src="https://example.org/fig-{i}.png" alt="Figure {i}">')
        else:
            parts.append(f'<img src="https://example.org/fig-{i}.png">')
            violations.append("missing_img_alt")
        if i % 3 == 0:
            parts.append(f"<h3>Subsection {i}</h3>")
            violations.append("heading_skip")
        else:
            parts.append(f"<h2>Section {i}</h2>")
        fg, bg = rng.choice(low_pairs if i % 4 == 0 else high_pairs)
        if i % 4 == 0:
            violations.append("low_contrast_aa")
        violations.sort()
        instances.append(
            {
                "id": f"wcag-{i:03d}",
                "input": {"html": "".join(parts), "fg": fg, "bg": bg},
                "expected": {"pass": len(violations) == 0, "violations": violations},
            }
        )
    return instances


class _AuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.missing_alt = False
        self.headings: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = dict(attrs)
        if tag == "img" and (d.get("alt") is None or d.get("alt") == ""):
            self.missing_alt = True
        if len(tag) == 2 and tag[0] == "h" and tag[1].isdigit():
            self.headings.append(int(tag[1]))


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    p = _AuditParser()
    p.feed(inp["html"])
    violations: list[str] = []
    if p.missing_alt:
        violations.append("missing_img_alt")
    for prev, cur in zip(p.headings, p.headings[1:]):
        if cur > prev + 1:
            violations.append("heading_skip")
            break
    if _contrast(inp["fg"], inp["bg"]) < 4.5:
        violations.append("low_contrast_aa")
    violations.sort()
    return {"pass": not violations, "violations": violations}


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
