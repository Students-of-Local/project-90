"""Delegating pure-code solver for nutrition-label-rounding -> toolkits/codes-lookup/calc.py (nutrition_label_round)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_calc() -> Any:
    mod_name = "p90_toolkit_calc_codes_lookup"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    path = REPO_ROOT / "toolkits" / "codes-lookup" / "calc.py"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def solve(case_input: dict[str, Any]) -> str:
    return _load_calc().dispatch("nutrition_label_round", case_input)
