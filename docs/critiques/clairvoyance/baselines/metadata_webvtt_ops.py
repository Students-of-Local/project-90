"""Baseline: WebVTT timestamp, ISBN-13 check digit, inventory reorder, and ops compliance rollup (stdlib only)."""
from __future__ import annotations

import random
from typing import Any

BASELINE_ID = "metadata_webvtt_ops"
SEED = 2026112818
N_INSTANCES = 35
CHECKER_DESC = "Exact match on ISBN-13 check digit, WebVTT cue formatting, reorder SKUs, and patch compliance"
P90_FAMILY_ID = "isbn-10-13-convert"


def _isbn13_cd(first12: str) -> str:
    s = sum(int(ch) * (1 if idx % 2 == 0 else 3) for idx, ch in enumerate(first12))
    return str((10 - (s % 10)) % 10)


def _fmt_vtt(ms: int) -> str:
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{millis:03d}"


def generate_instances(seed: int = SEED, n: int = N_INSTANCES) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    instances: list[dict[str, Any]] = []
    for i in range(n):
        base12 = "978" + f"{rng.randint(100000000, 999999999)}"
        cd = _isbn13_cd(base12)
        valid_isbn = i % 3 != 0
        isbn = base12 + (cd if valid_isbn else str((int(cd) + 1) % 10))
        start_ms = rng.randint(1000, 400_000)
        end_ms = start_ms + rng.randint(1500, 9000)
        skus = [
            {"sku": f"SKU-{i}-{k}", "on_hand": 3 + k * 4, "reorder_point": 10}
            for k in range(4)
        ]
        reorders = sorted(s["sku"] for s in skus if s["on_hand"] <= s["reorder_point"])
        hosts_patched = rng.randint(18, 20)
        instances.append(
            {
                "id": f"mwo-{i:03d}",
                "input": {
                    "isbn13": isbn,
                    "cue_start_ms": start_ms,
                    "cue_end_ms": end_ms,
                    "inventory": skus,
                    "hosts_total": 20,
                    "hosts_patched": hosts_patched,
                },
                "expected": {
                    "isbn13_valid": valid_isbn,
                    "webvtt_cue": f"{_fmt_vtt(start_ms)} --> {_fmt_vtt(end_ms)}",
                    "reorder_skus": reorders,
                    "patch_pct": round((hosts_patched / 20) * 100.0, 2),
                },
            }
        )
    return instances


def solve(inp: dict[str, Any]) -> dict[str, Any]:
    isbn = inp["isbn13"].replace("-", "").strip()
    isbn_ok = len(isbn) == 13 and isbn.isdigit() and isbn[-1] == _isbn13_cd(isbn[:12])
    cue = f"{_fmt_vtt(int(inp['cue_start_ms']))} --> {_fmt_vtt(int(inp['cue_end_ms']))}"
    reorders = sorted(s["sku"] for s in inp["inventory"] if int(s["on_hand"]) <= int(s["reorder_point"]))
    patch_pct = round((int(inp["hosts_patched"]) / int(inp["hosts_total"])) * 100.0, 2)
    return {
        "isbn13_valid": isbn_ok,
        "webvtt_cue": cue,
        "reorder_skus": reorders,
        "patch_pct": patch_pct,
    }


def check(_inp: dict[str, Any], out: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, str]:
    ok = out == expected
    return ok, "ok" if ok else f"got {out!r}, expected {expected!r}"
