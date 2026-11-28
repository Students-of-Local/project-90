"""Synthetic generator for config-migrate (promoted from f2f04a7b; lossless JSON/YAML/TOML conversion)."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "config-migrate"
STANDARD_REF = "RFC 8259 JSON / YAML 1.2 / TOML v1.0.0 lossless round-trip equality"
SOURCE_URL = "https://toml.io/en/v1.0.0"
SOURCE_VERSION = "RFC 8259 + YAML 1.2 + TOML 1.0.0 (promoted from f2f04a7b)"
LICENSE_STR = "MIT (synthetic config generator)"


def dump_toml(obj: dict[str, Any]) -> str:
    """Deterministic TOML 1.0.0 serializer for flat + one-level nested table configs."""
    top_lines: list[str] = []
    sec_lines: list[str] = []

    def _fmt_v(v: Any) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            return str(v)
        if isinstance(v, str):
            return json.dumps(v)
        if isinstance(v, list):
            return "[" + ", ".join(_fmt_v(x) for x in v) + "]"
        raise TypeError(type(v))

    for k in sorted(obj.keys()):
        v = obj[k]
        if isinstance(v, dict):
            sec_lines.append(f"[{k}]")
            for sk in sorted(v.keys()):
                sec_lines.append(f"{sk} = {_fmt_v(v[sk])}")
            sec_lines.append("")
        else:
            top_lines.append(f"{k} = {_fmt_v(v)}")
    out = "\n".join(top_lines + ([""] if top_lines and sec_lines else []) + sec_lines).strip()
    return out


def dump_config(fmt: str, obj: dict[str, Any]) -> str:
    if fmt == "json":
        return json.dumps(obj, indent=2, sort_keys=True)
    if fmt == "yaml":
        return yaml.safe_dump(obj, sort_keys=True).strip()
    if fmt == "toml":
        return dump_toml(obj)
    raise ValueError(fmt)


def generate_split(split: str, count: int, seed: int, exclude_norm_inputs: set[str] | None = None) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"
    pairs = [("json", "toml"), ("toml", "json"), ("yaml", "json"), ("json", "yaml"), ("toml", "yaml"), ("yaml", "toml")]
    apps = ["cobalt", "kestrel", "birch", "slate", "harbor"] if not is_sealed else ["granite", "meridian", "spruce", "citadel", "quartz"]
    envs = ["prod", "staging", "dev"] if not is_sealed else ["edge", "canary", "qa"]

    n_inc = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0
    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts")
        is_inc = len(rows) < n_inc
        sfmt, tfmt = rng.choice(pairs)
        app = rng.choice(apps)
        cfg = {
            "service": f"{app}-{rng.randint(10, 999)}",
            "env": rng.choice(envs),
            "debug": rng.choice([True, False]),
            "server": {
                "port": rng.randint(8000, 9999) if not is_sealed else rng.randint(10000, 19999),
                "workers": rng.randint(2, 16),
                "tls": rng.choice([True, False]),
            },
            "limits": {
                "timeout_ms": rng.choice([500, 1000, 2500, 5000]),
                "max_retries": rng.randint(1, 5),
                "tags": rng.sample(["alpha", "beta", "v2", "west", "east", "eu"] if not is_sealed else ["north", "south", "ap", "v3", "fast", "core"], 2),
            },
        }
        src_txt = dump_config(sfmt, cfg)
        if is_inc:
            miss = rng.choice([["target_format"], ["source_format"], ["content"]])
            inp: dict[str, Any] = {
                "source_format": None if "source_format" in miss else sfmt,
                "target_format": None if "target_format" in miss else tfmt,
                "content": None if "content" in miss else src_txt,
            }
            exp: Any = make_sendback_expected(miss)
            diff = "hard"
        else:
            inp = {"source_format": sfmt, "target_format": tfmt, "content": src_txt}
            exp = dump_config(tfmt, cfg)
            diff = "medium"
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
