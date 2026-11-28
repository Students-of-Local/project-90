"""Delegating pure-code solver for budget-variance -> toolkits/codes-lookup/calc.py (budget_variance)."""
from __future__ import annotations
import importlib.util, sys
from pathlib import Path
from typing import Any
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
def _load_calc() -> Any:
    mod_name = "p90_toolkit_calc_codes_lookup"
    if mod_name in sys.modules: return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, REPO_ROOT / "toolkits" / "codes-lookup" / "calc.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec); sys.modules[mod_name] = mod; spec.loader.exec_module(mod)
    return mod
def solve(case_input: dict[str, Any]) -> str:
    return _load_calc().dispatch("budget_variance", case_input)
