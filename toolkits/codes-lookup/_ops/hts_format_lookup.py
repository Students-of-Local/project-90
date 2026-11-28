"""Pure-code deterministic solver for hts-code-format-lookup (USITC HTS 2026 Revision 23)."""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import DATA_DIR, make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["hts_text"]
_HTS_CACHE: dict[str, str] | None = None


def _hts() -> dict[str, str]:
    global _HTS_CACHE
    if _HTS_CACHE is None:
        _HTS_CACHE = json.loads(gzip.decompress((DATA_DIR / "hts-2026-rev23.json.gz").read_bytes()))
    return _HTS_CACHE


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    digits = re.sub(r"\D", "", str(case_input["hts_text"]))
    if len(digits) != 10:
        return json.dumps({"hts_code": None, "digits_10": None, "description": None, "exists": False}, sort_keys=True)
    fmt = f"{digits[:4]}.{digits[4:6]}.{digits[6:8]}.{digits[8:]}"
    desc = _hts().get(fmt)
    if desc is not None:
        res = {"hts_code": fmt, "digits_10": digits, "description": desc, "exists": True}
    else:
        res = {"hts_code": fmt, "digits_10": digits, "description": None, "exists": False}
    return json.dumps(res, ensure_ascii=False, sort_keys=True)
