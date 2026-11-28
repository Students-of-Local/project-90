"""Pure-code op config_migrate (config-migrate)."""
from __future__ import annotations
import json, sys, tomllib
from pathlib import Path
from typing import Any
import yaml
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from families._common import make_sendback_expected, missing_required_inputs
REQUIRED_INPUTS = ["source_format", "target_format", "content"]
def _dump_toml(obj: dict[str, Any]) -> str:
    def _fv(v: Any) -> str:
        if isinstance(v, bool): return "true" if v else "false"
        if isinstance(v, int): return str(v)
        if isinstance(v, str): return json.dumps(v)
        if isinstance(v, list): return "[" + ", ".join(_fv(x) for x in v) + "]"
        raise TypeError(type(v))
    top, sec = [], []
    for k in sorted(obj):
        v = obj[k]
        if isinstance(v, dict):
            sec.append(f"[{k}]")
            for sk in sorted(v): sec.append(f"{sk} = {_fv(v[sk])}")
            sec.append("")
        else:
            top.append(f"{k} = {_fv(v)}")
    return "\n".join(top + ([""] if top and sec else []) + sec).strip()
def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    sf = str(case_input["source_format"]).strip().lower()
    tf = str(case_input["target_format"]).strip().lower()
    raw = str(case_input["content"])
    obj = json.loads(raw) if sf == "json" else (yaml.safe_load(raw) if sf == "yaml" else tomllib.loads(raw))
    if tf == "json": return json.dumps(obj, indent=2, sort_keys=True)
    if tf == "yaml": return yaml.safe_dump(obj, sort_keys=True).strip()
    return _dump_toml(obj)
