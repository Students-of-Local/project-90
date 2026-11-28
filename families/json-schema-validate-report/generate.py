#!/usr/bin/env python3
"""Deterministic generator for json-schema-validate-report (JSON Schema Draft 2020-12)."""
from __future__ import annotations

import importlib.util
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    build_instance,
    make_sendback_expected,
    normalize_input_key,
)

_spec = importlib.util.spec_from_file_location("_jsv_chk", Path(__file__).with_name("check.py"))
assert _spec and _spec.loader
_chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_chk)
failing_pointers_2020_12 = _chk.failing_pointers_2020_12

FAMILY_ID = "json-schema-validate-report"
SOURCE_URL = "https://json-schema.org/draft/2020-12"
SOURCE_VERSION = "JSON Schema Draft 2020-12; jsonschema==4.26.0"
STANDARD_REF = "JSON Schema Draft 2020-12"
LICENSE_STR = "MIT (synthetic generator + jsonschema MIT)"


def _make_schema(rng: random.Random) -> dict[str, Any]:
    min_qty = rng.choice([1, 2, 5])
    max_qty = rng.choice([50, 100, 500])
    enum_vals = rng.choice([["open", "closed", "hold"], ["low", "med", "high"], ["usd", "eur", "gbp"]])
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "required": ["code", "state", "items"],
        "additionalProperties": False,
        "properties": {
            "code": {"type": "string", "minLength": 3, "maxLength": 12},
            "state": {"type": "string", "enum": enum_vals},
            "items": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["id", "qty"],
                    "properties": {
                        "id": {"type": "string", "minLength": 2},
                        "qty": {"type": "integer", "minimum": min_qty, "maximum": max_qty},
                    },
                },
            },
        },
    }


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(exclude_norm_inputs or set())
    gen_path = Path(__file__)
    inc_target = max(2, round(count * 0.06))
    complete_target = count - inc_target
    rows: list[dict[str, Any]] = []

    attempts = 0
    while len(rows) < complete_target and attempts < count * 50:
        attempts += 1
        schema = _make_schema(rng)
        props = schema["properties"]
        enum_vals = props["state"]["enum"]
        min_q = props["items"]["items"]["properties"]["qty"]["minimum"]
        max_q = props["items"]["items"]["properties"]["qty"]["maximum"]

        inst: dict[str, Any] = {
            "code": f"ORD-{rng.randint(100, 9999)}",
            "state": rng.choice(enum_vals),
            "items": [
                {"id": f"P{rng.randint(10, 999)}", "qty": rng.randint(min_q, max_q)},
                {"id": f"P{rng.randint(10, 999)}", "qty": rng.randint(min_q, max_q)},
            ],
        }
        mode = rng.choices(["valid", "one_err", "multi_err"], weights=[25, 40, 35])[0]
        if mode != "valid":
            faults = rng.sample(["bad_code", "bad_state", "bad_qty0", "bad_id1", "extra_prop", "empty_items"], 1 if mode == "one_err" else rng.choice([2, 3]))
            for flt in faults:
                if flt == "bad_code":
                    inst["code"] = "X"
                elif flt == "bad_state":
                    inst["state"] = "unknown"
                elif flt == "bad_qty0" and inst["items"]:
                    inst["items"][0]["qty"] = 0
                elif flt == "bad_id1" and len(inst["items"]) > 1:
                    inst["items"][1]["id"] = 123
                elif flt == "extra_prop":
                    inst["rogue"] = True
                elif flt == "empty_items":
                    inst["items"] = []

        exp = failing_pointers_2020_12(schema, inst)
        inp = {"context": f"Validate payload #{rng.randint(100, 99999)}", "schema": schema, "instance": inst}
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        diff = "easy" if not exp else ("medium" if len(exp) == 1 else "hard")
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=exp,
                incomplete=False,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    inc_added = 0
    attempts = 0
    while inc_added < inc_target and attempts < count * 20:
        attempts += 1
        pid = rng.randint(100, 99999)
        mode = rng.choice(["missing_schema", "missing_instance", "missing_both"])
        if mode == "missing_schema":
            inp = {"context": f"Payload #{pid}", "instance": {"code": f"ORD-{pid}"}}
            missing = ["schema"]
        elif mode == "missing_instance":
            inp = {"context": f"Payload #{pid}", "schema": _make_schema(rng)}
            missing = ["instance"]
        else:
            inp = {"context": f"Payload #{pid} blank"}
            missing = ["instance", "schema"]
        k = normalize_input_key(inp)
        if k in seen:
            continue
        seen.add(k)
        inc_added += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=len(rows) + 1,
                inp=inp,
                expected=make_sendback_expected(missing),
                incomplete=True,
                difficulty="hard",
                standard_ref=STANDARD_REF,
                generator_path=gen_path,
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )

    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r["id"] = f"{FAMILY_ID}-{split}-{i:04d}"
    return rows
