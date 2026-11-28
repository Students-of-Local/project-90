"""Pure-code deterministic solver for icd10cm-code-validate (ICD-10-CM FY2027 order file)."""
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

REQUIRED_INPUTS = ["code_text"]
_CACHE: dict[str, bool] | None = None


def _table() -> dict[str, bool]:
    global _CACHE
    if _CACHE is None:
        raw = gzip.decompress((DATA_DIR / "icd10cm-fy2027-order.tsv.gz").read_bytes()).decode("utf-8")
        _CACHE = {line.split("\t")[0]: (line.split("\t")[1] == "1") for line in raw.splitlines() if line}
    return _CACHE


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    cleaned = re.sub(r"[\s.\-]+", "", str(case_input["code_text"]).strip()).upper()
    tbl = _table()
    if cleaned in tbl:
        canon = f"{cleaned[:3]}.{cleaned[3:]}" if len(cleaned) > 3 else cleaned
        res = {"code": canon, "billable": tbl[cleaned], "valid": True}
    else:
        res = {"code": None, "billable": False, "valid": False}
    return json.dumps(res, sort_keys=True)
