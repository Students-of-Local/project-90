"""Helper to load toolkits/script-runner/run.py (hyphenated directory name)."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

_MOD_CACHE: Any | None = None


def load_script_runner() -> Any:
    global _MOD_CACHE
    if _MOD_CACHE is None:
        path = Path(__file__).resolve().parent / "script-runner" / "run.py"
        spec = importlib.util.spec_from_file_location("p90_bundled_script_runner", path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MOD_CACHE = mod
    return _MOD_CACHE
