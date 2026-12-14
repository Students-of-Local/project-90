#!/usr/bin/env python3
"""Deterministic generator for json-repair-validate heldout cases.

Each case starts from a canonical record (the expected answer), builds a JSON Schema from that
record, then serializes the record with 1-2 deliberate config defects. Expected is the record
itself, computed here, never by running the skill.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "json-repair-validate" / "evals"


def schema(
    properties: dict[str, Any], required: list[str] | None = None
) -> dict[str, Any]:
    return {
        "type": "object",
        "required": list(properties) if required is None else required,
        "properties": properties,
        "additionalProperties": False,
    }


TEXT = {"type": "string"}
INT = {"type": "integer"}
BOOL = {"type": "boolean"}


def _string(value: str, *, single: bool) -> str:
    if single:
        return "'" + value.replace("'", "\\'") + "'"
    return json.dumps(value, ensure_ascii=False)


def _literal(value: Any, *, single: bool, python_literals: bool) -> str:
    if value is None:
        return "None" if python_literals else "null"
    if value is True:
        return "True" if python_literals else "true"
    if value is False:
        return "False" if python_literals else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return _string(value, single=single)
    if isinstance(value, list):
        return (
            "["
            + ", ".join(
                _literal(item, single=single, python_literals=python_literals)
                for item in value
            )
            + "]"
        )
    raise TypeError(f"Unsupported value: {value!r}")


def render_object(
    obj: dict[str, Any],
    *,
    quote_keys: bool = True,
    single: bool = False,
    python_literals: bool = False,
    trailing_comma: bool = False,
) -> str:
    members = []
    for key, value in obj.items():
        rendered_key = json.dumps(key) if quote_keys else key
        members.append(
            f"{rendered_key}: {_literal(value, single=single, python_literals=python_literals)}"
        )
    body = ", ".join(members)
    if trailing_comma:
        body += ","
    return "{" + body + "}"


def add_comment(text: str, style: str) -> str:
    if style == "slash":
        return "// copied from the old staging block\n" + text
    if style == "hash":
        return "# values approved by the platform team\n" + text
    if style == "block":
        return text.replace("{", "{ /* migrated from v1 */", 1)
    raise ValueError(style)


def add_fence(text: str) -> str:
    if text.startswith("{") and len(text) < 160:
        body = text.replace(", ", ",\n  ").replace("{", "{\n  ", 1)
        if body.endswith("}"):
            body = body[:-1] + "\n}"
    else:
        body = text
    return "```json\n" + body + "\n```"


def break_record(
    record: dict[str, Any], defects: list[str], extra: dict[str, Any] | None = None
) -> str:
    payload = dict(record)
    if extra:
        payload.update(extra)
    quote_keys = "unquoted" not in defects
    single = "single" in defects
    python_literals = "python" in defects
    trailing_comma = "trailing" in defects
    text = render_object(
        payload,
        quote_keys=quote_keys,
        single=single,
        python_literals=python_literals,
        trailing_comma=trailing_comma,
    )
    for defect in defects:
        if defect.startswith("comment:"):
            text = add_comment(text, defect.split(":", 1)[1])
    if "fence" in defects:
        text = add_fence(text)
    return text


CASES: list[dict[str, Any]] = [
    {
        "record": {"service": "edge-cache", "replicas": 3, "enabled": True},
        "schema": schema({"service": TEXT, "replicas": INT, "enabled": BOOL}),
        "defects": ["unquoted", "trailing"],
    },
    {
        "record": {"id": "queue-7", "enabled": False, "retries": None},
        "schema": schema(
            {"id": TEXT, "enabled": BOOL, "retries": {"type": ["integer", "null"]}}
        ),
        "defects": ["single", "python"],
    },
    {
        "record": {"host": "db.internal.test", "port": 5432, "tls": True, "pool": 8},
        "schema": schema({"host": TEXT, "port": INT, "tls": BOOL, "pool": INT}),
        "defects": ["comment:slash", "trailing"],
    },
    {
        "record": {"name": "audit-sink", "active": True, "level": "info"},
        "schema": schema(
            {
                "name": TEXT,
                "active": BOOL,
                "level": {"type": "string", "enum": ["info", "warn", "error"]},
            }
        ),
        "defects": ["single", "trailing"],
    },
    {
        "record": {"region": "eu-west-1", "nodes": 5, "draining": False},
        "schema": schema({"region": TEXT, "nodes": INT, "draining": BOOL}),
        "defects": ["unquoted"],
    },
    {
        "record": {
            "id": "worker-12",
            "enabled": True,
            "max_jobs": 16,
            "tags": ["batch", "gpu"],
        },
        "schema": schema(
            {
                "id": TEXT,
                "enabled": BOOL,
                "max_jobs": INT,
                "tags": {"type": "array", "items": TEXT},
            }
        ),
        "defects": ["comment:block", "trailing"],
    },
    {
        "record": {
            "endpoint": "https://api.example.test/v2",
            "timeout_ms": 2500,
            "verify_tls": True,
        },
        "schema": schema({"endpoint": TEXT, "timeout_ms": INT, "verify_tls": BOOL}),
        "defects": ["fence", "trailing"],
    },
    {
        "record": {"mode": "strict", "enabled": True, "level": "info"},
        "schema": schema(
            {
                "mode": {"type": "string", "enum": ["strict", "lenient"]},
                "enabled": BOOL,
                "level": {"type": "string"},
            }
        ),
        "defects": ["unquoted", "extra"],
        "extra": {"owner": "reliability"},
    },
    {
        "record": {"bucket": "logs-prod", "retention_days": 30, "versioning": False},
        "schema": schema({"bucket": TEXT, "retention_days": INT, "versioning": BOOL}),
        "defects": ["single", "python"],
    },
    {
        "record": {"id": "svc-auth", "enabled": True, "secret_ref": None},
        "schema": schema(
            {"id": TEXT, "enabled": BOOL, "secret_ref": {"type": ["string", "null"]}}
        ),
        "defects": ["comment:hash", "single"],
    },
    {
        "record": {"shard": "s-04", "primary": True, "weight": 0.5},
        "schema": schema(
            {"shard": TEXT, "primary": BOOL, "weight": {"type": "number"}}
        ),
        "defects": ["unquoted", "trailing"],
    },
    {
        "record": {"id": "cron-1", "enabled": False, "schedule": "0 3 * * *"},
        "schema": schema({"id": TEXT, "enabled": BOOL, "schedule": TEXT}),
        "defects": ["fence", "python"],
    },
    {
        "record": {
            "cluster": "blue",
            "min_nodes": 2,
            "max_nodes": 6,
            "autoscale": True,
        },
        "schema": schema(
            {"cluster": TEXT, "min_nodes": INT, "max_nodes": INT, "autoscale": BOOL}
        ),
        "defects": ["comment:slash", "trailing"],
    },
    {
        "record": {"name": "feature-x", "enabled": True, "rollout": 25},
        "schema": schema({"name": TEXT, "enabled": BOOL, "rollout": INT}),
        "defects": ["single", "extra"],
        "extra": {"owner": "growth"},
    },
    {
        "record": {
            "id": "node-99",
            "enabled": True,
            "retries": 0,
            "notes": "rebuilt after incident",
        },
        "schema": schema({"id": TEXT, "enabled": BOOL, "retries": INT, "notes": TEXT}),
        "defects": ["unquoted", "trailing"],
    },
    {
        "record": {"topic": "events.raw", "partitions": 12, "compaction": False},
        "schema": schema({"topic": TEXT, "partitions": INT, "compaction": BOOL}),
        "defects": ["comment:hash", "python"],
    },
]


def _check_expected(record: dict[str, Any], spec: dict[str, Any]) -> None:
    assert spec.get("type") == "object"
    required = spec.get("required", [])
    assert set(required) == set(record), "required keys must match the canonical record"
    assert set(spec.get("properties", {})) == set(record), (
        "schema properties must match the canonical record"
    )
    assert spec.get("additionalProperties") is False
    for key, value in record.items():
        declared = spec["properties"][key]["type"]
        names = [declared] if isinstance(declared, str) else list(declared)
        if isinstance(value, bool):
            assert "boolean" in names, key
        elif isinstance(value, int):
            assert "integer" in names or "number" in names, key
        elif isinstance(value, float):
            assert "number" in names, key
        elif isinstance(value, str):
            assert "string" in names, key
        elif value is None:
            assert "null" in names, key
        elif isinstance(value, list):
            assert "array" in names, key
        else:
            raise AssertionError(key)
        enum = spec["properties"][key].get("enum")
        if enum is not None:
            assert value in enum, key


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for index, entry in enumerate(CASES, start=1):
        record = entry["record"]
        spec = entry["schema"]
        defects = list(entry["defects"])
        assert 1 <= len(defects) <= 2, "each case needs 1-2 defects"
        _check_expected(record, spec)
        broken = break_record(record, defects, entry.get("extra"))
        assert "BROKEN:" not in broken
        cases.append(
            {
                "id": f"heldout-{index:02d}",
                "input": "SCHEMA: "
                + json.dumps(spec, separators=(",", ":"))
                + "\nBROKEN:\n"
                + broken,
                "expected": record,
            }
        )
    return cases


def main() -> None:
    cases = build_cases()
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    target = EVALS_DIR / "heldout.jsonl"
    target.write_text(
        "\n".join(json.dumps(case, ensure_ascii=False) for case in cases) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {target} ({len(cases)} cases)")


if __name__ == "__main__":
    main()
