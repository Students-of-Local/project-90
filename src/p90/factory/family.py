"""A family: the O*NET tasks one skill must cover, read from factory/families/<id>.json on the base branch."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from p90.factory.queue import FAMILY_ID, QueueError

FAMILY_DIR = Path("factory") / "families"
SEEDS = 3
MIN_TRIALS = 30
MIN_CASES_PER_TASK = 3

# The repo has no runtime dependencies, so this subset of JSON Schema is checked by `_check` below.
TASK_SCHEMA = {
    "type": "object", "required": ["sample_no", "onet_soc", "task_id", "statement"], "additionalProperties": False,
    "properties": {
        "sample_no": {"type": "integer"},
        "onet_soc": {"type": "string", "minLength": 1},
        "task_id": {"type": "string", "pattern": r"[0-9]{1,12}"},  # the O*NET Task ID
        "statement": {"type": "string", "minLength": 10, "maxLength": 1000},
    },
}
FAMILY_SCHEMA = {
    "type": "object", "required": ["id", "title", "domain", "tasks", "notes"], "additionalProperties": False,
    "properties": {
        "id": {"type": "string", "pattern": FAMILY_ID.pattern},
        "title": {"type": "string", "minLength": 1},
        "domain": {"type": "string", "minLength": 1},
        "tasks": {"type": "array", "minItems": 1, "maxItems": 80, "items": TASK_SCHEMA},
        "notes": {"type": "string"},
    },
}
TYPES = {"object": dict, "array": list, "string": str, "integer": int}


def _check(schema: dict, value, where: str) -> None:
    """Raise QueueError naming the first field that breaks `schema`."""
    kind = TYPES[schema["type"]]
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        raise QueueError(f"family file: {where} must be {schema['type']}")
    if kind is dict:
        for name in schema["required"]:
            if name not in value:
                raise QueueError(f"family file: {where}.{name} is missing")
        extra = sorted(set(value) - set(schema["properties"]))
        if extra and not schema.get("additionalProperties", True):
            raise QueueError(f"family file: {where}.{extra[0]} is not allowed")
        for name, sub in schema["properties"].items():
            if name in value:
                _check(sub, value[name], f"{where}.{name}")
    if kind is list:
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", math.inf):
            raise QueueError(f"family file: {where} must have {schema['minItems']} to {schema['maxItems']} items")
        for index, item in enumerate(value):
            _check(schema["items"], item, f"{where}[{index}]")
    if kind is str:
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", math.inf):
            raise QueueError(f"family file: {where} has the wrong length")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            raise QueueError(f"family file: {where} does not match {schema['pattern']}")


def validate_family(family: object, family_id: str) -> dict:
    _check(FAMILY_SCHEMA, family, "family")
    if family["id"] != family_id:
        raise QueueError("family file: family.id does not match the file name")
    for field in ("sample_no", "task_id"):
        values = [task[field] for task in family["tasks"]]
        if len(values) != len(set(values)):
            raise QueueError(f"family file: tasks[].{field} must be unique")
    return family


def family_path(root: Path, family_id: str) -> Path:
    return Path(root) / FAMILY_DIR / f"{family_id}.json"


def load_family(root: Path, family_id: str) -> dict:
    if not FAMILY_ID.fullmatch(family_id):
        raise QueueError("family id must be lowercase letters, digits and hyphens")
    path = family_path(root, family_id)
    if path.is_symlink() or not path.is_file():
        raise QueueError(f"family file {FAMILY_DIR}/{family_id}.json is missing")
    try:
        family = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise QueueError("family file: not valid JSON") from None
    return validate_family(family, family_id)


def family_sha256(root: Path, family_id: str) -> str:
    return hashlib.sha256(family_path(root, family_id).read_bytes()).hexdigest()


def cases_per_task(task_count: int) -> int:
    """Every task gets at least 3 blind cases (9 trials over 3 seeds); every family at least 30 trials."""
    return max(MIN_CASES_PER_TASK, math.ceil(MIN_TRIALS / (SEEDS * task_count)))
