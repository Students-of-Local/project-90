"""Synthetic generator for markdown-toc-gen (promoted from f2f04a7b registry/tasks.json row)."""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "markdown-toc-gen"
STANDARD_REF = "GitHub Flavored Markdown (GFM) 0.29 Heading Anchor Slugs"
SOURCE_URL = "https://github.github.com/gfm/"
SOURCE_VERSION = "GFM 0.29-gfm heading anchor rules"
LICENSE_STR = "MIT (synthetic markdown generator; promoted from f2f04a7b registry row)"

PUB_SECTIONS = ["Overview", "Quick Start", "Setup & Install", "API Reference", "Error Handling", "FAQ & Notes", "Security Policy", "Release History", "CLI Flags", "Examples"]
SEAL_SECTIONS = ["Architecture", "Bootstrap Guide", "Build & Deploy", "Wire Protocol", "Retry Semantics", "Operations Manual", "Threat Model", "Audit Trail", "Runtime Flags", "Benchmarks"]


def _slug(h: str, seen: dict[str, int]) -> str:
    s = re.sub(r"[^\w\s-]", "", re.sub(r"[`*_~]", "", h.strip().lower())).replace(" ", "-")
    n = seen.get(s, 0)
    seen[s] = n + 1
    return s if n == 0 else f"{s}-{n}"


def _build_toc(md: str, max_depth: int) -> str:
    in_fence = False
    seen: dict[str, int] = {}
    items = []
    for ln in md.splitlines():
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", ln)
        if m:
            lvl = len(m.group(1))
            txt = m.group(2).strip()
            sl = _slug(txt, seen)
            if lvl <= max_depth:
                items.append((lvl, txt, sl))
    min_l = min(l for l, _, _ in items)
    return "\n".join(f"{'  ' * (l - min_l)}- [{t}](#{s})" for l, t, s in items)


def generate_split(split: str, count: int, seed: int, exclude_norm_inputs: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    pool = SEAL_SECTIONS if is_sealed else PUB_SECTIONS

    n_inc = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts")
        is_inc = len(rows) < n_inc
        max_depth = rng.choice([2, 3, 4])
        picked = rng.sample(pool, 4)
        dup_sec = rng.choice(picked[1:]) if rng.random() < 0.5 else None
        if is_sealed:
            md_lines = [
                f"# {picked[0]} [{rng.randint(100, 999)}]",
                f"Document revision {rng.randint(2, 9)} summary.",
                f"## {picked[1]}",
                "```bash",
                f"# Ignored block remark {rng.randint(10, 99)}",
                f"printf 'ready-{rng.randint(1, 9)}'",
                "```",
                f"### {picked[2]}",
                f"## {dup_sec if dup_sec else picked[3]}",
                f"#### Appendix Note {rng.randint(10, 99)}",
            ]
        else:
            md_lines = [
                f"# {picked[0]} ({rng.randint(10, 99)})",
                f"Intro paragraph {rng.randint(1, 9)}.",
                f"## {picked[1]}",
                "```sh",
                f"# Not a heading inside fenced code {rng.randint(1, 9)}",
                f"echo ok-{rng.randint(1, 9)}",
                "```",
                f"### {picked[2]}",
                f"## {dup_sec if dup_sec else picked[3]}",
                f"#### Deep Detail {rng.randint(1, 9)}",
            ]
        md = "\n".join(md_lines)

        if is_inc:
            miss = rng.choice([["max_depth"], ["markdown"]])
            inp: dict[str, Any] = {
                "markdown": None if "markdown" in miss else md,
                "max_depth": None if "max_depth" in miss else max_depth,
            }
            exp: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"markdown": md, "max_depth": max_depth}
            exp = _build_toc(md, max_depth)
            diff = "hard" if dup_sec else "medium"
        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID, split=split, idx=idx, inp=inp, expected=exp,
                incomplete=is_inc, difficulty=diff, standard_ref=STANDARD_REF,
                generator_path=Path(__file__), seed=seed, source_url=SOURCE_URL,
                source_version=SOURCE_VERSION, license_str=LICENSE_STR,
            )
        )
    return rows
