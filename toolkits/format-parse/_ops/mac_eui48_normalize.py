#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for mac-eui48-normalize."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import re

REQUIRED_INPUTS = ["mac_text", "canonical_style"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    h = re.sub(r"[:\-\.\s]", "", str(case_input["mac_text"]).strip()).lower()
    octs = [h[i : i + 2] for i in range(0, 12, 2)]
    first = int(octs[0], 16)
    return json.dumps({
        "canonical": ":".join(octs),
        "multicast": bool(first & 0x01),
        "locally_administered": bool(first & 0x02),
    }, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
